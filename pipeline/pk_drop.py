"""今日精選「跌出榜」：曾經入過今日精選頭 6 名而且期望值正數，之後跌出咗嘅場次。
用同網站 pkBuild 差唔多嘅規則（24 小時內、勝率 50%+、Blend 模型、NBA 唔計讓分、用最高賠率計期望值），
每次更新記低，輸出到 data.json 嘅 pk_drop。"""
import json, os, datetime as dt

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
json.dump(S, open(F, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
json.dump(D, open('data.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('pk_drop', len(out), 'seen', len(S))
