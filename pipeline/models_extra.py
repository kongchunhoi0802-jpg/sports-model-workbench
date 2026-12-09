# 額外模型（由 markets.py 以 exec 執行，共用其變數）
# Dixon-Coles（低比分修正）、雙變量 Poisson（入球相關）、Pi-ratings、射門 xG（射正數推算入球）、LightGBM，
# 以及「自動加權」：每季只用之前季度的滾動預測學權重，再用於下一季，不會偷看未來。
from scipy.optimize import minimize, minimize_scalar
from sklearn.linear_model import PoissonRegressor
import lightgbm as lgb
GX = 11
_h = np.clip(np.nan_to_num(HG), 0, 10).astype(int); _a = np.clip(np.nan_to_num(AG), 0, 10).astype(int)


def joint(xh, xa, rho=0., c=0.):
    xh = np.asarray(xh, float); xa = np.asarray(xa, float); g = np.arange(GX)
    if c > 0:
        l3 = c * np.minimum(xh, xa); l1 = np.clip(xh - l3, 1e-3, None); l2 = np.clip(xa - l3, 1e-3, None)
        J = np.zeros((len(xh), GX, GX))
        for k in range(GX):
            A = np.zeros((len(xh), GX)); Bm = np.zeros((len(xh), GX))
            A[:, k:] = poisson.pmf(g[None, :GX - k], l1[:, None]); Bm[:, k:] = poisson.pmf(g[None, :GX - k], l2[:, None])
            J += poisson.pmf(k, l3)[:, None, None] * A[:, :, None] * Bm[:, None, :]
    else:
        J = poisson.pmf(g[None, :, None], xh[:, None, None]) * poisson.pmf(g[None, None, :], xa[:, None, None])
    if rho:
        J[:, 0, 0] *= 1 - xh * xa * rho; J[:, 0, 1] *= 1 + xh * rho; J[:, 1, 0] *= 1 + xa * rho; J[:, 1, 1] *= 1 - rho
        J = np.clip(J, 0, None)
    return J / J.sum((1, 2), keepdims=True)


def jstats(J):
    n = len(J); G = GX; pdf = np.zeros((n, 2 * G - 1)); ptt = np.zeros((n, 2 * G - 1))
    for i in range(G):
        for j in range(G):
            pdf[:, i - j + G - 1] += J[:, i, j]; ptt[:, i + j] += J[:, i, j]
    p3 = np.c_[pdf[:, G:].sum(1), pdf[:, G - 1], pdf[:, :G - 1].sum(1)]
    return p3, pdf, ptt


_base = poisson.logpmf(_h, LX[:, 0]) + poisson.logpmf(_a, LX[:, 1])


def fit_rho(m):
    xh, xa, hh, aa, b = LX[m, 0], LX[m, 1], _h[m], _a[m], _base[m]
    def nll(r):
        t = np.ones(len(hh))
        t = np.where((hh == 0) & (aa == 0), 1 - xh * xa * r, t); t = np.where((hh == 0) & (aa == 1), 1 + xh * r, t)
        t = np.where((hh == 1) & (aa == 0), 1 + xa * r, t); t = np.where((hh == 1) & (aa == 1), 1 - r, t)
        return -np.mean(b + np.log(np.clip(t, 1e-6, None)))
    return float(minimize_scalar(nll, bounds=(-.3, .3), method='bounded').x)


def fit_bp(m):
    xh, xa, hh, aa = LX[m, 0], LX[m, 1], _h[m], _a[m]
    def nll(c):
        l3 = c * np.minimum(xh, xa); l1 = np.clip(xh - l3, 1e-3, None); l2 = np.clip(xa - l3, 1e-3, None); P = np.zeros(len(hh))
        for k in range(GX):
            ok = (hh >= k) & (aa >= k)
            P += np.where(ok, poisson.pmf(k, l3) * poisson.pmf(np.maximum(hh - k, 0), l1) * poisson.pmf(np.maximum(aa - k, 0), l2), 0)
        return -np.mean(np.log(np.clip(P, 1e-12, None)))
    return float(minimize_scalar(nll, bounds=(0., .6), method='bounded').x)


