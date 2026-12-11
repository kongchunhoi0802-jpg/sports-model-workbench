"""走地建議記錄：每次更新（約 15 分鐘）記低進行中 NBA 比賽嘅模型建議，完場後自動對結果。
唔使 AI、唔使賠率 API，只讀 ESPN 免費比分。輸出 live_log.json，並寫入 data.json['live_log']。
"""
import json, os, math, datetime as dt, urllib.request

UA = {'User-Agent': 'Mozilla/5.0'}
ESPN = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/'
LOG = 'live_log.json'


def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=25) as r:
            return json.load(r)
    except Exception as e:
        print('live_log get error', u[-40:], e); return None


def ncdf(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def clock_min(s):
    s = str(s or '0')
    if ':' in s:
        a, b = s.split(':'); return int(a) + float(b) / 60
    try: return float(s) / 60
    except ValueError: return 0.0


def remain(per, clk):
    c = clock_min(clk); return (4 - per) * 12 + c if per <= 4 else c


M = json.load(open('live_model.json')) if os.path.exists('live_model.json') else {}
A, SIG, G, C = M.get('a', 1.63), M.get('sig', 19.7), M.get('g', 0.5), M.get('c', 1.0)


def winp(m, mu, rem):
    if rem <= 0.001: return 1.0 if m > 0 else 0.0 if m < 0 else 0.5
    r = rem / 48; return ncdf(C * (m + A * mu * r) / (SIG * r ** G))


def main():
    L = json.load(open(LOG)) if os.path.exists(LOG) else {'games': {}}
    now = dt.datetime.now(dt.timezone.utc)
    days = {(now - dt.timedelta(hours=5) + dt.timedelta(days=d)).strftime('%Y%m%d') for d in (-1, 0)}
    for d in sorted(days):
        sb = get(ESPN + f'scoreboard?dates={d}') or {}
        for ev in sb.get('events', []):
            comp = ev['competitions'][0]; st = comp['status']; state = st['type']['state']
            h = next(c for c in comp['competitors'] if c['homeAway'] == 'home'); a = next(c for c in comp['competitors'] if c['homeAway'] == 'away')
            gid = ev['id']; g = L['games'].get(gid)
            if state == 'pre':
                o = (comp.get('odds') or [{}])[0]
                if o.get('spread') is not None:
                    L.setdefault('spread', {})[gid] = float(o['spread'])
                continue
            if g is None:
                if state != 'in': continue
                g = L['games'][gid] = dict(date=ev['date'][:10], h=h['team']['displayName'], a=a['team']['displayName'], recs=[])
            if state == 'in':
                sp = (L.get('spread') or {}).get(gid)
                if sp is None:
                    s = get(ESPN + f'summary?event={gid}') or {}
                    sp = next((float(p['spread']) for p in s.get('pickcenter') or [] if p.get('spread') is not None), None)
                    if sp is not None: L.setdefault('spread', {})[gid] = sp
                mu = 0.0 if sp is None else -sp
                per = st.get('period') or 1; clk = st.get('displayClock'); rem = remain(per, clk)
                hs, as_ = int(h.get('score') or 0), int(a.get('score') or 0)
                p = winp(hs - as_, mu, rem); hf = p >= 0.5; pf = p if hf else 1 - p
                el = 48 - rem if per <= 4 else 48
                if 10 <= el <= 24.01 and rem >= 6 and hs != as_ and 0.2 <= 1 - pf <= 0.45:  # 走地冷門細注：第 1 節完至半場
                    g.setdefault('dogs', [])
                    lab = ('第%d節 %s' % (per, clk))
                    if not g['dogs'] or g['dogs'][-1][0] != lab:
                        g['dogs'].append([lab, as_, hs, 'a' if hf else 'h', round(1 - pf, 3), round(1.04 / (1 - pf), 2), now.strftime('%H:%MZ')])
                if rem >= 6 and 0.7 <= pf <= 0.85:  # 同網頁一樣（穩陣模式）：勝率 70%–85%、剩 6 分鐘以上先建議
                    lab = ('第%d節 %s' % (per, clk)) if per <= 4 else ('加時 %s' % clk)
                    if not g['recs'] or g['recs'][-1][0] != lab:
                        g['recs'].append([lab, as_, hs, 'h' if hf else 'a', round(pf, 3), round(1.04 / pf, 2), now.strftime('%H:%MZ')])
            elif state == 'post' and 'fin' not in g:
                g['fin'] = [int(a.get('score') or 0), int(h.get('score') or 0)]
    # 只保留 45 日
    cut = (now - dt.timedelta(days=45)).strftime('%Y-%m-%d')
    L['games'] = {k: v for k, v in L['games'].items() if v['date'] >= cut}
    L['spread'] = {k: v for k, v in (L.get('spread') or {}).items() if k in L['games'] or len(L.get('spread', {})) < 200}
    json.dump(L, open(LOG, 'w'), ensure_ascii=False, separators=(',', ':'))
    # 統計：每場只計「第一個建議」（避免同一場重複計數），另計全部快照
    first = []; allr = []
    for v in L['games'].values():
        if 'fin' not in v or not v['recs']: continue
        hw = v['fin'][1] > v['fin'][0]
        for i, r in enumerate(v['recs']):
            won = (r[3] == 'h') == hw
            allr.append((r[4], won))
            if i == 0: first.append((r[4], won))
    dogs = []
    for v in L['games'].values():
        if 'fin' in v and v.get('dogs'):
            r = v['dogs'][0]; dogs.append((r[4], (r[3] == 'h') == (v['fin'][1] > v['fin'][0])))
    S = lambda X: dict(n=len(X), hit=round(sum(w for _, w in X) / len(X), 3) if X else None, exp=round(sum(p for p, _ in X) / len(X), 3) if X else None)
    out = dict(asof=now.strftime('%Y-%m-%dT%H:%MZ'), first=S(first), all=S(allr), dog=S(dogs),
               games=sorted(([k] + [v['date'], v['a'], v['h'], v.get('fin'), v['recs'][-12:], v.get('dogs', [])[:3]] for k, v in L['games'].items() if v['recs'] or v.get('dogs')),
                            key=lambda x: (x[1], x[0]), reverse=True)[:25])
    if os.path.exists('data.json'):
        D = json.load(open('data.json')); D['live_log'] = out
        json.dump(D, open('data.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    print('live_log: games', len(L['games']), 'graded first', out['first'], 'all', out['all'])


if __name__ == '__main__':
    main()
