"""NBA 走地模型：收集每場逐球紀錄的快照，校準即時勝率，並測試命中率、走勢、犯規等因素。
用法：python live_bt.py        （增量更新 live_cache.json，然後擬合並輸出 live_model.json）
"""
import json, os, re, math, datetime as dt, concurrent.futures as cf, urllib.request
import numpy as np
from scipy.optimize import minimize
from scipy.stats import norm

UA = {'User-Agent': 'Mozilla/5.0'}
SB = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={}&limit=50'
SUM = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={}'
CACHE = 'live_cache.json'
SNAP_T = [6, 12, 18, 24, 30, 36, 39, 42, 45]  # 已過分鐘
SEASONS = [('2025-26', dt.date(2025, 10, 21), dt.date(2026, 4, 12)),
           ('2026-27', dt.date(2026, 10, 20), dt.date.today() - dt.timedelta(days=1))]


def get(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.load(r)
        except Exception:
            if i == tries - 1:
                return None


def clock_sec(s):
    s = str(s or '0')
    if ':' in s:
        m, x = s.split(':'); return int(m) * 60 + float(x)
    try: return float(s)
    except ValueError: return 0.0


def elapsed(period, clock):
    c = clock_sec(clock) / 60
    if period <= 4: return (period - 1) * 12 + 12 - c
    return 48 + (period - 5) * 5 + 5 - c


def foul_lim(el):  # 犯規麻煩門檻：按節數
    return 2 if el < 12 else 3 if el < 24 else 4 if el < 36 else 5


def parse(ev_id, season):
    d = get(SUM.format(ev_id))
    if not d: return None
    comp = d['header']['competitions'][0]
    if not comp['status']['type'].get('completed'): return None
    tm = {c['homeAway']: c for c in comp['competitors']}
    hid, aid = tm['home']['id'], tm['away']['id']
    hs, as_ = int(tm['home']['score']), int(tm['away']['score'])
    spread = None
    for pc in d.get('pickcenter') or []:
        if pc.get('spread') is not None:
            spread = float(pc['spread']); break
    wp = {w['playId']: w['homeWinPercentage'] for w in d.get('winprobability') or []}
    st = {t: dict(fga=0, fgm=0, tpa=0, tpm=0, fta=0, ftm=0, orb=0, to=0) for t in (hid, aid)}
    pf = {}  # 球員犯規
    pteam = {}
    hist = []  # (elapsed, margin)
    snaps, k = [], 0
    last_wp = None
    plays = d.get('plays') or []
    if len(plays) < 150: return None
    def snap(T):
        el = T
        m5 = None
        for e, mg in reversed(hist):
            if e <= T - 5: m5 = mg; break
        cur = hist[-1][1] if hist else 0
        lim = foul_lim(T - 0.01)
        ft = {t: sum(1 for p, n in pf.items() if pteam.get(p) == t and n >= lim) for t in (hid, aid)}
        h, a = st[hid], st[aid]
        return dict(t=T, m=cur, run5=cur - (m5 if m5 is not None else 0),
                    h=dict(h), a=dict(a), fth=ft[hid], fta_=ft[aid], wp=last_wp)
    for p in plays:
        per = p.get('period', {}).get('number', 1)
        el = elapsed(per, p.get('clock', {}).get('displayValue'))
        while k < len(SNAP_T) and el > SNAP_T[k] and per <= 4:
            snaps.append(snap(SNAP_T[k])); k += 1
        tid = (p.get('team') or {}).get('id')
        txt = (p.get('type') or {}).get('text', '')
        if tid in st:
            s = st[tid]
            if p.get('shootingPlay'):
                pa = p.get('pointsAttempted') or (1 if 'Free Throw' in txt else 2)
                made = bool(p.get('scoringPlay'))
                if pa == 1 or 'Free Throw' in txt:
                    s['fta'] += 1; s['ftm'] += made
                else:
                    s['fga'] += 1; s['fgm'] += made
                    if pa == 3: s['tpa'] += 1; s['tpm'] += made
            if txt == 'Offensive Rebound': s['orb'] += 1
            if 'Turnover' in txt: s['to'] += 1
            if 'Foul' in txt and 'Turnover' not in txt and 'Technical' not in txt and p.get('participants'):
                pid = p['participants'][0]['athlete']['id']
                pf[pid] = pf.get(pid, 0) + 1; pteam[pid] = tid
        hist.append((el, p.get('homeScore', 0) - p.get('awayScore', 0)))
        if p.get('id') in wp: last_wp = wp[p['id']]
    while k < len(SNAP_T):
        snaps.append(snap(SNAP_T[k])); k += 1
    return dict(id=ev_id, season=season, date=comp['date'][:10], home=tm['home']['team']['abbreviation'],
                away=tm['away']['team']['abbreviation'], hid=hid, aid=aid, hs=hs, as_=as_, spread=spread,
                ot=max((p.get('period', {}).get('number', 1) for p in plays), default=4) > 4, snaps=snaps,
                fin=dict(h=st[hid], a=st[aid]))


def collect():
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    todo = []
    for sea, d0, d1 in SEASONS:
        d = d0
        dates = []
        while d <= d1:
            dates.append(d); d += dt.timedelta(days=1)
        known = {g['date'] for g in cache.values() if g['season'] == sea}
        dates = [x for x in dates if x.isoformat() not in known or x >= d1 - dt.timedelta(days=2)]
        with cf.ThreadPoolExecutor(12) as ex:
            for x, sb in zip(dates, ex.map(lambda x: get(SB.format(x.strftime('%Y%m%d'))), dates)):
                for e in (sb or {}).get('events', []):
                    if e['id'] in cache: continue
                    if e['status']['type'].get('completed') and e.get('season', {}).get('type', 2) in (2, 3):
                        todo.append((e['id'], sea))
    print('live: new games', len(todo))
    with cf.ThreadPoolExecutor(12) as ex:
        for (eid, sea), g in zip(todo, ex.map(lambda t: parse(*t), todo)):
            if g: cache[eid] = g
    json.dump(cache, open(CACHE, 'w'), separators=(',', ':'))
    return cache


# ---------------- 模型 ----------------
def base_z(m, mu, r, a, sig):
    return (m + a * mu * r) / (sig * np.sqrt(np.maximum(r, 1e-3)) + 1e-9)


def team_priors(games):
    """每隊賽前（截至該場之前）的三分命中率，及聯盟平均。"""
    tot = {}
    pri = {}
    for g in sorted(games, key=lambda g: g['date']):
        for side, tid in (('h', g['hid']), ('a', g['aid'])):
            t = tot.setdefault((g['season'], tid), [0, 0, 0, 0])
            pri[(g['id'], side)] = ((t[1] + 36 * 3) / (t[0] + 300), (t[3] + 47 * 3) / (t[2] + 260))
            f = g['fin'][side]; t[0] += f['tpa']; t[1] += f['tpm']; t[2] += f['fga'] - f['tpa']; t[3] += f['fgm'] - f['tpm']
    return pri, tot


def features(g, s, pri):
    h, a = s['h'], s['a']
    p3h, p2h = pri[(g['id'], 'h')]; p3a, p2a = pri[(g['id'], 'a')]
    # 手風：實際入球減「按該隊賽前命中率」應有入球（分數）
    l3 = 3 * ((h['tpm'] - h['tpa'] * p3h) - (a['tpm'] - a['tpa'] * p3a))
    l2 = 2 * (((h['fgm'] - h['tpm']) - (h['fga'] - h['tpa']) * p2h) - ((a['fgm'] - a['tpm']) - (a['fga'] - a['tpa']) * p2a))
    lft = (h['ftm'] - h['fta'] * 0.78) - (a['ftm'] - a['fta'] * 0.78)
    # 出手機會：出手 + 0.44 罰球 − 失誤 + 前場籃板（反映「打法」而非手風）
    poss = (h['fga'] + 0.44 * h['fta'] + h['orb'] - h['to']) - (a['fga'] + 0.44 * a['fta'] + a['orb'] - a['to'])
    return dict(l3=l3, l2=l2, lft=lft, poss=poss, run5=s['run5'], foul=s['fth'] - s['fta_'])


FEATS = ['l3', 'l2', 'lft', 'poss', 'run5', 'foul']
FNAME = {'l3': '三分手風', 'l2': '兩分手風', 'lft': '罰球手風', 'poss': '出手機會差', 'run5': '近 5 分鐘走勢', 'foul': '犯規麻煩人數差'}


def build(games):
    pri, tot = team_priors(games)
    rows = []
    for g in games:
        if g['spread'] is None: continue
        y = 1 if g['hs'] > g['as_'] else 0
        for s in g['snaps']:
            if s['t'] >= 48: continue
            r = (48 - s['t']) / 48
            f = features(g, s, pri)
            rows.append(dict(gid=g['id'], season=g['season'], t=s['t'], m=s['m'], mu=-g['spread'], r=r, y=y, wp=s['wp'], **f))
    return rows, pri, tot


def ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6); return -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))


