"""學習員 AI：每日一次讀晒實盤結果、賽後檢討同技術統計，
1) 自己判斷每注輸係運氣定模型估錯（同規則判斷比較）；
2) 維護一本會更新嘅學習筆記（長期記憶）；
3) 提出最多 3 條可驗證嘅改善規則 —— 系統用 6 季回測＋實盤驗證，過關先採用，之後每日重新檢查，變差就取消；
4) 由實盤數據計 AI 意見應佔幾多比重（樣本夠先生效）。
輸出 learner.json，並寫入 data.json 嘅 track.learner。"""
import json, os, re, math, datetime as dt, requests
now = dt.datetime.now(dt.timezone.utc); DAY = (now + dt.timedelta(hours=8)).strftime('%Y-%m-%d')
J = lambda f, d: json.load(open(f)) if os.path.exists(f) else d
S = J('learner.json', {'day': '', 'notes': [], 'rules': [], 'props': [], 'diary': [], 'judge': {}, 'aiw': {}})
T = J('track.json', {'matches': {}}); R = J('review.json', {}); LR = J('learn.json', {'cats': {}}); B = J('bt_rows.json', None)
MK = ['勝負', '讓球', '大小']; SD = {'勝負': ['主勝', '和', '客勝'], '讓球': ['主', '客'], '大小': ['大', '小']}
def rec(r): return (r.get('ps') or 0) >= .5 and max(r.get('ev') or -1, r.get('evb') or -1) > (-.01 if 'evb' in r else -.03)

# ---------- 規則驗證（6 季回測，只計網站會推介嘅注：勝率 ≥50% 且 EV>0） ----------
def bt_test(p):
    if not B or p.get('sp') not in B: return None
    X = B[p['sp']]; m = MK.index(p['m']) if p.get('m') in MK else None
    if m is None: return None
    sides = SD[p['m']]; s = sides.index(p['s']) if p.get('s') in sides else None
    if p['sp'] == 'nba' and p['m'] == '勝負' and p.get('s') == '客勝': s = 2
    lg = X['lgs'].index(p['lg']) if p.get('lg') and p['sp'] == 'football' and p['lg'] in X.get('lgs', []) else None
    if p.get('lg') and p['sp'] == 'football' and lg is None: return None
    a, b = float(p.get('ps_min') or 0), float(p.get('ps_max') or 1); oa, ob = float(p.get('odds_min') or 1), float(p.get('odds_max') or 99)
    pn = []; byS = {}
    for i in range(len(X['m'])):
        if X['m'][i] != m or (s is not None and X['s'][i] != s) or (lg is not None and X['lg'][i] != lg): continue
        ps, o = X['ps'][i] / 1000, X['o'][i] / 100
        if ps < .5 or ps * o <= 1 or ps < a or ps > b or o < oa or o > ob: continue
        v = X['pnl'][i] / 1000; pn.append(v); byS.setdefault(X['se'][i], []).append(v)
    n = len(pn)
    if not n: return {'n': 0}
    roi = sum(pn) / n; sd = math.sqrt(max(sum(v * v for v in pn) / n - roi * roi, 0)); se = sd / math.sqrt(n)
    neg = sum(1 for L in byS.values() if len(L) >= 20 and sum(L) < 0); tot = sum(1 for L in byS.values() if len(L) >= 20)
    return {'n': n, 'roi': round(roi, 4), 'se': round(se, 4), 'neg': neg, 'ns': tot}
def live_test(p):
    pn = []
    for k, x in T['matches'].items():
        if not x.get('res') or x['sp'] != p.get('sp') or (p.get('lg') and x.get('lg') != p['lg']): continue
        for r in x['mkts']:
            if r.get('pnl') is None or not r.get('o') or not rec(r) or r['m'] != p.get('m') or (p.get('s') and r['s'] != p['s']): continue
            if not (float(p.get('ps_min') or 0) <= r['ps'] <= float(p.get('ps_max') or 1) and float(p.get('odds_min') or 1) <= r['o'] <= float(p.get('odds_max') or 99)): continue
            pn.append(r['pnl'])
    return {'n': len(pn), 'roi': round(sum(pn) / len(pn), 4) if pn else None}
