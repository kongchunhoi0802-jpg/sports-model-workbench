# AI 個別成績表＋自動停用／試用記錄（由 track.py 呼叫；ai_analysis.py 讀 ai_status.json 決定用邊啲 AI）
import json, os, math, datetime as dt
N_MIN = 40      # 概率分最少要幾多場先評
V_MIN = 10      # 否決最少要幾多次先評
BAD_LL = .03    # 平均 log loss 比市場差 0.03 或以上 = 明顯差過市場
OFF_DAYS = 14   # 停用 14 日之後自動試用返
GRACE = '2026-12-27'  # 否決功能 12/13 先開始，觀察兩星期先會自動停用
RESET = '2026-12-14'  # 擂台改版（主 AI＋GPT Astra＋GPT）由呢日開始，全部重新計，之前嘅成績唔計
# 人手停用（用戶 12/14 批准，慳錢）：唔再做擂台投票；每月 20 號起輪換挑戰一次（12 場），只作觀察，唔會自動恢復
CUT_DAY = '2026-12-14'
CUT = {'DeepSeek Pro': '最貴之一，12/13 起機會率比市場差 0.033', 'Gemini Pro': '最貴之一，12/13 起機會率比市場差 0.034',
       'Grok': '12/13 起機會率比市場差 0.026', 'Claude Sonnet': '12/13 起機會率比市場差 0.033'}
