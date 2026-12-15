"""球探走地大球（測試）：讀球探即時比分 + 皇冠走地大細盤，用走地模型搵「入球大」。
只係分析同紙上記錄；唔放今日精選。數據來源唔穩定，停咗會通知同喺網站顯示。"""
import math, re, time, urllib.request
from datetime import datetime, timedelta, timezone
import hkjc_live as H

BASE = 'https://live.titan007.com/vbsxml/'
HD = {'User-Agent': 'Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36', 'Referer': 'https://live.titan007.com/oldIndexall.aspx'}
EV_MIN, P_MIN, P_MAX = 0.05, 0.08, 0.92
T_MIN, T_MAX = 10, 82          # 太早盤口未穩，太遲冇乜時間
PUSH_CAP = 6                   # 每小時最多推 6 個，費事洗版
CAL_AT = (60, 70)              # 準確度測試：呢兩個分鐘記低「仲會唔會再入球」
HKT = timezone(timedelta(hours=8))
S = dict(ok=None, err='', fails=0, last_ok=0, n=0, live=0, upd=0, now=[], pushes=[], sc={})
GAP = 0.75        # 盤口要比而家總入球高最少 0.75 球，貼住比分＝盤口未跟上入波
COOL = 180        # 入波後 3 分鐘內唔計（球探比分快過皇冠盤口）

H.db.execute("""CREATE TABLE IF NOT EXISTS tt_tips(k TEXT PRIMARY KEY, ts REAL, tid TEXT, match TEXT, lg TEXT, side TEXT, line REAL, odds REAL,
  p REAL, pl REAL, fair REAL, ev REAL, minute REAL, gh INT, ga INT, l0 REAL, fh INT, fa INT, res TEXT, pnl REAL)""")
H.db.execute("CREATE TABLE IF NOT EXISTS tt_cal(k TEXT PRIMARY KEY, ts REAL, tid TEXT, minute INT, p REAL, g0 INT)")
H.db.execute("CREATE TABLE IF NOT EXISTS tt_agg(minute INT PRIMARY KEY, n INT, sp REAL, sh INT, ll REAL)")
H.db.commit()

def get(name):
    r = urllib.request.Request(BASE + name + '?r=007%d' % int(time.time() * 1000), headers=HD)
    with urllib.request.urlopen(r, timeout=20) as f: return f.read().decode('utf-8-sig', 'ignore')

def fl(x):
    try: return float(x)
    except Exception: return None

def lam_from_line(L):
    """賽前大細盤 → 全場預期總入球（假設盤口兩邊大約一半一半）"""
    lo, hi = 0.3, 7.0
    for _ in range(40):
        m = (lo + hi) / 2; w, l = H.ou(dict(enumerate(H.pois(m, 15))), L, True)
        if w > l: hi = m
        else: lo = m
    return (lo + hi) / 2

def minute(a, now):
    try: y, mo, d, hh, mi, ss = [int(x) for x in a[12].split(',')]
    except Exception: return None
    el = (now - datetime(y, mo + 1, d, hh, mi, ss, tzinfo=HKT).timestamp()) / 60
    if a[13] == '1': return max(0.0, min(45.0, el))
    if a[13] == '2': return 45.0
    if a[13] == '3': return min(95.0, 45 + max(0.0, el))
    return None

def clean(x): return (x or '').split('<')[0].strip()