def passes(bt, lv):
    """過關：回測 ≥150 注、回報 ≤ −3%、明顯低過 0（回報＋1.5 標準誤 < 0）、多數季度都蝕；實盤唔可以明顯相反"""
    if not bt or bt.get('n', 0) < 150: return False, '回測樣本唔夠 150 注'
    if bt['roi'] > -.03 or bt['roi'] + 1.5 * bt['se'] >= 0: return False, f"回測 {bt['n']} 注回報 {bt['roi']*100:+.1f}%，唔夠證據話佢差"
    if bt['ns'] and bt['neg'] * 2 < bt['ns']: return False, f"只有 {bt['neg']}/{bt['ns']} 季蝕，唔穩定"
    if lv['n'] >= 15 and (lv['roi'] or 0) > .05: return False, f"實盤 {lv['n']} 注反而賺 {lv['roi']*100:+.1f}%"
    return True, f"回測 {bt['n']} 注回報 {bt['roi']*100:+.1f}%（{bt['neg']}/{bt['ns']} 季蝕）"
def key(p): return '|'.join(str(p.get(k) or '') for k in ('sp', 'm', 's', 'lg', 'ps_min', 'ps_max', 'odds_min', 'odds_max', 'action'))

# ---------- AI 比重（勝負盤：模型 vs 模型＋AI 平均，按實盤 log loss 揀比重） ----------
AI_RESET = '2026-12-13'
def _aw():
    """每個 AI 嘅權重：夠 40 場先按成績調；差過市場（log loss 高過市場）愈多，權重愈低，高過市場 0.05 就係 0"""
    try: R = json.load(open('ai_status.json', encoding='utf-8')).get('rows') or []
    except Exception: R = []
    W = {}
    for r in R:
        if r.get('st') == 'off': W[r['name']] = 0.; continue
        if (r.get('n') or 0) >= 40 and r.get('g') is not None: W[r['name']] = max(0., min(1., 1 - r['g'] / .05))
    return W
AW = _aw()
def ai_weight():
    rows = []
    for k, x in T['matches'].items():
        a = x.get('ai') or {}; r = x.get('res')
        if not r or not a: continue
        if (dt.datetime.fromisoformat(x['utc'].replace('Z', '+00:00')) + dt.timedelta(hours=8)).strftime('%Y-%m-%d') < AI_RESET: continue  # 新版 AI 由 12/13 開始，之前嘅唔計
        nba = x['sp'] == 'nba'; keys = ['主勝', '客勝'] if nba else ['主勝', '和', '客勝']
        w = {z['s']: z for z in x['mkts'] if z['m'] == '勝負'}
        if not all(s in w for s in keys): continue
        ps = [w[s]['ps'] or 0 for s in keys]; t = sum(ps) or 1; ps = [v / t for v in ps]
        P = []; seen = set()
        for nm, v in [('Gemini', a)] + list((a.get('arena') or {}).items()):
            p = v.get('ml' if nba else 'p3')
            if v.get('nd') or not p or len(p) != len(keys) or json.dumps(p) in seen: continue  # 概率完全一樣嘅只計一次；資料不足唔計
            seen.add(json.dumps(p)); wt = AW.get(nm, 1.); P += [(p, wt)] if wt > 0 else []
        if P: tw = sum(w for _, w in P); P = [[sum(p[j] * w for p, w in P) / tw for j in range(len(keys))]]
        if not P: continue
        ap = [sum(p[j] for p in P) / len(P) for j in range(len(keys))]
        i = (0 if r[0] > r[1] else 1) if nba else (0 if r[0] > r[1] else 1 if r[0] == r[1] else 2)
        rows.append((ps, ap, i))
    n = len(rows)
    def ll(w): return -sum(math.log(max((1 - w) * ps[i] + w * ap[i], 1e-6)) for ps, ap, i in rows) / max(n, 1)
    best = min((ll(w / 10), w / 10) for w in range(11)) if n else (None, 0)
    base = ll(0) if n else None
    use = n >= 150 and best[1] > 0 and base - best[0] >= .002
    return {'n': n, 'need': 150, 'w': best[1] if use else 0, 'w_best': best[1], 'll0': round(base, 4) if base else None, 'llw': round(best[0], 4) if best[0] else None, 'on': use}

# ---------- 每日重新檢查已採用規則 ----------
for r in S['rules']:
    bt = bt_test(r); lv = live_test(r); ok, why = passes(bt, lv)
    r.update(bt=bt, live=lv, chk=DAY)
    if not ok and r.get('on'): r['on'] = False; r['off_day'] = DAY; r['off_why'] = why
S['aiw'] = ai_weight()

