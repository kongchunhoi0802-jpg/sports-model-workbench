"""NBA 額外特徵（12/17 加）：全部只用賽前資料。
  交手  ─ 兩隊最近 2 季內最多 4 次交手，以主隊角度嘅平均淨勝分（按次數收縮）
  負荷  ─ 過去 4 日／7 日比賽數（主減客）；正選球員過去 7 日平均上陣分鐘（主減客）
回測入面贏唔到現有模型就唔會用（見 markets.py 嘅 NBA 額外特徵檢查）。"""
import numpy as np, pandas as pd

NAMES = ['交手淨勝分', '4日內場數差', '7日內場數差', '正選7日分鐘差']

class EX:
    def __init__(s):
        s.h2h = {}      # (隊A, 隊B) 排序後 -> [(日期, 季, A 角度淨勝分)]
        s.dates = {}    # 隊 -> [日期]
        s.smin = {}     # 隊 -> [(日期, 正選總分鐘)]
        s.last5 = {}    # 隊 -> 最近一場正選 id
    def _h2h(s, h, a, season):
        k = tuple(sorted((h, a))); L = [x for x in s.h2h.get(k, []) if season - x[1] <= 1][-4:]
        if not L: return 0.
        m = np.mean([x[2] if k[0] == h else -x[2] for x in L]); return float(m * len(L) / (len(L) + 2))
    def _n(s, t, d, days):
        return sum(1 for x in s.dates.get(t, []) if 0 < (d - x).days <= days)
    def _sm(s, t, d):
        L = [m for x, m in s.smin.get(t, []) if 0 < (d - x).days <= 7]
        return float(np.mean(L)) if L else 0.
    def feat(s, h, a, d, season):
        d = pd.Timestamp(d).normalize()
        return [s._h2h(h, a, season), s._n(h, d, 4) - s._n(a, d, 4), s._n(h, d, 7) - s._n(a, d, 7), (s._sm(h, d) - s._sm(a, d)) / 10]
    def update(s, h, a, d, season, hp, ap, box=None):
        d = pd.Timestamp(d).normalize(); k = tuple(sorted((h, a)))
        s.h2h.setdefault(k, []).append((d, season, (hp - ap) if k[0] == h else (ap - hp), h, int(hp), int(ap)))
        for t in (h, a): s.dates.setdefault(t, []).append(d); s.dates[t] = s.dates[t][-10:]
        if box:
            for side, t in (('home', h), ('away', a)):
                st = [r for r in box.get(side, []) if r[-1]]
                if st: s.smin.setdefault(t, []).append((d, sum(r[2] for r in st) / len(st))); s.smin[t] = s.smin[t][-6:]

    def info(s, h, a, d, season):
        """比賽頁顯示用：最近交手、體能負荷"""
        d = pd.Timestamp(d).normalize(); k = tuple(sorted((h, a)))
        L = [x for x in s.h2h.get(k, []) if season - x[1] <= 1][-4:][::-1]
        hh = [dict(d=x[0].strftime('%Y-%m-%d'), home=x[3], hp=x[4], ap=x[5], away=a if x[3] == h else h) for x in L]
        ld = {}
        for side, t in (('home', h), ('away', a)):
            last = max([x for x in s.dates.get(t, []) if x < d], default=None)
            ld[side] = dict(g4=s._n(t, d, 4), g7=s._n(t, d, 7), b2b=bool(last is not None and (d - last).days == 1), rest=(d - last).days if last is not None else None, smin=round(s._sm(t, d), 1))
        return dict(h2h=hh, load=ld)

def build(NP, etd, NMAP):
    import nba_box
    BX = {}
    for g in nba_box.load().values():
        BX[(etd(g['date']), NMAP.get(g['hn'], g['hn']), NMAP.get(g['an'], g['an']))] = g
    E = EX(); X = np.zeros((len(NP), len(NAMES)))
    for i, r in enumerate(NP.itertuples()):
        X[i] = E.feat(r.home, r.away, r.date, r.season)
        E.update(r.home, r.away, r.date, r.season, r.hpts, r.apts, BX.get((r.date.normalize(), r.home, r.away)))
    return E, X