# ---- Pi-ratings（Constantinou & Fenton 2013）：每隊主場、客場各一個評分，按入球差誤差更新 ----
_pf = lambda r: np.sign(r) * (10 ** (abs(r) / 3) - 1)
PIR = {}; PI = np.zeros(len(D))
for i, (lg, ht, at, hg, ag) in enumerate(zip(D.lg.values, D.HomeTeam.values, D.AwayTeam.values, HG, AG)):
    rh = PIR.setdefault((lg, ht), [0., 0.]); ra = PIR.setdefault((lg, at), [0., 0.])
    gd = _pf(rh[0]) - _pf(ra[1]); PI[i] = gd
    e = (hg - ag) - gd; ps = np.sign(e) * 3 * np.log10(1 + abs(e))
    rh[0] += .035 * ps; rh[1] += .7 * .035 * ps; ra[1] -= .035 * ps; ra[0] -= .7 * .035 * ps
pi_live = lambda lg, h, a: _pf(PIR.get((lg, h), [0, 0])[0]) - _pf(PIR.get((lg, a), [0, 0])[1])

LGB = lambda: lgb.LGBMClassifier(n_estimators=200, learning_rate=.03, num_leaves=15, min_child_samples=60, subsample=.8, subsample_freq=1, colsample_bytree=.8, verbose=-1)
PR_ = lambda: PoissonRegressor(alpha=1e-4, max_iter=300)
NEW = ['Dixon-Coles', 'Bivariate-Poisson', 'Shots-xG', 'Pi-LR', 'LightGBM']
for k in NEW:
    ml_p[k] = np.full((len(D), 3), np.nan)
for k in ['Dixon-Coles', 'Bivariate-Poisson', 'Shots-xG']:
    ou_p[k] = np.full(len(D), np.nan); ah_c[k] = np.full(len(D), np.nan)
SXh, SXa = X[:, [11]], X[:, [12]]
PARAMS = {}
for s in seasons:
    te = (sidx == s); tr = (sidx < s); rec = tr & (sidx >= seasons[0])
    rho = fit_rho(tr); c = fit_bp(rec if rec.sum() > 3000 else tr); PARAMS[s] = dict(rho=rho, c=c)
    gh = PR_().fit(SXh[tr], HG[tr]); ga = PR_().fit(SXa[tr], AG[tr])
    xs = (np.clip(gh.predict(SXh[te]), .15, 5), np.clip(ga.predict(SXa[te]), .15, 5))
    L = np.nan_to_num(ahL[te])
    for k, J in (('Dixon-Coles', joint(LX[te, 0], LX[te, 1], rho=rho)), ('Bivariate-Poisson', joint(LX[te, 0], LX[te, 1], c=c)), ('Shots-xG', joint(*xs))):
        p3, pdf, ptt = jstats(J); ml_p[k][te] = p3
        ov = ptt[:, 3:].sum(1); ou_p[k][te & okOU] = ov[okOU[te]]
        w_, p_, l_ = ah_probs(pdf, L); cv = w_ / np.clip(w_ + l_, 1e-9, None); ah_c[k][te & okAH] = cv[okAH[te]]
    ml_p['Pi-LR'][te] = LogisticRegression(max_iter=500).fit(PI[tr, None], y[tr]).predict_proba(PI[te, None])
    ml_p['LightGBM'][te] = LGB().fit(X[tr], y[tr]).predict_proba(X[te])
    print('extra', s, 'rho', round(rho, 4), 'bp c', round(c, 3))

# ---- 融合加強版：在原融合模型（盤口＋基本特徵）再加入 Pi-rating 及射門強度 ----
XP = np.hstack([XB, PI[:, None], X[:, 11:13]])
ZOU = lambda: np.c_[lg_(mOU), lg_(poOver), LXl, X[:, 11:13]]
ZAH = lambda: np.c_[lg_(mAH), lg_(cPo), PI, X[:, 11:13]]
ml_p['Blend-Plus'] = np.full((len(D), 3), np.nan); ou_p['Blend-Plus'] = np.full(len(D), np.nan); ah_c['Blend-Plus'] = np.full(len(D), np.nan)
_yah = np.where(profH > 0, 1, np.where(profH < 0, 0, -1))
for s in seasons:
    te = (sidx == s); tr = (sidx < s)
    ml_p['Blend-Plus'][te] = mkp().fit(XP[tr], y[tr]).predict_proba(XP[te])
    a = tr & okOU; b = te & okOU; Z = ZOU(); ou_p['Blend-Plus'][b] = mkp().fit(Z[a], yOU[a]).predict_proba(Z[b])[:, 1]
    a = tr & okAH & (_yah >= 0); b = te & okAH; Z = ZAH(); ah_c['Blend-Plus'][b] = mkp().fit(Z[a], _yah[a]).predict_proba(Z[b])[:, 1]