# ---------- 每日一次：學習員 AI ----------
KEY = os.environ.get('RELAY2_API_KEY'); BASE = (os.environ.get('RELAY2_BASE') or 'https://api.tiantoken.com').rstrip('/')
def ask(p):
    for mdl in [x for x in (os.environ.get('LEARNER_MODELS') or 'claude-opus-5-5,gpt-6.2-sol,deepseek-v4-pro,gemini-3.8-flash').split(',') if x]:
        try:
            r = requests.post(BASE + '/v1/chat/completions', headers={'Authorization': 'Bearer ' + KEY},
                              json={'model': mdl, 'temperature': .2, 'max_tokens': 8000 if 'claude' in mdl else 16000, 'messages': [{'role': 'system', 'content': '只輸出有效 JSON。'}, {'role': 'user', 'content': p}]}, timeout=300)
            r.raise_for_status(); t = r.json()['choices'][0]['message']['content'] or ''
            g = re.search(r'\{.*\}', re.sub(r'<think>.*?</think>', '', t, flags=re.S), re.S); v = json.loads(g.group(0)); v['_mdl'] = mdl; return v
        except Exception as e: print('learner ai fail', mdl, repr(e)[:150])
    K3 = os.environ.get('RELAY3_API_KEY')  # 平價 key 全部失敗先用優質 key（官方 Gemini，較穩定）
    if K3:
        try:
            r = requests.post(BASE + '/v1/chat/completions', headers={'Authorization': 'Bearer ' + K3},
                              json={'model': 'gemini-3.8-flash', 'temperature': .2, 'max_tokens': 16000, 'messages': [{'role': 'system', 'content': '只輸出有效 JSON。'}, {'role': 'user', 'content': p}]}, timeout=300)
            r.raise_for_status(); t = r.json()['choices'][0]['message']['content'] or ''
            v = json.loads(re.search(r'\{.*\}', t, re.S).group(0)); v['_mdl'] = '優質 gemini-3.8-flash'; return v
        except Exception as e: print('learner ai fail premium', repr(e)[:150])
    return None
def aitx(k, p):
    """AI 對呢注嘅意見（新版：發現／否決），等學習員學埋 AI 幾時啱幾時錯"""
    a = (T['matches'].get(k) or {}).get('ai') or {}
    if not a: return 'AI 冇分析'
    fl = '；'.join(f.get('fact', '') for f in (a.get('flags') or [])[:2]); vt = any(z.get('m') == p['m'] and z.get('s') == p['s'] for z in (a.get('veto') or []))
    ln = '、'.join(f"{l.get('m')} {l.get('s')}" for l in (a.get('lean') or []))
    return f"AI {'否決咗呢注' if vt else '冇否決'}" + (f"，AI 發現：{fl}" if fl else '') + (f"，AI 傾向：{ln}" if ln else '')