def fit_base(R):
    m, mu, r, y = (np.array([x[k] for x in R], float) for k in ('m', 'mu', 'r', 'y'))
    f = lambda th: ll(norm.cdf(base_z(m, mu, r, th[0], th[1])), y)
    res = minimize(f, [1.0, 12.0], method='Nelder-Mead')
    return res.x


def fit_factors(R, a, sig, feats):
    m, mu, r, y = (np.array([x[k] for x in R], float) for k in ('m', 'mu', 'r', 'y'))
    X = np.array([[x[k] for k in feats] for x in R], float)
    z0 = base_z(m, mu, r, a, sig)
    def f(b):
        z = z0 + (X * b).sum(1) / (sig * np.sqrt(np.maximum(r, 1e-3)))
        return ll(norm.cdf(z), y)
    res = minimize(f, np.zeros(len(feats)), method='BFGS')
    return res.x


def predict(R, a, sig, b=None, feats=FEATS):
    m, mu, r = (np.array([x[k] for x in R], float) for k in ('m', 'mu', 'r'))
    z = base_z(m, mu, r, a, sig)
    if b is not None:
        X = np.array([[x[k] for k in feats] for x in R], float)
        z = z + (X * b).sum(1) / (sig * np.sqrt(np.maximum(r, 1e-3)))
    return norm.cdf(z)