# ---- 自動加權（線性池，softmax 權重，最小化對數損失）----
def fitw(Pt):  # Pt: n×K，每個模型給真實結果的機率
    K = Pt.shape[1]
    f = lambda z: -np.mean(np.log(np.clip(Pt @ (np.exp(z) / np.exp(z).sum()), 1e-9, None)))
    z = minimize(f, np.zeros(K), method='L-BFGS-B').x; w = np.exp(z) / np.exp(z).sum(); return w


def auto_pool(P, comps, truth, rows_ok, kind):
    """P: dict model->array；kind 'ml'(n×3) 或 'bin'(n)。逐季 walk-forward。回傳（預測、權重歷史、最終權重）"""
    out = np.full_like(P[comps[0]], np.nan, dtype=float); hist = []
    ok = rows_ok.copy()
    for k in comps:
        ok &= np.isfinite(P[k]).all(1) if kind == 'ml' else np.isfinite(P[k])
    def pt(m):
        if kind == 'ml':
            return np.c_[[P[k][m][np.arange(m.sum()), truth[m]] for k in comps]].T
        return np.c_[[np.where(truth[m] == 1, P[k][m], 1 - P[k][m]) for k in comps]].T
    for t, s in enumerate(seasons):
        te = ok & (sidx == s); prv = ok & np.isin(sidx, seasons[:t])
        w = fitw(pt(prv)) if prv.sum() > 500 else np.ones(len(comps)) / len(comps)
        hist.append(dict(season='20' + s[:2] + '-' + s[2:], w={k: round(float(v), 3) for k, v in zip(comps, w)}))
        out[te] = sum(wk * P[k][te] for k, wk in zip(comps, w))
    wf = fitw(pt(ok & np.isin(sidx, seasons)))
    return out, hist, {k: round(float(v), 4) for k, v in zip(comps, wf)}


CML = ['Market', 'Blend', 'Blend-Plus', 'Poisson', 'Dixon-Coles', 'Bivariate-Poisson', 'Shots-xG', 'Pi-LR', 'Elo-LR', 'Features-LR', 'XGBoost', 'LightGBM']
COU = ['Market', 'Blend', 'Blend-Plus', 'Poisson', 'Goals-LR', 'Dixon-Coles', 'Bivariate-Poisson', 'Shots-xG']
CAH = ['Market', 'Blend', 'Blend-Plus', 'Poisson', 'Dixon-Coles', 'Bivariate-Poisson', 'Shots-xG']
ml_p['Auto'], WH_ml, WF_ml = auto_pool(ml_p, CML, y, np.ones(len(D), bool), 'ml')
ou_p['Auto'], WH_ou, WF_ou = auto_pool(ou_p, COU, yOU, okOU, 'bin')
_ya = np.where(profH > 0, 1, np.where(profH < 0, 0, -1))
ah_c['Auto'], WH_ah, WF_ah = auto_pool(ah_c, CAH, np.maximum(_ya, 0), okAH & (_ya >= 0), 'bin')
ah_c['Auto'][okAH & (_ya < 0)] = np.nan
_aw = okAH & (_ya < 0)
if _aw.any():  # 走盤場次也要有預測（用最終權重）
    ah_c['Auto'][_aw] = sum(WF_ah[k] * ah_c[k][_aw] for k in CAH)


# ---- 主要模型自動選擇：最近兩季對數損失較低者 ----
def _ll_bin(p, t): p = np.clip(p, 1e-4, 1 - 1e-4); return float(-np.mean(t * np.log(p) + (1 - t) * np.log(1 - p)))
last2 = np.isin(sidx, seasons[-2:])
def _cmp(kind):
    res = {}
    for k in ('Market', 'Blend', 'Blend-Plus', 'Auto'):
        if kind == 'ml':
            m = last2 & np.isfinite(ml_p[k]).all(1) & np.isfinite(ml_p['Auto']).all(1); res[k] = float(ll(ml_p[k][m], y[m]))
        elif kind == 'ou':
            m = last2 & okOU & np.isfinite(ou_p[k]) & np.isfinite(ou_p['Auto']); res[k] = _ll_bin(ou_p[k][m], yOU[m])
        else:
            m = last2 & okAH & (_ya >= 0) & np.isfinite(ah_c[k]) & np.isfinite(ah_c['Auto']); res[k] = _ll_bin(ah_c[k][m], _ya[m])
    return res
