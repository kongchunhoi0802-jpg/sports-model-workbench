"""NBA 進攻／防守效率同節奏：由 ESPN 技術統計（nba_box）計每隊每場回合數，
再用指數平均追蹤每隊每 100 回合得分（進攻效率）、失分（防守效率）同每場回合數（節奏）。
每季開始向聯盟平均拉返 35%。全部都只用賽前資料。"""
import numpy as np

def _tot(rows):
    s = np.zeros(6)
    for r in rows:
        if r[2] <= 0: continue
        s += [r[3], r[5], r[7], r[8], r[13], r[2]]   # pts fga fta orb tov min
    return s

def _poss(t):
    return t[1] - t[3] + t[4] + .44 * t[2]

class Eff:
    def __init__(s):
        s.o = {}; s.d = {}; s.p = {}; s.n = {}; s.season = {}
        s.lo = 112.; s.lp = 99.
    def touch(s, t, season):
        if t not in s.o: s.o[t] = s.lo; s.d[t] = s.lo; s.p[t] = s.lp; s.n[t] = 0
        if s.season.get(t) != season:
            if t in s.season:
                s.o[t] = .65 * s.o[t] + .35 * s.lo; s.d[t] = .65 * s.d[t] + .35 * s.lo; s.p[t] = .65 * s.p[t] + .35 * s.lp; s.n[t] = 0
            s.season[t] = season
    def feat(s, h, a, season):
        s.touch(h, season); s.touch(a, season)
        pace = s.p[h] + s.p[a] - s.lp                      # 預期回合數
        eh = (s.o[h] + s.d[a] - s.lo) * pace / 100          # 預期主隊得分
        ea = (s.o[a] + s.d[h] - s.lo) * pace / 100
        return [eh - ea, eh + ea, pace, s.o[h] - s.d[h], s.o[a] - s.d[a]]
    def update(s, h, a, th, ta):
        ps = (_poss(th) + _poss(ta)) / 2
        if ps < 70 or ps > 130: return
        mins = max(th[5], 240.) / 240.
        ps48 = ps / mins
        oh = 100 * th[0] / ps; oa = 100 * ta[0] / ps
        for t, of, df in ((h, oh, oa), (a, oa, oh)):
            al = max(.06, 1 / (s.n[t] + 4))
            s.o[t] += al * (of - s.o[t]); s.d[t] += al * (df - s.d[t]); s.p[t] += al * (ps48 - s.p[t]); s.n[t] += 1
        s.lo += .003 * ((oh + oa) / 2 - s.lo); s.lp += .003 * (ps48 - s.lp)

def season_of(d):
    return d.year + 1 if d.month >= 8 else d.year

def build(NP, etd, NMAP):
    import nba_box
    games = sorted(nba_box.load().values(), key=lambda g: g['date'])
    E = Eff(); FE = {}
    for g in games:
        h = NMAP.get(g['hn'], g['hn']); a = NMAP.get(g['an'], g['an']); d = etd(g['date'])
        FE[(d, h, a)] = E.feat(h, a, season_of(d))
        E.update(h, a, _tot(g['home']), _tot(g['away']))
    X = np.full((len(NP), 5), np.nan); hit = np.zeros(len(NP), bool)
    for i, (d, h, a) in enumerate(zip(NP.date, NP.home, NP.away)):
        f = FE.get((d.normalize(), h, a))
        if f: X[i] = f; hit[i] = True
    m = np.nanmean(X[hit], axis=0) if hit.any() else np.zeros(5)
    X[~hit] = m
    return E, X, hit
