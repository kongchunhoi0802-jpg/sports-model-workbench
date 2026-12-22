"""今日精選「跌出榜」：曾經入過今日精選頭 6 名而且期望值正數，之後跌出咗嘅場次。
用同網站 pkBuild 差唔多嘅規則（24 小時內、勝率 50%+、Blend 模型、NBA 唔計讓分、用最高賠率計期望值），
每次更新記低，輸出到 data.json 嘅 pk_drop。"""
import json, os, re, requests, datetime as dt
from aiscore import CUT

now = dt.datetime.now(dt.timezone.utc)
D = json.load(open('data.json', encoding='utf-8'))
F = 'pk_seen.json'
S = json.load(open(F, encoding='utf-8')) if os.path.exists(F) else {}
PR = {'Blend', 'Blend-Plus', 'Auto'}


def ts(m): return dt.datetime.fromisoformat(m['utc'].replace('Z', '+00:00'))


def best(r):
    if r.get('ob') and r.get('evb') is not None and r['evb'] > (r.get('ev') or -9): return r['ob'], r['evb']
    return r.get('o'), r.get('ev')


L = []
MM = {}
for sp in ('football', 'nba'):
    for m in (D.get('markets') or {}).get(sp) or []:
        h = (ts(m) - now).total_seconds() / 3600
        k = f"{sp}|{m['utc']}|{m['home']}|{m['away']}"
        MM[k] = (sp, m)
        if not (0 < h <= 24): continue
        c = []
        for r in m.get('mkts') or []:
            if not r.get('o') or r.get('pb') not in PR or r.get('ev') is None or (r.get('ps') or 0) < .5: continue
            if sp == 'nba' and r.get('m') == '讓球': continue
            if ((D.get('track') or {}).get('verdict') or {}).get(f"{sp}|{r.get('m')}", {}).get('st') == 'off': continue  # 夠 100 注、回報同 CLV 都負數嘅盤口已停推
            o, ev = best(r); c.append((ev, o, r))
        if c:
            ev, o, r = max(c, key=lambda x: x[0]); L.append((ev, k, o, r))
L.sort(key=lambda x: -x[0]); top = {k: (ev, o, r) for ev, k, o, r in L[:6]}

for k, (ev, o, r) in top.items():
    if ev <= 0: continue
    s = S.get(k)
    if not s or s.get('out'):
        S[k] = {'m': r['m'], 's': r['s'], 'line': r.get('line'), 'o': o, 'ev': round(ev, 4), 'ps': r.get('ps'),
                't': now.strftime('%Y-%m-%dT%H:%MZ')}
    elif ev > s.get('ev', -9):
        s.update({'o': o, 'ev': round(ev, 4), 'ps': r.get('ps')})
for k, s in S.items():
    if k in top and top[k][0] > 0:
        s.pop('out', None)
    elif 'out' not in s:
        s['out'] = now.strftime('%Y-%m-%dT%H:%MZ')

# 永久記錄（每日精選回顧用）：第一次入榜嗰陣嘅選項同賠率，保留 35 日
HF = 'pk_hist.json'
H = json.load(open(HF, encoding='utf-8')) if os.path.exists(HF) else {}
for k, (ev, o, r) in top.items():
    if ev > 0 and k not in H:
        H[k] = {'sp': MM[k][0], 'utc': MM[k][1]['utc'], 'm': r['m'], 's': r['s'], 'line': r.get('line'), 'o': o, 'ev': round(ev, 4), 'ps': r.get('ps'), 't': now.strftime('%Y-%m-%dT%H:%MZ')}