CMP = {k: _cmp(k) for k in ('ml', 'ou', 'ah')}
PRIM = {k: min(('Blend-Plus', 'Auto'), key=lambda q: v[q]) if min(v['Blend-Plus'], v['Auto']) < v['Blend'] - 2e-4 else 'Blend' for k, v in CMP.items()}  # 要明顯好過原融合模型先換
print('auto compare', CMP, 'primary', PRIM)

# ---- 最終模型（全部數據）供即場預測 ----
RHO_F = fit_rho(np.ones(len(D), bool)); C_F = fit_bp(np.isin(sidx, seasons))
GH_F = PR_().fit(SXh, HG); GA_F = PR_().fit(SXa, AG)
PI_F = LogisticRegression(max_iter=500).fit(PI[:, None], y); LGB_F = LGB().fit(X, y)
BP_ML = mkp().fit(XP, y); _z = ZOU(); BP_OU = mkp().fit(_z[okOU], yOU[okOU]); _z = ZAH(); _m = okAH & (_yah >= 0); BP_AH = mkp().fit(_z[_m], _yah[_m])


def extra_live(code, h, a, fv, xh, xa, line_ou, line_ah):
    """回傳 dict：ml{model:[3]}, ou{model:p_over}, ah{model:(win,push,loss)}，以及 Dixon-Coles 比分表"""
    out = dict(ml={}, ou={}, ah={})
    f = np.array([fv]); sx = (np.clip(GH_F.predict(f[:, [11]]), .15, 5), np.clip(GA_F.predict(f[:, [12]]), .15, 5))
    for k, J in (('Dixon-Coles', joint([xh], [xa], rho=RHO_F)), ('Bivariate-Poisson', joint([xh], [xa], c=C_F)), ('Shots-xG', joint(*sx))):
        p3, pdf, ptt = jstats(J); out['ml'][k] = [float(v) for v in p3[0]]
        pw, pp, pl = over_probs(ptt, [line_ou]); out['ou'][k] = (float(pw[0]), float(pp[0]))
        if line_ah is not None:
            w_, p_, l_ = ah_probs(pdf, [line_ah]); out['ah'][k] = (float(w_[0]), float(p_[0]), float(l_[0]))
        if k == 'Dixon-Coles':
            out['dc'] = J[0]
    out['ml']['Pi-LR'] = [float(v) for v in PI_F.predict_proba([[pi_live(code, h, a)]])[0]]
    out['ml']['LightGBM'] = [float(v) for v in LGB_F.predict_proba(f)[0]]
    out['pi'] = pi_live(code, h, a); out['sx'] = [float(fv[11]), float(fv[12])]
    return out


def plus_ml(pbl, fv, ex): return [float(v) for v in BP_ML.predict_proba(np.array([np.r_[np.log(pbl), fv[:5], ex['pi'], ex['sx']]]))[0]]
def plus_ou(mavg, ppo, xh, xa, ex): return float(BP_OU.predict_proba(np.array([[lg_(mavg), lg_(ppo), np.log(xh), np.log(xa), *ex['sx']]]))[0, 1])
def plus_ah(mH, cP, ex): return float(BP_AH.predict_proba(np.array([[lg_(mH), lg_(cP), ex['pi'], *ex['sx']]]))[0, 1])


def pool(models, W):
    ks = [k for k in W if k in models and models[k] is not None]
    if not ks or sum(W[k] for k in ks) < .5: return None
    s = sum(W[k] for k in ks)
    return sum(W[k] / s * np.asarray(models[k], float) for k in ks)


LEARN = dict(updated=str(TODAY.date()), primary=PRIM, compare=CMP,
             football=dict(ml=dict(final=WF_ml, hist=WH_ml), ou=dict(final=WF_ou, hist=WH_ou), ah=dict(final=WF_ah, hist=WH_ah)),
             params=dict(rho=round(RHO_F, 4), bp_c=round(C_F, 4), by_season={'20' + s[:2] + '-' + s[2:]: {k: round(v, 4) for k, v in p.items()} for s, p in PARAMS.items()}))