def step(P):
    now = time.time()
    try:
        s = get('bfdata_ut.js'); A = [x.split('^') for x in re.findall(r'A\[\d+\]="(.*?)"\.split', s)]
        g = get('goalBf3.xml'); G = {m.split(',')[0]: m.split(',') for m in re.findall(r'<m>(.*?)</m>', g)}
        if not A: raise ValueError('冇比賽資料（網站可能改咗格式）')
        if S['ok'] is False: H.ntfy('球探走地數據恢復', '已經重新讀到球探數據，球探走地大球恢復。', 3, 'white_check_mark')
        S.update(ok=True, fails=0, last_ok=now, err='')
    except Exception as e:
        S['fails'] += 1
        if S['fails'] >= 3:
            if S['ok'] is not False: H.ntfy('球探走地數據停咗', '連續 3 次讀唔到球探數據，球探走地大球暫停。恢復會再通知你。', 3, 'warning')
            S['ok'] = False; S['err'] = '球探數據停咗（連續 %d 次讀唔到：%s）' % (S['fails'], str(e)[:60])
        return
    S['n'] = len(A); hot = []; live = 0; fin = {}
    for a in A:
        if len(a) < 47: continue
        tid, st = a[0], a[13]
        if st == '-1':
            try: fin[tid] = (int(a[14]), int(a[15]))
            except Exception: pass
            continue
        if st not in ('1', '2', '3') or not P: continue
        live += 1
        t = minute(a, now); L0 = fl(a[46]); hc = fl(a[29]) or 0.0; o = G.get(tid)
        if t is None or L0 is None or not o or len(o) < 13: continue
        try: gh, ga, rh, ra = int(a[14] or 0), int(a[15] or 0), int(a[18] or 0), int(a[19] or 0)
        except Exception: continue
        lam = lam_from_line(L0); lh, la = max(.15, (lam + hc) / 2), max(.15, (lam - hc) / 2)
        stt = dict(gh=gh, ga=ga, mh=H.mu(lh, t, rh, ra, gh - ga, P), ma=H.mu(la, t, ra, rh, ga - gh, P))
        _, _, _, tot = H.dist(stt)
        name = clean(a[6]) + ' vs ' + clean(a[9]); lg = clean(a[3])
        pv = S['sc'].get(tid)
        if not pv or pv[0] != gh + ga: S['sc'][tid] = pv = (gh + ga, now)
        if st != '2':
            pg = 1 - math.exp(-(stt['mh'] + stt['ma']))
            for cm in CAL_AT:
                if cm <= t < cm + 4:
                    H.db.execute('INSERT OR IGNORE INTO tt_cal VALUES(?,?,?,?,?,?)', ['%s|%d' % (tid, cm), now, tid, cm, pg, gh + ga])
        L, oO, oU = fl(o[10]), fl(o[11]), fl(o[12])
        if st == '2' or L is None or not oO or not oU or not (T_MIN <= t <= T_MAX): continue
        if now - pv[1] < COOL or L - (gh + ga) < GAP: continue   # 啱啱入波／盤口未更新
        dO, dU = 1 + oO, 1 + oU   # 香港盤 → 歐洲盤
        if 1 / dO + 1 / dU < 1.0: continue   # 盤口唔合理（未更新／封咗盤）
        wO, lO = H.ou(tot, L, True)
        ev = wO * (dO - 1) - lO
        mk = (1 / dO) / (1 / dO + 1 / dU)
        if abs(wO - mk) > 0.25: continue     # 同市場差太遠，多數係數據唔同步
        if ev >= EV_MIN and P_MIN <= wO <= P_MAX:
            hot.append(dict(tid=tid, match=name, lg=lg, side='大', line=L, odds=round(dO, 3), p=round(wO, 4), pl=round(lO, 4),
                            fair=round(1 + lO / wO, 2) if wO else None, ev=round(ev, 4), t=round(t), sc=[gh, ga], l0=L0, mk=round(mk, 4)))
    S['live'] = live; S['now'] = sorted(hot, key=lambda x: -x['ev']); S['upd'] = now
    S['pushes'] = [x for x in S['pushes'] if now - x < 3600]
    for x in hot:   # 鎖死：每場只記第一次
        k = 't|' + x['tid']
        if H.db.execute('SELECT 1 FROM tt_tips WHERE k=?', [k]).fetchone(): continue
        H.db.execute('INSERT INTO tt_tips(k,ts,tid,match,lg,side,line,odds,p,pl,fair,ev,minute,gh,ga,l0) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                     [k, now, x['tid'], x['match'], x['lg'], x['side'], x['line'], x['odds'], x['p'], x['pl'], x['fair'], x['ev'], x['t'], x['sc'][0], x['sc'][1], x['l0']])
        if len(S['pushes']) < PUSH_CAP:
            S['pushes'].append(now)
            H.ntfy('球探走地大球（測試）', f"{x['lg']}｜{x['match']}  {x['t']}' {x['sc'][0]}:{x['sc'][1]}\n大 {x['line']} @ {x['odds']:.2f}（皇冠）\n模型 {x['p']*100:.0f}%，公平價 {x['fair']}，期望值 +{x['ev']*100:.1f}%\n只係測試準唔準，賠率會變", 3, 'soccer')
    settle(fin, now); H.db.commit()

def settle(fin, now):
    for k, tid, line, o in H.db.execute('SELECT k,tid,line,odds FROM tt_tips WHERE res IS NULL').fetchall():
        if tid in fin:
            fh, fa = fin[tid]; r = H.settle_ou(line, True, fh + fa); pnl = r * (o - 1) if r > 0 else r
            H.db.execute('UPDATE tt_tips SET fh=?,fa=?,res=?,pnl=? WHERE k=?', [fh, fa, {1: '贏', .5: '贏半', 0: '走盤', -.5: '輸半', -1: '輸'}[r], round(pnl, 4), k])
    for k, tid, mi, p, g0, ts in H.db.execute('SELECT k,tid,minute,p,g0,ts FROM tt_cal').fetchall():
        if tid in fin:
            hit = int(sum(fin[tid]) > g0); ll = -math.log(max(1e-6, p if hit else 1 - p))
            H.db.execute('INSERT INTO tt_agg VALUES(?,1,?,?,?) ON CONFLICT(minute) DO UPDATE SET n=n+1, sp=sp+excluded.sp, sh=sh+excluded.sh, ll=ll+excluded.ll', [mi, p, hit, ll])
            H.db.execute('DELETE FROM tt_cal WHERE k=?', [k])
        elif now - ts > 2 * 86400: H.db.execute('DELETE FROM tt_cal WHERE k=?', [k])   # 搵唔到結果（腰斬等）
    for k, ts in H.db.execute('SELECT k,ts FROM tt_tips WHERE res IS NULL').fetchall():
        if now - ts > 2 * 86400: H.db.execute("UPDATE tt_tips SET res='冇結果',pnl=0 WHERE k=?", [k])

def dump(c):
    return dict(tt_tips=[list(r) for r in c.execute('SELECT * FROM tt_tips').fetchall()], tt_cal=[list(r) for r in c.execute('SELECT * FROM tt_cal').fetchall()],
                tt_agg=[list(r) for r in c.execute('SELECT * FROM tt_agg').fetchall()])

def restore(d):
    for t in ('tt_tips', 'tt_cal', 'tt_agg'):
        for r in d.get(t, []): H.db.execute('INSERT OR IGNORE INTO %s VALUES(%s)' % (t, ','.join('?' * len(r))), r)
    # 舊規則下錯收嘅提示（盤口貼住比分）：標做無效，唔計成績
    H.db.execute("UPDATE tt_tips SET res='無效（盤口未跟上入波）',pnl=0 WHERE (res IS NULL OR res NOT LIKE '無效%') AND line-(gh+ga)<?", [GAP])
    H.db.commit()

def summary(c):
    T = c.execute('SELECT ts,match,lg,line,odds,p,ev,minute,gh,ga,l0,fh,fa,res,pnl FROM tt_tips ORDER BY ts DESC').fetchall()
    st = [r for r in T if r[13] and r[13] != '冇結果' and not r[13].startswith('無效')]; n = len(st); pnl = sum(r[14] for r in st)
    Ag = c.execute('SELECT minute,n,sp,sh,ll FROM tt_agg ORDER BY minute').fetchall(); N = sum(r[1] for r in Ag)
    return dict(ok=S['ok'], err=S['err'], last_ok=S['last_ok'], upd=S['upd'], n=S['n'], live=S['live'], ev_min=EV_MIN, now=S['now'][:10],
                rec=dict(n=len(T), settled=n, win=sum(1 for r in st if r[14] > 0), pnl=round(pnl, 2), roi=round(pnl / n, 4) if n else None,
                         avgp=round(sum(r[5] for r in st) / n, 3) if n else None,
                         last=[dict(ts=r[0], match=r[1], lg=r[2], line=r[3], odds=r[4], p=r[5], ev=r[6], minute=r[7], sc=[r[8], r[9]], l0=r[10],
                                    fin=[r[11], r[12]] if r[11] is not None else None, res=r[13], pnl=r[14]) for r in T[:30]]),
                cal=dict(n=N, ll=round(sum(r[4] for r in Ag) / N, 4) if N else None, by=[[r[0], r[1], round(r[2] / r[1], 3), round(r[3] / r[1], 3)] for r in Ag]))