def main():
    games = list(collect().values())
    rows, pri, tot = build(games)
    tr = [x for x in rows if x['season'] == '2025-26']
    te = [x for x in rows if x['season'] == '2026-27']
    ytr = np.array([x['y'] for x in tr]); yte = np.array([x['y'] for x in te])
    a, sig = fit_base(tr)
    p_te = predict(te, a, sig)
    out = dict(generated=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'), a=round(a, 4), sig=round(sig, 3),
               n_train=sum(1 for g in games if g['season'] == '2025-26' and g['spread'] is not None),
               n_test=sum(1 for g in games if g['season'] == '2026-27' and g['spread'] is not None))
    # ESPN 對照（只限有 wp 的快照）
    wte = [i for i, x in enumerate(te) if x['wp'] is not None]
    out['ll_base'] = round(ll(p_te, yte), 4)
    out['ll_espn'] = round(ll(np.array([te[i]['wp'] for i in wte]), yte[wte]), 4) if wte else None
    out['ll_base_on_espn'] = round(ll(p_te[wte], yte[wte]), 4) if wte else None
    out['ll_spread_only'] = round(ll(norm.cdf(a * np.array([x['mu'] for x in te]) / sig), yte), 4)
    # 因素測試：(1) 上季擬合、本季測試；(2) 兩季按場次分 5 組交叉驗證
    gids = sorted({x['gid'] for x in rows}); rng = np.random.default_rng(1)
    fold = {g: int(rng.integers(0, 5)) for g in gids}
    F = np.array([fold[x['gid']] for x in rows]); yall = np.array([x['y'] for x in rows])
    R = np.array(rows, dtype=object)
    P0 = np.zeros(len(rows)); PF = {f: np.zeros(len(rows)) for f in FEATS}
    for k in range(5):
        trk, tek = list(R[F != k]), list(R[F == k])
        ak, sk = fit_base(trk); P0[F == k] = predict(tek, ak, sk)
        for ft in FEATS:
            PF[ft][F == k] = predict(tek, ak, sk, fit_factors(trk, ak, sk, [ft]), [ft])
    fac = []
    rng = np.random.default_rng(7)
    G = np.array([fold[x['gid']] * 0 + gids.index(x['gid']) for x in rows])
    for ft in FEATS:
        b = fit_factors(tr, a, sig, [ft])
        p = predict(te, a, sig, b, [ft])
        imp = ll(p_te, yte) - ll(p, yte)
        cv = ll(P0, yall) - ll(PF[ft], yall)
        # 自助法：按場次重抽交叉驗證結果
        boots = []
        for _ in range(200):
            pick = rng.integers(0, len(gids), len(gids))
            cnt = np.bincount(pick, minlength=len(gids))[G]
            w = cnt / cnt.sum()
            l0 = -np.sum(w * (yall * np.log(np.clip(P0, 1e-6, 1)) + (1 - yall) * np.log(np.clip(1 - P0, 1e-6, 1))))
            l1 = -np.sum(w * (yall * np.log(np.clip(PF[ft], 1e-6, 1)) + (1 - yall) * np.log(np.clip(1 - PF[ft], 1e-6, 1))))
            boots.append(l0 - l1)
        lo, hi = np.percentile(boots, [5, 95])
        fac.append(dict(k=ft, name=FNAME[ft], coef=round(float(b[0]), 4), imp=round(float(imp) * 1000, 3),
                        cv=round(float(cv) * 1000, 3), lo=round(float(lo) * 1000, 3), hi=round(float(hi) * 1000, 3),
                        use=bool(lo > 0 and imp > 0)))
    out['factors'] = fac
    out['ll_cv'] = round(float(ll(P0, yall)), 4)
    use = [f['k'] for f in fac if f['use']]
    if use:
        b = fit_factors(tr + te, a, sig, use)
        out['coefs'] = {k: round(float(v), 4) for k, v in zip(use, b)}
    else:
        out['coefs'] = {}
    # 反超表：落後一方最後勝出的比例（兩季合計）
    allr = tr + te
    pa = predict(allr, a, sig)
    tab = []
    for T in [12, 24, 36, 42]:
        for lo_, hi_ in [(5, 9), (10, 14), (15, 19), (20, 99)]:
            idx = [i for i, x in enumerate(allr) if x['t'] == T and lo_ <= abs(x['m']) <= hi_]
            if not idx: continue
            act = np.mean([(allr[i]['y'] == 1) == (allr[i]['m'] < 0) for i in idx])
            mod = np.mean([pa[i] if allr[i]['m'] < 0 else 1 - pa[i] for i in idx])
            # 落後一方是賽前熱門
            fav = [i for i in idx if (allr[i]['mu'] > 0) == (allr[i]['m'] < 0) and abs(allr[i]['mu']) >= 4]
            actf = np.mean([(allr[i]['y'] == 1) == (allr[i]['m'] < 0) for i in fav]) if len(fav) >= 15 else None
            tab.append(dict(t=T, lo=lo_, hi=hi_, n=len(idx), act=round(act, 3), mod=round(mod, 3),
                            nf=len(fav), actf=None if actf is None else round(actf, 3)))
    out['comeback'] = tab
    # 校準（測試季，按模型機率分組）
    cal = []
    for lo_ in np.arange(0, 1, 0.1):
        idx = (p_te >= lo_) & (p_te < lo_ + 0.1)
        if idx.sum() >= 20:
            cal.append(dict(lo=round(lo_, 1), n=int(idx.sum()), p=round(float(p_te[idx].mean()), 3), y=round(float(yte[idx].mean()), 3)))
    out['calib'] = cal
    # 正式用嘅公式（2026-12 改良）：z = c × (分差 + a×賽前預期分差×r) / (σ × r^g)
    # g 讓「剩餘時間」影響更貼近實際；c 係交叉驗證後嘅信心收縮（<1 = 唔好太有信心）
    def zpow(th, R):
        m, mu, r = (np.array([x[k] for x in R], float) for k in ('m', 'mu', 'r'))
        return (m + th[0] * mu * r) / (th[1] * np.maximum(r, 1e-3) ** th[2])
    def fitpow(R):
        y = np.array([x['y'] for x in R], float)
        return minimize(lambda th: ll(norm.cdf(zpow(th, R)), y), [a, sig, 0.5], method='Nelder-Mead',
                        options=dict(maxiter=4000, xatol=1e-4, fatol=1e-8)).x
    Zcv = np.zeros(len(rows))
    for k in range(5):
        trk = list(R[F != k]); idx = np.where(F == k)[0]
        Zcv[idx] = zpow(fitpow(trk), [rows[i] for i in idx])
    c = float(minimize(lambda v: ll(norm.cdf(v[0] * Zcv), yall), [1.0], method='Nelder-Mead').x[0])
    thA = fitpow(rows)
    out.update(a=round(float(thA[0]), 4), sig=round(float(thA[1]), 3), g=round(float(thA[2]), 4), c=round(min(1.0, c), 4),
               ll_cv_pow=round(float(ll(norm.cdf(min(1.0, c) * Zcv), yall)), 4))
    # 本季各隊命中率（給網頁比較手風用）
    cur = {}
    for (sea, tid), t in tot.items():
        if sea == '2026-27':
            cur[tid] = dict(p3=round((t[1] + 36 * 3) / (t[0] + 300), 4), p2=round((t[3] + 47 * 3) / (t[2] + 260), 4))
    out['teams'] = cur
    out['lg'] = dict(p3=round(np.mean([v['p3'] for v in cur.values()]), 4) if cur else 0.36,
                     p2=round(np.mean([v['p2'] for v in cur.values()]), 4) if cur else 0.53)
    json.dump(out, open('live_model.json', 'w'), ensure_ascii=False, indent=1)
    print('live model', json.dumps({k: out[k] for k in ('a', 'sig', 'n_train', 'n_test', 'll_base', 'll_espn', 'll_base_on_espn', 'll_spread_only')}))
    for f in fac: print(' factor', f)


if __name__ == '__main__':
    main()
