"""勝率校準：用 walk-forward 回測（bt_rows.json）擬合 Platt 校準（logit(p) 線性變換），
只有喺「最近一季」留出測試集表現好過原本先會套用。只校準勝負同大小（讓球有走盤，暫時唔郁）。
套用後更新 data.json 入面嘅 ps / ev / evb，原本數值保存喺 ps0。"""
import json, math, numpy as np

B = json.load(open('bt_rows.json', encoding='utf-8'))
D = json.load(open('data.json', encoding='utf-8'))
EPS = 1e-4
lg = lambda p: np.log(np.clip(p, EPS, 1 - EPS) / (1 - np.clip(p, EPS, 1 - EPS)))
sig = lambda z: 1 / (1 + np.exp(-z))


def fit(p, y, w=None):
    """邏輯回歸 y ~ a + b*logit(p)，牛頓法"""
    x = lg(p); a, b = 0., 1.
    for _ in range(30):
        q = sig(a + b * x); g = q - y; h = q * (1 - q) + 1e-9
        Ga, Gb = g.sum(), (g * x).sum(); Haa, Hab, Hbb = h.sum(), (h * x).sum(), (h * x * x).sum()
        det = Haa * Hbb - Hab * Hab
        if det <= 0: break
        da, db = (Hbb * Ga - Hab * Gb) / det, (Haa * Gb - Hab * Ga) / det
        a, b = a - da, b - db
        if abs(da) + abs(db) < 1e-8: break
    return float(a), float(b)


def ap(p, ab): return sig(ab[0] + ab[1] * lg(np.asarray(p, float)))


def ll(P, Y): P = np.clip(P, EPS, 1); return float(-np.mean(np.log(P[np.arange(len(Y)), Y])))
def br(P, Y): O = np.zeros_like(P); O[np.arange(len(Y)), Y] = 1; return float(np.mean(((P - O) ** 2).sum(1)))


def bins(p, y, cuts=(.5, .55, .6, .65, .7, .8, 1.01)):
    out = []
    for lo, hi in zip(cuts[:-1], cuts[1:]):
        m = (p >= lo) & (p < hi)
        if m.sum() >= 30: out.append({'bin': f'{int(lo*100)}–{min(int(hi*100),100)}%', 'n': int(m.sum()), 'stated': round(float(p[m].mean()), 4), 'actual': round(float(y[m].mean()), 4)})
    return out


def groups(R, mk, k):
    """將同一場同一盤口嘅 k 行併埋：回傳 (se, P[n,k], Y[n])"""
    m, s, se, ps, pnl, mi = (np.array(R[x]) for x in ('m', 's', 'se', 'ps', 'pnl', 'mi'))
    ix = np.where(m == mk)[0]; G = []; i = 0
    while i < len(ix):
        j = i
        while j + 1 < len(ix) and ix[j + 1] == ix[j] + 1 and s[ix[j + 1]] > s[ix[j]]: j += 1
        g = ix[i:j + 1]
        if len(g) == k: G.append(g)
        i = j + 1
    G = np.array(G)
    if not len(G): return None
    P = ps[G] / 1000.; W = pnl[G]
    Y = np.argmax(W > 0, 1); ok = (W > 0).sum(1) == 1   # 剛好一邊贏（排除走盤）
    return se[G[:, 0]][ok], P[ok], Y[ok]