IDX = {}
def prompt():
    L = []
    for k, v in sorted(R.items(), key=lambda kv: kv[1]['utc'], reverse=True)[:80]:
        ps = [p for p in v['picks'] if p.get('rec', 1)]
        if not ps: continue
        st = '；'.join(f"{n} {v['st']['h'].get(n)}:{v['st']['a'].get(n)}" for n in ('totalShots', 'shotsOnTarget', 'wonCorners', 'possessionPct', 'saves', 'fieldGoalPct', 'threePointFieldGoalPct', 'totalRebounds', 'turnovers') if v['st']['h'].get(n) is not None)
        ev = '；'.join(f"{e[0]} {'紅牌' if 'Red' in e[1] else '入球'}" for e in v.get('ev') or [])
        for p in ps:
            i = len(IDX) + 1; IDX[str(i)] = (k, p['m'], p['s'])
            L.append(f"[{i}] {v.get('lg')} {v['home']} {v['res'][0]}-{v['res'][1]} {v['away']}｜推介 {p['m']} {p['s']} {p.get('line') if p.get('line') is not None else ''} @{p['o']} 模型 {p['ps']*100:.0f}%｜結果 {'贏' if p['pnl']>0 else '輸' if p['pnl']<0 else '走'}｜規則判斷 {p.get('tag')}｜統計 {st}｜{ev}｜{aitx(k, p)}")
    cats = '；'.join(f"{k} {v['n']}注 回報{v['roi']*100:+.1f}% 估錯比例{v['miss']*100:.0f}%" for k, v in LR.get('cats', {}).items() if v['n'] >= 3)
    notes = '\n'.join(f"- ({n['id']}) {n['text']}〔證據：{n.get('ev','')}；支持 {n.get('n',0)} 場〕" + (f"〔系統核對：回測同類推介 {n['bt']['n']} 注、回報 {n['bt']['roi']*100:+.1f}%，唔支持呢條筆記，除非有新證據請刪走或改寫〕" if n.get('st') == 'bt_no' else '') for n in S['notes']) or '（暫時冇）'
    props = '\n'.join(f"- {p['why'][:80]} → {'已採用' if p.get('ok') else '唔採用：'+p.get('res','')}" for p in S['props'][-15:]) or '（暫時冇）'
    lgs = '、'.join((B or {}).get('football', {}).get('lgs', []))
    return f"""你係一個體育預測系統嘅「學習員」。你嘅工作係每日根據已完場嘅結果，分清楚邊啲輸係運氣、邊啲係模型真係估錯，從而令系統長遠更準。今日 {DAY}。
重要原則：
- 單場結果運氣成分好大。判斷要靠技術統計（足球睇射正、射門、撲救、紅牌、入球時間；NBA 睇命中率、三分、失誤、籃板），唔好見輸就話模型錯。
- 「模型估錯」= 比賽內容本身同推介方向相反（例如推大球但兩隊射正好少）；「運氣」= 內容支持推介但結果唔係（例如射正多但門將神勇、極端手風、紅牌）；其他係「正常波動」。
- 每注後面有 AI 嘅意見：請判斷 AI 嘅否決／發現係咪啱（例如 AI 話主力缺陣而結果真係輸），喺筆記記低 AI 喺乜嘢情況下有用、乜嘢情況下會誤導。
- 只有喺同一類情況重複出現（唔同場次）先可以寫成規律；少過 5 場只可以寫「觀察中」，唔好寫成結論。系統會用歷史回測核對你嘅筆記，回測唔支持嘅筆記唔會用。唔好編造資料以外嘅嘢。

近期推介同結果（最多 40 注）：
{chr(10).join(L) or '（暫時冇）'}

各類實盤成績：{cats or '（暫時冇）'}

你之前嘅學習筆記：
{notes}

你之前提出過嘅建議同驗證結果（唔好重複提出已被拒絕而冇新證據嘅建議）：
{props}

可提出嘅規則格式（系統會用歷史回測（足球 6 季、NBA 4 季）自動驗證，過關先採用；只可以「收緊」或「暫停」某類推介）：
sp: football 或 nba；m: 勝負 / 讓球 / 大小；s（可選）: 主勝 / 和 / 客勝 / 主 / 客 / 大 / 小；lg（可選，只限足球）: {lgs}；ps_min / ps_max（可選，模型勝率 0-1）；odds_min / odds_max（可選）；action: raise（要 EV 3% 以上先推介）或 block（暫停推介）。

只輸出一個 JSON（香港繁體中文廣東話）：
{{"judge":[{{"k":"上面方括號入面嘅編號（數字）","m":"盤口","s":"選項","verdict":"運氣|模型估錯|正常波動|中得穩陣|中得幸運","why":"一句理由"}}],
"notes":[{{"id":"n1","text":"一條規律或觀察（保留舊嘅、更新、或者刪走冇證據嘅）","ev":"支持嘅例子","n":支持嘅唔同場次數目（整數，要老實數，包括舊筆記累積落嚟嘅）,"sp":"football 或 nba 或 null","m":"勝負/讓球/大小 或 null","s":"選項 或 null","lg":"聯賽 或 null","dir":"neg（呢類推介要小心）或 pos（呢類推介做得好）或 null"}}],
"proposals":[{{"sp":"football","m":"大小","s":"大","lg":null,"ps_min":null,"ps_max":null,"odds_min":null,"odds_max":null,"action":"raise","why":"點解"}}],
"ai_err":[{"k":"編號（只限 AI 否決咗但結果贏咗嘅注，或者 AI 發現嘅事實其實錯／過時嘅注）","cat":"傷停資料舊或錯|過度自信（影響講大咗）|跟熱門或跟市場|陣容公佈後冇重算|聯賽或球隊搞錯|其他","why":"一句"}],
"ai_tips":["畀 AI 分析員嘅提示（根據上面 AI 否決／發現啱定錯，例如：足球傷兵消息未證實就唔好否決），最多 3 條，冇證據就空陣列"],
"diary":"3-5 句：今日學到乜、邊啲係運氣、邊啲係模型問題、下一步觀察乜"}}
proposals 最多 3 條，冇把握就用空陣列。notes 最多 12 條。"""
ran = False
TR = S.get('try') or {}
if KEY and (S.get('day') != DAY or os.environ.get('LEARNER_FORCE')) and R and (TR.get('d') != DAY or TR.get('n', 0) < 4):
    S['try'] = {'d': DAY, 'n': (TR.get('n', 0) if TR.get('d') == DAY else 0) + 1}
    v = ask(prompt())
    if v:
        ran = True; S['day'] = DAY
        for j in v.get('judge') or []:
            z = IDX.get(str(j.get('k', '')).strip('[] '))
            if z and j.get('verdict'): S['judge']['|'.join(z)] = {'v': j['verdict'], 'why': str(j.get('why', ''))[:160], 'day': DAY}
        S['notes'] = [{'id': str(n.get('id') or f'n{i+1}'), 'text': str(n.get('text', ''))[:200], 'ev': str(n.get('ev', ''))[:160],
                       'n': int(n.get('n') or 0) if str(n.get('n') or 0).isdigit() else 0, **{k: n.get(k) for k in ('sp', 'm', 's', 'lg', 'dir')}} for i, n in enumerate(v.get('notes') or [])][:12]
        seen = {key(r) for r in S['rules']}
        for p in (v.get('proposals') or [])[:3]:
            if p.get('action') not in ('raise', 'block') or p.get('m') not in MK or p.get('sp') not in ('football', 'nba'): continue
            bt = bt_test(p); lv = live_test(p); ok, res = passes(bt, lv)
            rec_ = {**{k: p.get(k) for k in ('sp', 'm', 's', 'lg', 'ps_min', 'ps_max', 'odds_min', 'odds_max', 'action')}, 'why': str(p.get('why', ''))[:200], 'day': DAY, 'ok': ok, 'res': res, 'bt': bt, 'live': lv}
            S['props'].append(rec_)
            if ok and key(p) not in seen: S['rules'].append({**rec_, 'on': True}); seen.add(key(p))
        AE = S.setdefault('ai_err', {})
        for e in v.get('ai_err') or []:
            z = IDX.get(str(e.get('k', '')).strip('[] '))
            if not z: continue
            pk = next((p for p in (R.get(z[0]) or {}).get('picks', []) if p['m'] == z[1] and p['s'] == z[2]), {})
            AE['|'.join(z)] = {'cat': str(e.get('cat', '其他'))[:20], 'why': str(e.get('why', ''))[:120], 'day': DAY, 'pnl': pk.get('pnl')}
        S['ai_err'] = dict(list(AE.items())[-200:])
        S['ai_tips'] = {'day': DAY, 'tips': [str(t)[:120] for t in (v.get('ai_tips') or []) if t][:3]}
        S['diary'] = ([{'day': DAY, 'txt': str(v.get('diary', ''))[:600], 'mdl': v.get('_mdl')}] + [d for d in S['diary'] if d['day'] != DAY])[:30]