CORE = 'Gemini' # 負責上網搵消息嘅主 AI，唔會自動停用
def _ll(p, i): return -math.log(max(1e-6, p[i]))
def _hit(v, m, s): return bool(v.get('flags')) and any(z.get('m') == m and z.get('s') == s for z in (v.get('veto') or []))
def run(T, pkday, OLD, now, path='ai_status.json'):
    S = json.load(open(path, encoding='utf-8')) if os.path.exists(path) else {'ai': {}, 'log': []}
    today = (now + dt.timedelta(hours=8)).strftime('%Y-%m-%d')
    ents = lambda a: ([(CORE, a)] if a else []) + [(n, v) for n, v in (a.get('arena') or {}).items() if n not in OLD]
    names = sorted({n for x in T['matches'].values() for n, _ in ents(x.get('ai') or {})})
    st = {n: S['ai'].get(n) or {'st': 'on', 'since': RESET, 'off': ''} for n in names}
    for n in st: st[n]['since'] = max(st[n].get('since') or '', RESET)
    R = {n: {'n': 0, 'll': 0., 'llm': 0., 'vn': 0, 'vw': 0, 'vp': 0., 'fn': 0, 'pn': 0, 'cal': {}} for n in names}
    VER = {}  # 提示詞版本：每個版本嘅場數同否決成績
    BINS = [(0, .2), (.2, .35), (.35, .5), (.5, .65), (.65, .8), (.8, 1.01)]
    # 1) 概率分：勝負機會率 vs 市場（只計 since 之後嘅場次）
    for k, x in T['matches'].items():
        r = x.get('res'); a = x.get('ai') or {}
        if not r or not a: continue
        nba = x['sp'] == 'nba'; hs, as_ = r; i = (0 if hs > as_ else 1) if nba else (0 if hs > as_ else 1 if hs == as_ else 2)
        w = {z['s']: z for z in x['mkts'] if z['m'] == '勝負'}; K = ['主勝', '客勝'] if nba else ['主勝', '和', '客勝']
        if not all(s in w and w[s].get('pm') for s in K): continue
        pm = [w[s]['pm'] for s in K]; sm = sum(pm); pm = [v / sm for v in pm]
        d = (dt.datetime.fromisoformat(x['utc'].replace('Z', '+00:00')) + dt.timedelta(hours=8)).strftime('%Y-%m-%d')
        for n, v in ents(a):
            p = v.get('ml' if nba else 'p3')
            if not p or len(p) != len(K) or d < st[n]['since']: continue
            sp_ = sum(p) or 1; p = [q / sp_ for q in p]; t = R[n]; t['n'] += 1; t['ll'] += _ll(p, i); t['llm'] += _ll(pm, i)
            for j, q in enumerate(p):  # 校準表：AI 講 X% 嘅結果，實際發生幾多次
                b = next(bi for bi, (lo, hi) in enumerate(BINS) if lo <= q < hi); c = t['cal'].setdefault(b, [0, 0., 0]); c[0] += 1; c[1] += q; c[2] += int(j == i)
            vv = VER.setdefault(v.get('pv') or '舊版', {'d': d, 'n': 0, 'vn': 0, 'vw': 0, 'vp': 0.}); vv['n'] += 1; vv['d'] = min(vv['d'], d)
    # 2) 否決分：今日精選入面，每個 AI 自己否決過嘅注，結果點
    for d, L in pkday.items():
        for z in L:
            x = T['matches'].get(z[0])
            if not x or z[7] is None: continue
            for n, v in ents(x.get('ai') or {}):
                if d < st[n]['since']: continue
                R[n]['pn'] += 1; R[n]['fn'] += bool(v.get('flags'))
                if _hit(v, z[1], z[2]):
                    t = R[n]; t['vn'] += 1; t['vw'] += z[7] > 0; t['vp'] += z[7]
                    vv = VER.setdefault(v.get('pv') or '舊版', {'d': d, 'n': 0, 'vn': 0, 'vw': 0, 'vp': 0.}); vv['vn'] += 1; vv['vw'] += z[7] > 0; vv['vp'] += z[7]
    out = []
    for n in names:
        t = R[n]; s = st[n]; g = (t['ll'] - t['llm']) / t['n'] if t['n'] else None
        pbad = t['n'] >= N_MIN and g >= BAD_LL; vgood = t['vn'] >= V_MIN and t['vp'] < 0; vbad = t['vn'] >= V_MIN and t['vp'] >= max(3, math.sqrt(t['vn']))  # 照買淨贏超過大約 1 個標準差先算否決錯
        why = None; new = s['st']; warn = n != CORE and s['st'] != 'off' and ((pbad and not vgood) or vbad)
        if n in CUT and s['st'] != 'cut':
            new = 'cut'; why = f"你批准停用（慳錢）：{CUT[n]}。擂台只留 GPT Astra 同 GPT；每月 20 號起輪換挑戰 12 場，只作觀察"
        elif n in CUT: pass
        elif n != CORE and today >= GRACE:
            if s['st'] in ('on', 'trial') and ((pbad and not vgood) or vbad):
                new = 'off'; why = (f"機會率比市場差（{t['n']} 場，平均差 {g:.3f}）" if pbad else '') + ('；' if pbad and vbad else '') + (f"否決咗 {t['vn']} 注，其中 {t['vw']} 注其實贏，照買反而淨賺 {t['vp']:+.1f} 注本金" if vbad else '') + (f"，否決亦冇幫到手" if pbad and not vbad else '')
            elif s['st'] == 'off' and s['off'] and (dt.date.fromisoformat(today) - dt.date.fromisoformat(s['off'])).days >= OFF_DAYS:
                new = 'trial'; why = f'停用咗 {OFF_DAYS} 日，自動試用返，由今日起重新計分'
            elif s['st'] == 'trial' and t['n'] >= N_MIN and not pbad and not vbad:
                new = 'on'; why = f"試用期 {t['n']} 場表現合格，恢復正常使用"
        if new != s['st']:
            S['log'].insert(0, {'d': today, 'ai': n, 'from': s['st'], 'to': new, 'why': why})
            s = {'st': new, 'since': today if new == 'trial' else s['since'], 'off': today if new in ('off', 'cut') else s['off']}
        st[n] = s
        txt = ''
        if t['n'] >= 10: txt += f"你過去 {t['n']} 場嘅勝負機會率{'比市場準' if g < 0 else '比市場差'}（平均 log loss 差 {g:+.3f}，負數代表好過市場）。"
        if t['vn']: txt += f"你否決過 {t['vn']} 注精選，其中 {t['vw']} 注其實贏咗，如果照買 {t['vp']:+.1f} 注（負數代表你嘅否決幫到手）。"
        elif t['pn'] >= 10: txt += f"你睇過 {t['pn']} 注精選都冇否決過。"
        if txt: txt = '你嘅個人成績（系統自動計，用嚟校準：否決錯得多就要更小心，冇具體事實唔好否決）：' + txt
        out.append({'name': n, 'st': s['st'], 'core': n == CORE, 'n': t['n'], 'g': None if g is None else round(g, 4), 'vn': t['vn'], 'vw': t['vw'], 'vp': round(t['vp'], 2),
                    'warn': warn, 'pn': t['pn'], 'cal': [{'bin': f'{int(lo*100)}–{min(100,int(hi*100))}%', 'n': c[0], 'say': round(c[1] / c[0], 3), 'act': round(c[2] / c[0], 3)} for b, (lo, hi) in enumerate(BINS) for c in [t['cal'].get(b)] if c], 'fn': t['fn'], 'since': s['since'], 'off': s['off'], 'txt': txt})
    S['ai'] = st; S['log'] = S['log'][:50]; S['day'] = today; S['rows'] = out
    S['rule'] = {'N_MIN': N_MIN, 'V_MIN': V_MIN, 'BAD_LL': BAD_LL, 'OFF_DAYS': OFF_DAYS, 'GRACE': GRACE, 'RESET': RESET}
    json.dump(S, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    # 否決錯嘅分類（學習員每日分類，見 learner.json ai_err）
    try: AE = json.load(open('learner.json', encoding='utf-8')).get('ai_err') or {}
    except Exception: AE = {}
    err = {}
    for k, e in AE.items():
        if e.get('day', '') < RESET: continue
        g = err.setdefault(e.get('cat') or '其他', {'n': 0, 'loss': 0., 'ex': []}); g['n'] += 1; g['loss'] += abs(e.get('pnl') or 0)
        if len(g['ex']) < 3: g['ex'].append(e.get('why', ''))
    ver = sorted([{'pv': k, **v, 'vp': round(v['vp'], 2)} for k, v in VER.items()], key=lambda r: r['d'], reverse=True)
    return {'rows': out, 'log': S['log'][:20], 'rule': S['rule'], 'day': today, 'ver': ver, 'err': sorted([{'cat': k, **v, 'loss': round(v['loss'], 2)} for k, v in err.items()], key=lambda r: -r['loss'])}