H = {k: v for k, v in H.items() if ts(v) > now - dt.timedelta(days=35)}
json.dump(H, open(HF, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
out = []
for k, s in list(S.items()):
    if k not in MM or ts(MM[k][1]) < now - dt.timedelta(hours=12):
        S.pop(k); continue
    if not s.get('out') or ts(MM[k][1]) <= now: continue
    sp, m = MM[k]
    r = next((x for x in m['mkts'] if x['m'] == s['m'] and x['s'] == s['s'] and x.get('line') == s.get('line')), None)
    o2, ev2 = best(r) if r else (None, None)
    rank = next((i + 1 for i, (_, kk, _, _) in enumerate(L) if kk == k), None)
    why = []
    if o2 and o2 < s['o'] - 0.005: why.append(f"賠率由 {s['o']:.2f} 跌到 {o2:.2f}")
    if r and s.get('ps') and r.get('ps') is not None and abs(r['ps'] - s['ps']) >= 0.005:
        why.append(f"模型勝率由 {s['ps']*100:.1f}% {'升' if r['ps']>s['ps'] else '跌'}到 {r['ps']*100:.1f}%")
    if ev2 is not None and ev2 > 0 and rank and rank > 6: why.append('其他場次更抵，排到第 %d' % rank)
    out.append({'k': k, 'sp': sp, 'utc': m['utc'], 'home': m['home'], 'away': m['away'], 'lg': m.get('lg'),
                'm': s['m'], 's': s['s'], 'line': s.get('line'), 'o0': s['o'], 'ev0': s['ev'], 'ps0': s.get('ps'),
                'o': o2, 'ev': None if ev2 is None else round(ev2, 4), 'ps': r.get('ps') if r else None,
                'in': s['t'], 'out': s['out'], 'why': why})
out.sort(key=lambda x: x['utc'])
D['pk_drop'] = out

# ---------- 今日一場（12/20 起）：最多 2 場，要過基本條件，再睇三個方向（模型一致、市場同向、AI 支持）最少中 2 個 ----------
# v2（12/22 晚起，用戶要求）：AI 要冇壞消息而且支持多過反對先算中一個方向；v1 係冇壞消息就算。兩版成績分開計
ONE = {'ps': .55, 'omin': 1.70, 'omax': 2.50, 'need': 2, 'n': 2}
SIDE = {'主勝': '主', '主': '主', '客勝': '客', '客': '客'}
def settle(m, s_, line, o, hs, as_):
    if m == '勝負':
        w = {'主勝': hs > as_, '客勝': as_ > hs, '和': hs == as_}[s_]; return o - 1 if w else -1.
    base = (hs - as_) if (m == '讓球' and s_ == '主') else (as_ - hs) if m == '讓球' else (hs + as_) if s_ == '大' else -(hs + as_)
    ln = float(line) if m == '讓球' else (-float(line) if s_ == '大' else float(line))
    q = round(ln * 4) % 2 == 1; parts = [ln - .25, ln + .25] if q else [ln]; t = 0
    for h_ in parts:
        d_ = base + h_; t += (o - 1 if d_ > 1e-9 else -1. if d_ < -1e-9 else 0.) / len(parts)
    return round(t, 4)
def ai_chk(m, r):
    """回傳 (狀態, 文字)：veto 否決；bad 有重要壞消息；sup 支持多過反對；opp 反對多過支持；neu 冇表態／打和；none 冇分析"""
    a = m.get('ai') or {}
    E = [v for v in [a] + list((a.get('arena') or {}).values()) if v and 'flags' in v and not v.get('nd')]
    if not E: return 'none', 'AI：今次冇分析'
    hit = lambda v: any(f.get('ok') is not False for f in (v.get('flags') or [])) and any(z.get('m') == r['m'] and z.get('s') == r['s'] for z in (v.get('veto') or []))
    if (not a.get('nd') and hit(a)) or 2 * sum(hit(v) for v in E) >= len(E): return 'veto', 'AI 否決'
    sd = SIDE.get(r['s'])
    bad = [f for v in E for f in (v.get('flags') or []) if f.get('ok') and sd and f.get('side') == sd and f.get('impact') == '大']
    if bad: return 'bad', 'AI 消息：' + (bad[0].get('fact') or '')[:40]
    y, n = ai_votes(m, r)
    if y > n: return 'sup', f'AI：{y} 個支持、{n} 個反對，冇壞消息'
    if n > y: return 'opp', f'AI：{n} 個反對、{y} 個支持'
    return 'neu', 'AI：冇壞消息，但未有支持' if not y else f'AI：{y} 個支持、{n} 個反對，打和'
def ai_votes(m, r):
    """計票同 track.py votes() 一樣（可以同「支持／反對」成績對得返）；唔計已停用同輪換觀察嘅 AI、照抄模型機會率嘅主 AI"""
    a = m.get('ai') or {}
    E = [v for nm, v in [('', a)] + list((a.get('arena') or {}).items()) if v and not v.get('nd') and not v.get('obs') and nm not in CUT]
    hv = lambda t: t in ('勝負', '讓球'); o = best(r)[0]; y = n = 0
    for v in E:
        p = None
        if r['m'] == '勝負':
            q = v.get('p3') or v.get('ml'); i = {'主勝': 0, '和': 1, '客勝': len(q or []) - 1}[r['s']]; p = q[i] if q else None
        elif r['m'] == '大小' and (v.get('ou') or {}).get('line') == r.get('line') and v['ou'].get('over') is not None:
            p = v['ou']['over'] if r['s'] == '大' else 1 - v['ou']['over']
        L_ = v.get('lean') or []
        if p is not None and abs(p - r['ps']) < .006 and not v.get('ind'): continue
        if p is not None: y += p * o > 1; n += p * o <= 1
        elif any(l.get('m') in (r['m'],) + (('勝負', '讓球') if hv(r['m']) else ()) and SIDE.get(l.get('s'), l.get('s')) == SIDE.get(r['s'], r['s']) for l in L_): y += 1
        elif any(l.get('m') == r['m'] or (hv(l.get('m')) and hv(r['m'])) for l in L_): n += 1
    return y, n
def checks(m, r):
    st, at = ai_chk(m, r); ck = []
    if r.get('ag') is not None and r.get('n'): ck.append(['模型一致', r['ag'] * 3 >= r['n'] * 2, f"單模型 {r['ag']}/{r['n']} 個睇好"])
    else: ck.append(['模型一致', False, '冇單模型數據'])
    o1 = r.get('o1')
    ck.append(['市場同向', bool(o1 and r['o'] <= o1 - .01), f"開盤 {o1:.2f} → 而家 {r['o']:.2f}" if o1 else '冇開盤賠率'])
    ck.append(['AI', st == 'sup', at])
    return st, at, ck
OF = 'one_hist.json'
OH = json.load(open(OF, encoding='utf-8')) if os.path.exists(OF) else {}
day = lambda utc: (dt.datetime.fromisoformat(utc.replace('Z', '+00:00')) + dt.timedelta(hours=2)).strftime('%Y-%m-%d')
C1 = []
for sp in ('football', 'nba'):
    for m in (D.get('markets') or {}).get(sp) or []:
        h = (ts(m) - now).total_seconds() / 3600
        if not (0 < h <= 24): continue
        k = f"{sp}|{m['utc']}|{m['home']}|{m['away']}"
        for r in m.get('mkts') or []:
            if r.get('pb') not in PR or not r.get('o') or (r.get('ps') or 0) < ONE['ps']: continue
            if sp == 'nba' and r['m'] == '讓球': continue
            o, ev = best(r)
            if ev is None or ev <= 0 or not (ONE['omin'] <= o <= ONE['omax']): continue
            st, at, ck = checks(m, r)
            if st == 'veto': continue
            sc = sum(1 for c in ck if c[1])
            if sc >= ONE['need']: C1.append((sc, r['ps'], k, sp, m, r, o, ev, ck))
C1.sort(key=lambda x: (-x[0], -x[1]))
for sc, ps, k, sp, m, r, o, ev, ck in C1:
    if k in OH: continue
    d0 = day(m['utc'])
    if sum(1 for v in OH.values() if v['d'] == d0) >= ONE['n']: continue
    OH[k] = {'v': 2, 'd': d0, 'sp': sp, 'utc': m['utc'], 'home': m['home'], 'away': m['away'], 'lg': m.get('lg'), 'm': r['m'], 's': r['s'], 'line': r.get('line'),
             'o': o, 'ps': r['ps'], 'ev': round(ev, 4), 'sc': sc, 'ck': ck, 'fo': r.get('fo'), 'bk': r.get('bb') if o == r.get('ob') else None, 't': now.strftime('%Y-%m-%dT%H:%MZ')}
TM = (D.get('track') or {}).get('matches') or {}
for k, v in OH.items():
    x = TM.get(k)
    if v.get('pnl') is None and x and x.get('res'):
        try: v['pnl'] = settle(v['m'], v['s'], v.get('line'), v['o'], *x['res'])
        except Exception as e: print('one settle', k, e)
    if k in MM and v.get('pnl') is None:  # 未開波：更新而家嘅賠率同 AI 狀態（只作顯示，唔改鎖定賠率）
        r = next((z for z in MM[k][1].get('mkts') or [] if z['m'] == v['m'] and z['s'] == v['s'] and z.get('line') == v.get('line')), None)
        if r and r.get('o'):
            st, at, ck = checks(MM[k][1], r); o_, e_ = best(r); v['o_now'] = o_; v['ai_now'] = [st, at]; v['ck_now'] = ck
            # 而家仲啱唔啱條件（只作提示，唔改鎖定記錄）
            v['no'] = 'AI 否決' if st == 'veto' else 'AI 有壞消息' if st == 'bad' else '三個方向只中 %d 個' % sum(1 for c in ck if c[1]) if sum(1 for c in ck if c[1]) < ONE['need'] else '賠率跌到 %.2f，唔抵' % o_ if e_ is None or e_ <= 0 or o_ < ONE['omin'] else ''
        else: v['no'] = '而家冇賠率，核對唔到'; v['ai_now'] = v['ck_now'] = None
OH = {k: v for k, v in OH.items() if ts(v) > now - dt.timedelta(days=120)}
json.dump(OH, open(OF, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
# 已開波嘅精選（12/21 起）：開波後 4 個鐘內、未有結果，網站會按時間自動收走
PL = []
for src_, Hx in (('one', OH), ('pk', H)):
    for k, v in Hx.items():
        st0 = ts(v)
        if not (now - dt.timedelta(hours=4) < st0 <= now + dt.timedelta(hours=3)): continue
        if ((TM.get(k) or {}).get('res')) or any(z['k'] == k for z in PL): continue
        sp_, _, hm, aw = k.split('|', 3)
        PL.append({'k': k, 'sp': sp_, 'utc': v['utc'], 'home': hm, 'away': aw, 'lg': (MM.get(k, (0, {}))[1] or {}).get('lg') or v.get('lg'),
                   'm': v['m'], 's': v['s'], 'line': v.get('line'), 'o': v['o'], 'ps': v.get('ps'), 'one': src_ == 'one'})
# 賽前快照（12/22 起）：開波後賠率會清走，所以開波前 3 個鐘起每次更新都留低成場分析，開波後畀走地頁睇返
SF = 'pk_snap.json'
SN = json.load(open(SF, encoding='utf-8')) if os.path.exists(SF) else {}
LV = {z['k']: z for z in (D.get('fb_live') or {}).get('m') or []}
for k, (sp, m) in MM.items():
    h = (ts(m) - now).total_seconds() / 3600
    if 0 < h <= 3 and any(r.get('o') for r in m.get('mkts') or []):
        v = {a: b for a, b in m.items() if a not in ('books', 'espn', 'fair_src')}; v['sport'] = sp
        if v.get('ai'): v['ai'] = {a: b for a, b in v['ai'].items() if a not in ('prev', 'first', 'xp')}
        if k in LV: v['lv'] = {a: LV[k][a] for a in ('sl', 'id', 'lam')}
        SN[k] = v
SN = {k: v for k, v in SN.items() if ts(v) > now - dt.timedelta(hours=3)}
json.dump(SN, open(SF, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
D['pk_full'] = {k: v for k, v in SN.items() if ts(v) <= now + dt.timedelta(minutes=20)}
for z in PL:
    v = (SN.get(z['k']) or {}).get('lv') or LV.get(z['k'])
    if v: z.update({a: v[a] for a in ('sl', 'id', 'lam')})
D['pk_live'] = sorted(PL, key=lambda z: z['utc'])
def recs(ver):
    S1 = [v for v in OH.values() if v.get('pnl') is not None and v.get('v', 1) == ver]
    return {'n': len(S1), 'win': sum(1 for v in S1 if v['pnl'] > 0), 'push': sum(1 for v in S1 if v['pnl'] == 0), 'pnl': round(sum(v['pnl'] for v in S1), 2)}
# ---------- 今晚最後檢查（12/22 起）：21:30–00:30，瞓前 AI 分析完就通知一次；之後有新入選先再通知 ----------
NF = 'one_night.json'
NG = json.load(open(NF, encoding='utf-8')) if os.path.exists(NF) else {}
def zhn():
    try: return {(a or b).replace("\\'", "'"): c or d for a, b, c, d in re.findall(r"""(?:'((?:[^'\\]|\\.)+)'|"([^"]+)")\s*:\s*(?:'([^']+)'|"([^"]+)")""", open('../site/names.js', encoding='utf-8').read())}
    except Exception: return {}
def night():
    hk = now + dt.timedelta(hours=8); late = hk.hour < 1
    if not ((hk.hour, hk.minute) >= (21, 30) or (late and hk.minute <= 30)): return
    b = hk - dt.timedelta(days=1) if late else hk; d = b.strftime('%Y-%m-%d')
    if NG.get('d') != d: NG.clear(); NG.update({'d': d, 'k': []})
    end = b.replace(hour=11, minute=0, second=0, microsecond=0) + dt.timedelta(days=1) - dt.timedelta(hours=8)
    N = sorted([(k, v) for k, v in OH.items() if k in MM and now < ts(v) <= end], key=lambda z: z[1]['utc'])
    wait = not late and (hk.hour, hk.minute) < (22, 30)
    def fresh(k):
        a = (MM[k][1].get('ai') or {}).get('asof') or ''
        try: return (hk.replace(tzinfo=None) - dt.datetime.strptime(a[:16], '%Y-%m-%d %H:%M')).total_seconds() < 9000
        except ValueError: return False
    new = [z for z in N if z[0] not in NG['k']]
    if wait and (not N or not all(fresh(k) for k, _ in N)): return
    if not new and NG.get('t'): return
    Z = zhn(); T_ = []
    for k, v in new:
        h = ts(v) + dt.timedelta(hours=8); s = v['s'] + (' %g' % v['line'] if v.get('line') is not None else '')
        old = '' if fresh(k) else '（AI 今晚未更新到，用早前分析）'
        T_.append(f"{'唔建議' if v.get('no') else '合條件'}：{Z.get(v['home'], v['home'])} vs {Z.get(v['away'], v['away'])}　{h:%H:%M}\n{v['m']} {s}　賠率 {v['o']:.2f} 或以上\n"
                  + (f"原因：{v['no']}\n" if v.get('no') else '') + ((v.get('ai_now') or ['', ''])[1] or 'AI：冇資料') + old)
    ok = sum(1 for _, v in new if not v.get('no'))
    if send('今晚最後檢查：' + (f'{ok} 注合條件' if ok else '冇注合條件，唔落都得'), '\n\n'.join(T_) or '今晚冇一場夠條件。'):
        NG['k'] += [k for k, _ in new]; NG['t'] = now.strftime('%Y-%m-%dT%H:%MZ')
def send(title, msg):
    tp = os.environ.get('NTFY_TOPIC')
    if not tp: print('night: no topic'); return False
    try:
        r = requests.post('https://ntfy.sh/', json={'topic': tp, 'title': title, 'message': msg, 'priority': 4, 'tags': ['soccer'], 'click': 'https://kongchunhoi0802-jpg.github.io/sports-model-workbench/'}, timeout=15)
        print('night push', r.status_code); return r.ok
    except Exception as e: print('night push fail', type(e).__name__); return False
try: night()
except Exception as e: print('night fail', repr(e)[:120])
json.dump(NG, open(NF, 'w', encoding='utf-8'), ensure_ascii=False)
D['one'] = {'rule': ONE, 'from': '2026-12-22', 'v': 2, 'night': NG, 'now': sorted([dict(v, k=k) for k, v in OH.items() if v.get('pnl') is None and ts(v) > now], key=lambda v: v['utc']),
            'rec': recs(2), 'rec1': recs(1),
            'last': sorted([dict(v, k=k) for k, v in OH.items() if v.get('pnl') is not None], key=lambda v: v['utc'])[-6:]}
json.dump(S, open(F, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
json.dump(D, open('data.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('pk_drop', len(out), 'seen', len(S))