# ---------- 核對筆記：場數夠唔夠、六季回測支唔支持 ----------
NOTE_N = 5
for nt in S['notes']:
    nt['n'] = int(nt.get('n') or 0); bt = None
    if nt.get('sp') in ('football', 'nba') and nt.get('m') in MK:
        bt = bt_test({'sp': nt['sp'], 'm': nt['m'], 's': nt.get('s'), 'lg': nt.get('lg') if nt['sp'] == 'football' else None}); nt['bt'] = bt
    if bt and bt.get('n', 0) >= 30 and nt.get('dir') == 'neg' and bt['roi'] > 0: nt['st'] = 'bt_no'
    elif bt and bt.get('n', 0) >= 30 and nt.get('dir') == 'pos' and bt['roi'] < 0: nt['st'] = 'bt_no'
    elif nt['n'] < NOTE_N: nt['st'] = 'watch'
    else: nt['st'] = 'ok'
S['props'] = S['props'][-60:]
S['judge'] = {k: x for k, x in S['judge'].items() if x.get('day', '') >= (now - dt.timedelta(days=30)).strftime('%Y-%m-%d')}
json.dump(S, open('learner.json', 'w'), ensure_ascii=False, indent=1)
D = json.load(open('data.json'))
D.setdefault('track', {})['learner'] = {'day': S['day'], 'diary': S['diary'][:7], 'notes': S['notes'], 'rules': S['rules'], 'props': S['props'][-10:][::-1], 'aiw': S['aiw'], 'ai_tips': S.get('ai_tips'),
                                        'judge': {k: x for k, x in S['judge'].items() if x.get('day', '') >= (now - dt.timedelta(days=8)).strftime('%Y-%m-%d')}}
open('data.json', 'w').write(json.dumps(D, ensure_ascii=False).replace('NaN', 'null'))
print('learner ran', ran, 'notes', len(S['notes']), 'rules on', sum(1 for r in S['rules'] if r.get('on')), 'props', len(S['props']), 'aiw', S['aiw'])