REP = {}; CAL = {}
for sp, mk, k, name in (('football', 0, 3, '勝負'), ('football', 2, 2, '大小'), ('nba', 0, 2, '勝負'), ('nba', 2, 2, '大小')):
    g = groups(B[sp], mk, k)
    if g is None: continue
    se, P, Y = g; P = P / P.sum(1, keepdims=True); last = se.max(); tr, te = se < last, se == last
    if tr.sum() < 500 or te.sum() < 200: continue
    AB = [fit(P[tr, j], (Y[tr] == j).astype(float)) for j in range(k)] if k == 3 else [fit(P[tr, 0], (Y[tr] == 0).astype(float))]

    def cal(P, AB):
        if k == 3: Q = np.stack([ap(P[:, j], AB[j]) for j in range(3)], 1); return Q / Q.sum(1, keepdims=True)
        q = ap(P[:, 0], AB[0]); return np.stack([q, 1 - q], 1)
    Qte = cal(P[te], AB)
    r = {'n_train': int(tr.sum()), 'n_test': int(te.sum()), 'test_season': B[sp]['seasons'][last] if last < len(B[sp]['seasons']) else str(last),
         'll_raw': round(ll(P[te], Y[te]), 4), 'll_cal': round(ll(Qte, Y[te]), 4), 'br_raw': round(br(P[te], Y[te]), 4), 'br_cal': round(br(Qte, Y[te]), 4)}
    r['on'] = r['ll_cal'] < r['ll_raw'] - 1e-4 and r['br_cal'] <= r['br_raw'] + 1e-5
    ABall = [fit(P[:, j], (Y == j).astype(float)) for j in range(k)] if k == 3 else [fit(P[:, 0], (Y == 0).astype(float))]
    Qall = cal(P, ABall)
    fl = lambda Q: (Q.reshape(-1), (np.eye(k)[Y]).reshape(-1))
    r['bins_raw'] = bins(*fl(P)); r['bins_cal'] = bins(*fl(Qall)); r['ab'] = [[round(a, 4), round(b, 4)] for a, b in ABall]
    REP[f'{sp}|{name}'] = r
    if r['on']: CAL[(sp, name)] = (k, ABall)
    print(sp, name, {x: r[x] for x in ('n_train', 'n_test', 'll_raw', 'll_cal', 'br_raw', 'br_cal', 'on')})

ORD3 = ['主勝', '和', '客勝']; n_up = 0
for sp in ('football', 'nba'):
    for m in (D.get('markets') or {}).get(sp) or []:
        for name in ('勝負', '大小'):
            c = CAL.get((sp, name))
            if not c: continue
            k, AB = c; R = [r for r in m.get('mkts') or [] if r['m'] == name and r.get('ps') is not None]
            if name == '勝負':
                S = ORD3 if k == 3 else ['主勝', '客勝']; RR = {r['s']: r for r in R}
                if not all(s in RR for s in S): continue
                p = np.array([[RR[s]['ps'] for s in S]]); p = p / p.sum()
                if k == 3: q = np.array([ap(p[:, j], AB[j])[0] for j in range(3)]); q = q / q.sum()
                else: q0 = ap(p[:, 0], AB[0])[0]; q = np.array([q0, 1 - q0])
                new = {s: float(q[j]) for j, s in enumerate(S)}
            else:
                o = next((r for r in R if r['s'] == '大'), None); u = next((r for r in R if r['s'] == '小'), None)
                if not o or not u: continue
                pp = o.get('pp') or 0; tot = 1 - pp
                if tot <= 0: continue
                q0 = ap(np.array([o['ps'] / tot]), AB[0])[0] * tot; new = {'大': float(q0), '小': float(tot - q0)}
            for r in R:
                if r['s'] not in new or 'ps0' in r: continue
                r['ps0'] = r['ps']; r['ps'] = round(new[r['s']], 4); pl = 1 - r['ps'] - (r.get('pp') or 0)
                if r.get('pb') in (r.get('p') or {}): r['p'][r['pb']] = r['ps']
                if r.get('o'): r['ev'] = round(r['ps'] * (r['o'] - 1) - pl, 4)
                if r.get('ob'): r['evb'] = round(r['ps'] * (r['ob'] - 1) - pl, 4)
                n_up += 1
        q = m.get('q') or {}
        for kk in ('pick', 'dog'):
            z = q.get(kk)
            if z:
                r = next((r for r in m.get('mkts') or [] if r['m'] == z['m'] and r['s'] == z['s'] and r.get('line') == z.get('line') and 'ps0' in r), None)
                if r: z['ps'] = r['ps']; z['ev'] = r.get('ev', z.get('ev'))
D['markets']['calib'] = {'rep': REP, 'n_updated': n_up}
open('data.json', 'w', encoding='utf-8').write(json.dumps(D, ensure_ascii=False).replace('NaN', 'null'))
print('calib updated rows', n_up)
