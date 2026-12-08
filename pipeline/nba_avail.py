"""NBA 缺陣球員價值：以 ESPN 技術統計估計每名輪換球員的貢獻（Game Score 每分鐘 × 常規上陣分鐘），
計算每場比賽因缺陣損失的價值。歷史比賽用實際出場名單；未來比賽用 ESPN 傷病報告（按狀態加權）。"""
import json, gzip, re
import numpy as np
STATUS_W = {'Out': 1.0, 'Doubtful': .75, 'Questionable': .4, 'Day-To-Day': .3}
def _gs(r):
    _, _, mn, pts, fgm, fga, ftm, fta, orb, drb, ast, stl, blk, to, pf, _s = r
    return pts + .4*fgm - .7*fga - .4*(fta-ftm) + .7*orb + .3*drb + stl + .7*ast + .7*blk - .4*pf - to
class Avail:
    def __init__(s): s.pv = {}; s.rot = {}; s.team_of = {}; s.name = {}
    def val(s, p):
        v = s.pv.get(p); return 0. if not v else max(v[0], 0.) * min(v[1], 36.)
    def recent(s, tm):
        h = s.rot.get(tm, []); r = set().union(*h[-5:]) if h else set()
        return {p for p in r if s.team_of.get(p) == tm}
    def feat(s, tm, missing_w):
        """missing_w: dict pid->權重（1=確定缺陣）"""
        rec = s.recent(tm); miss = sum(s.val(p)*missing_w.get(p, 0.) for p in rec)
        top = sorted(rec, key=s.val, reverse=True)[:3]; m3 = sum(missing_w.get(p, 0.) for p in top)
        return miss, m3
    def update(s, tm, rows):
        pl = set()
        for r in rows:
            s.name[r[0]] = r[1]
            if r[2] <= 0: continue
            pl.add(r[0]); s.team_of[r[0]] = tm; v = s.pv.get(r[0]); x = _gs(r)/r[2]
            if v is None: s.pv[r[0]] = [x, r[2], 1]
            else: v[0] += .1*(x-v[0]); v[1] += .15*(r[2]-v[1]); v[2] += 1
        s.rot.setdefault(tm, []).append(pl)
def build(NP, etd, NMAP):
    import nba_box; box = nba_box.load(); games = sorted(box.values(), key=lambda g: g['date'])
    A = Avail(); FE = {}
    for g in games:
        h = NMAP.get(g['hn'], g['hn']); a = NMAP.get(g['an'], g['an']); key = (etd(g['date']), h, a); f = []
        for side, tm in (('home', h), ('away', a)):
            played = {r[0] for r in g[side] if r[2] > 0}; rec = A.recent(tm)
            f += list(A.feat(tm, {p: 1. for p in rec if p not in played}))
        FE[key] = f
        A.update(h, g['home']); A.update(a, g['away'])
    X = np.zeros((len(NP), 2)); hit = np.zeros(len(NP), bool)
    for i, (d, h, a) in enumerate(zip(NP.date, NP.home, NP.away)):
        f = FE.get((d.normalize(), h, a))
        if f: X[i] = [f[0]-f[2], f[1]-f[3]]; hit[i] = True
    return A, X, hit
def pid_of(q):
    for l in (q.get('athlete') or {}).get('links', []):
        m = re.search(r'/id/(\d+)', l.get('href', ''))
        if m: return m.group(1)
def upcoming(A, tm, injuries):
    """injuries: ESPN 傷病條目（原始）。回傳 (缺陣價值, 前三主力缺陣數, 明細)"""
    w = {}; det = []
    for q in injuries:
        p = pid_of(q); wt = STATUS_W.get(q.get('status', ''), 0.)
        if p and wt: w[p] = max(w.get(p, 0.), wt)
    rec = A.recent(tm)
    for p in rec:
        if p in w: det.append(dict(n=A.name.get(p, p), v=round(A.val(p), 1), w=w[p]))
    det.sort(key=lambda z: -z['v']*z['w'])
    miss, m3 = A.feat(tm, w); return miss, m3, det
