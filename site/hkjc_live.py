"""馬會走地賠率自動讀取 + 走地價值計算 + 紙上記錄（背景執行，唔使開網頁）
- 每 40 秒（有模型場次進行中）／10 分鐘（冇）讀一次馬會足球賠率（入球大細 HIL、主客和 HAD）
- 用 ESPN 即時比分、分鐘、紅牌 + 賽前預期入球（data.json 嘅 fb_live）計公平賠率
- 期望值 >= 5% 先算「值得買」；每個盤口第一次出現就鎖死時間、賠率、概率，賽後自動結算
- 第 60／70／80 分鐘自動記錄「仲會唔會再入球」概率，賽後對答案（唔使賠率嘅準確度測試）
注意：馬會冇正式開放呢個數據，佢改版或者封鎖就會停，狀態會寫明。"""
import json, math, os, re, sqlite3, threading, time, urllib.request
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get('LIVE_DB') or os.path.join(HERE, 'bets.db')
Q = open(os.path.join(HERE, 'hkjc_query.txt')).read()
GQL = 'https://info.cld.hkjc.com/graphql/base/'
RAW = 'https://raw.githubusercontent.com/kongchunhoi0802-jpg/sports-model-workbench/main/data/data.json'
EV_MIN = 0.05          # 模型有誤差：期望值要 5% 以上先提示
P_MIN, P_MAX = 0.08, 0.92
CHECK = (60, 70, 80)    # 準確度測試鎖定時間
S = dict(upd=0, ok=None, err='', fails=0, last_ok=0, hk_n=0, matches=[], now=[], fb_t=0, fb=None, ev={}, loop=0)
LOCK = threading.Lock()

db = sqlite3.connect(DB, check_same_thread=False)
db.execute("""CREATE TABLE IF NOT EXISTS live_tips(k TEXT PRIMARY KEY, ts REAL, match TEXT, espn TEXT, sl TEXT, mkt TEXT, side TEXT,
  line REAL, odds REAL, p REAL, pl REAL, fair REAL, ev REAL, minute REAL, gh INT, ga INT, fh INT, fa INT, res TEXT, pnl REAL)""")
db.execute("""CREATE TABLE IF NOT EXISTS live_cal(k TEXT PRIMARY KEY, ts REAL, match TEXT, espn TEXT, sl TEXT, minute INT, p REAL, g0 INT, fg INT, hit INT)""")
db.commit()

def _get(url, data=None, hd=None, t=15):
    h = {'User-Agent': 'Mozilla/5.0'}; h.update(hd or {})
    r = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(r, timeout=t) as f:
        b = f.read()
        if f.headers.get('Content-Encoding') == 'gzip':
            import gzip; b = gzip.decompress(b)
        return json.loads(b)

def hkjc():
    body = json.dumps(dict(operationName='matchList', query=Q, variables=dict(fbOddsTypes=['HIL', 'HAD'], fbOddsTypesM=['HIL', 'HAD'], showAllMatch=True))).encode()
    j = _get(GQL, body, {'content-type': 'application/json', 'origin': 'https://bet.hkjc.com', 'referer': 'https://bet.hkjc.com/'}, 20)
    if j.get('errors') and not (j.get('data') or {}).get('matches'): raise RuntimeError(str(j['errors'])[:120])
    out = []
    for m in (j.get('data') or {}).get('matches') or []:
        pools = {}
        for p in m.get('foPools') or []:
            L = []
            for l in p.get('lines') or []:
                c = {x['str']: x['currentOdds'] for x in l.get('combinations') or [] if x.get('status') in (None, 'AVAILABLE')}
                L.append(dict(cond=l.get('condition'), st=l.get('status'), main=l.get('main'), o=c))
            pools[p['oddsType']] = dict(st=p.get('status'), inplay=p.get('inplay'), lines=L)
        rr = m.get('runningResult') or {}
        out.append(dict(id=m['id'], fe=m.get('frontEndId'), ko=m['kickOffTime'], st=m.get('status'), h=m['homeTeam']['name_en'], a=m['awayTeam']['name_en'],
                        hc=m['homeTeam']['name_ch'], ac=m['awayTeam']['name_ch'], lg=(m.get('tournament') or {}).get('name_ch'),
                        sc=[rr.get('homeScore'), rr.get('awayScore')] if rr else None, pools=pools))
    return out

def _ts(s):
    s = s.replace('.000', '');
    try: return datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()
    except Exception: return 0

AL = {'utd': 'united', 'man': 'manchester', 'st': 'saint', 'wolves': 'wolverhampton', 'spurs': 'tottenham'}
def toks(n):
    n = re.sub(r'[^a-z0-9 ]', ' ', str(n or '').lower())
    return {AL.get(w, w) for w in n.split() if w not in ('fc', 'afc', 'cf', 'sc', 'ac', 'the', 'de', 'club') and len(w) > 1}
def sim(a, b):
    A, B = toks(a), toks(b)
    if not A or not B: return 0
    return len(A & B) / min(len(A), len(B))

def fb_live():
    if S['fb'] is None or time.time() - S['fb_t'] > 600:
        try: S['fb'] = _get(RAW + '?t=%d' % int(time.time() // 600)).get('fb_live'); S['fb_t'] = time.time()
        except Exception as e: S['err'] = '模型數據讀唔到：%s' % str(e)[:60]
    return S['fb'] or {'m': [], 'model': None}

def espn(sl):
    try:
        for e in _get('https://site.api.espn.com/apis/site/v2/sports/soccer/%s/scoreboard' % sl).get('events', []): S['ev'][e['id']] = e
    except Exception: pass

# ---- 同 livefb.js 一樣嘅走地入球模型 ----
B = [0, 15, 30, 45, 60, 75, 90]
def W(t, w):
    o = 0
    for i in range(6):
        a, b = B[i], B[i + 1]; o += w[i] * min(1, max(0, (b - max(t, a)) / (b - a)))
    return o + (w[6] if t < 90 else w[6] * max(.1, (97 - t) / 7))
def mu(lam, t, own, opp, d, P):
    k = P['k']; st = k[0] if d <= -2 else k[1] if d == -1 else k[2] if d == 1 else k[3] if d >= 2 else 0
    return lam * W(t, P['w']) * math.exp(k[4] * own + k[5] * opp + st + k[6])
def pois(l, n=10):
    o = []; p = math.exp(-l)
    for i in range(n + 1): o.append(p); p *= l / (i + 1)
    return o
def state(e, lam, P):
    c = e['competitions'][0]; s = c['status']; tp = s['type']; T = {x['homeAway']: x for x in c['competitors']}
    t = (s.get('clock') or 0) / 60
    if tp.get('name') == 'STATUS_HALFTIME': t = 45
    if s.get('period') == 1: t = min(t, 45)
    red = {'h': 0, 'a': 0}
    for d in c.get('details') or []:
        if d.get('redCard'): red['h' if (d.get('team') or {}).get('id') == T['home']['team']['id'] else 'a'] += 1
    gh, ga = int(T['home'].get('score') or 0), int(T['away'].get('score') or 0)
    mh = mu(lam[0], t, red['h'], red['a'], gh - ga, P); ma = mu(lam[1], t, red['a'], red['h'], ga - gh, P)
    names = [T['home']['team'].get(k) for k in ('displayName', 'shortDisplayName', 'name')], [T['away']['team'].get(k) for k in ('displayName', 'shortDisplayName', 'name')]
    return dict(t=t, gh=gh, ga=ga, red=red, st=tp.get('state'), done=bool(tp.get('completed')), ht=tp.get('name') == 'STATUS_HALFTIME', clock=s.get('displayClock'), mh=mh, ma=ma, names=names)
def dist(st):
    a, b = pois(st['mh']), pois(st['ma']); H = D = A = 0; tot = {}
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            p = x * y; fh, fa = st['gh'] + i, st['ga'] + j
            if fh > fa: H += p
            elif fh == fa: D += p
            else: A += p
            tot[fh + fa] = tot.get(fh + fa, 0) + p
    return H, D, A, tot
def ou(tot, line, over):
    parts = [line - .25, line + .25] if round(line * 4) % 2 else [line]; w = l = 0
    for h in parts:
        for g, p in tot.items():
            d = (g - h) if over else (h - g)
            if d > 1e-9: w += p / len(parts)
            elif d < -1e-9: l += p / len(parts)
    return w, l
def cond(c):
    try: return sum(float(x) for x in str(c).split('/')) / len(str(c).split('/'))
    except Exception: return None
def settle_ou(line, over, total):
    parts = [line - .25, line + .25] if round(line * 4) % 2 else [line]; r = 0
    for h in parts:
        d = (total - h) if over else (h - total); r += (1 if d > 1e-9 else -1 if d < -1e-9 else 0) / len(parts)
    return r  # 1 全贏，.5 贏半，0 走盤，-.5 輸半，-1 全輸

def pair(fbm, H):
    """模型場次 ↔ 馬會場次：開波時間相差 20 分鐘內，兩隊名都似"""
    ko = _ts(fbm['utc']); best = None
    for h in H:
        if abs(_ts(h['ko']) - ko) > 1200: continue
        s = sim(fbm['home'], h['h']) + sim(fbm['away'], h['a'])
        e = S['ev'].get(fbm.get('id'))
        if e:
            T = {x['homeAway']: x for x in e['competitions'][0]['competitors']}
            s = max(s, sim(T['home']['team'].get('displayName'), h['h']) + sim(T['away']['team'].get('displayName'), h['a']))
        if s >= 1 and (best is None or s > best[0]): best = (s, h)
    return best and best[1]

def step():
    X = fb_live(); P = X.get('model')
    now = time.time()
    act = [m for m in X.get('m', []) if -300 < now - _ts(m['utc']) < 2.3 * 3600]
    try:
        H = hkjc()
        if S['ok'] is False: ntfy('馬會走地數據恢復', '已經重新讀到馬會賠率，走地提示恢復。', 3, 'white_check_mark')
        S['ok'] = True; S['fails'] = 0; S['last_ok'] = now; S['hk_n'] = len(H)
        if S['err'].startswith('馬會'): S['err'] = ''
    except Exception as e:
        S['fails'] += 1; H = []
        if S['fails'] >= 3: S['ok'] = False; S['err'] = '馬會數據停咗（連續 %d 次讀唔到：%s）' % (S['fails'], str(e)[:60])
        if S['fails'] == 3: ntfy('馬會走地數據停咗', '連續 3 次讀唔到馬會賠率，走地提示暫停。恢復會再通知你。', 3, 'warning')
    for sl in {m['sl'] for m in act}: espn(sl)
    out, hot = [], []
    for m in act:
        e = S['ev'].get(m.get('id'))
        if not e or not P: continue
        st = state(e, m['lam'], P); h = pair(m, H)
        name = m['home'] + ' vs ' + m['away']
        row = dict(k=m['k'], match=name, lg=m.get('lg'), utc=m['utc'], espn=m.get('id'), st=st['st'], clock=st['clock'], ht=st['ht'], t=round(st['t'], 1),
                   sc=[st['gh'], st['ga']], red=st['red'], hk=bool(h), hk_name=h and (h['hc'] + ' 對 ' + h['ac']), hk_sc=h and h['sc'], lines=[], had=None, note='')
        if st['st'] == 'in' and not st['done']:
            Hp, Dp, Ap, tot = dist(st); pg = 1 - math.exp(-(st['mh'] + st['ma']))
            for cm in CHECK:   # 準確度測試：唔使賠率
                if cm <= st['t'] < cm + 4 and not st['ht']:
                    db.execute('INSERT OR IGNORE INTO live_cal(k,ts,match,espn,sl,minute,p,g0) VALUES(?,?,?,?,?,?,?,?)', [m['k'] + '|' + str(cm), now, name, m.get('id'), m['sl'], cm, pg, st['gh'] + st['ga']])
            if h:
                same = h['sc'] is None or (h['sc'][0] is not None and int(h['sc'][0]) == st['gh'] and int(h['sc'][1]) == st['ga'])
                if not same: row['note'] = '馬會比分同 ESPN 未對得上（啱啱入波？），暫停計算'
                hil = h['pools'].get('HIL') or {}
                if same and hil.get('inplay') and hil.get('st') in (None, 'SELLING'):
                    for l in hil['lines']:
                        L = cond(l['cond']); oO, oU = l['o'].get('H'), l['o'].get('L')
                        if L is None or not oO or not oU or l.get('st') not in (None, 'AVAILABLE'): continue
                        oO, oU = float(oO), float(oU); wO, lO = ou(tot, L, True); wU, lU = ou(tot, L, False)
                        evO, evU = wO * (oO - 1) - lO, wU * (oU - 1) - lU
                        row['lines'].append(dict(line=l['cond'], L=L, oO=oO, oU=oU, pO=round(wO, 4), pU=round(wU, 4), fO=round(1 + lO / wO, 2) if wO > 0 else None, fU=round(1 + lU / wU, 2) if wU > 0 else None, evO=round(evO, 4), evU=round(evU, 4)))
                        for side, ev, p, pl, o, f in (('大', evO, wO, lO, oO, 1 + lO / wO if wO else 0), ('細', evU, wU, lU, oU, 1 + lU / wU if wU else 0)):
                            if ev >= EV_MIN and P_MIN <= p <= P_MAX: hot.append(dict(match=name, mkt='入球大細', side=side, line=l['cond'], L=L, odds=o, p=p, pl=pl, fair=f, ev=ev, t=st['t'], clock=st['clock'], sc=[st['gh'], st['ga']], espn=m.get('id'), sl=m['sl'], k=m['k']))
                had = h['pools'].get('HAD') or {}
                if same and had.get('inplay') and had.get('st') in (None, 'SELLING') and had['lines']:
                    o = had['lines'][0]['o']; row['had'] = dict(o=o, p=[round(Hp, 4), round(Dp, 4), round(Ap, 4)])
                    for side, key, p in (('主勝', 'H', Hp), ('和', 'D', Dp), ('客勝', 'A', Ap)):
                        if o.get(key):
                            ev = p * float(o[key]) - 1
                            if ev >= EV_MIN and P_MIN <= p <= P_MAX: hot.append(dict(match=name, mkt='主客和', side=side, line='', L=None, odds=float(o[key]), p=p, pl=1 - p, fair=1 / p, ev=ev, t=st['t'], clock=st['clock'], sc=[st['gh'], st['ga']], espn=m.get('id'), sl=m['sl'], k=m['k']))
                if not hil.get('inplay') and not had.get('inplay'): row['note'] = row['note'] or '馬會呢場冇開走地'
            else: row['note'] = '馬會冇開呢場'
        out.append(row)
    for x in hot:   # 鎖死：同一場同一盤口同一邊只記第一次；第一次出現就推通知
        k = '|'.join([x['k'], x['mkt'], x['side'], str(x['line'])])
        new = not db.execute('SELECT 1 FROM live_tips WHERE k=?', [k]).fetchone()
        if new: push(x)
        db.execute('INSERT OR IGNORE INTO live_tips(k,ts,match,espn,sl,mkt,side,line,odds,p,pl,fair,ev,minute,gh,ga) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                   [k, now, x['match'], x['espn'], x['sl'], x['mkt'], x['side'], x['L'], x['odds'], x['p'], x['pl'], x['fair'], x['ev'], x['t'], x['sc'][0], x['sc'][1]])
    db.commit(); settle()
    with LOCK: S['matches'] = out; S['now'] = sorted(hot, key=lambda x: -x['ev']); S['upd'] = now
    return bool(act)

TOPIC_F = os.path.join(HERE, 'ntfy_topic.txt')   # 唔入 git：個 topic 名就係「密碼」
SITE = 'https://kongchunhoi0802-jpg.github.io/sports-model-workbench/'
SUPA = 'https://gcdlnuluzfrusxjdfybt.supabase.co/functions/v1/api'
def publish():
    """將走地狀態推上 Supabase，App（GitHub Pages）同舊網址都讀呢份"""
    try:
        sec = os.environ.get('LIVE_SECRET') or open(os.path.join(HERE, '.live_secret')).read().strip()
        r = urllib.request.Request(SUPA + '/api/live_push', data=json.dumps(summary(), default=float).encode(), headers={'Content-Type': 'application/json', 'x-live-secret': sec}, method='POST')
        urllib.request.urlopen(r, timeout=20).read()
    except Exception as e: print('publish fail', e, flush=True)
def ntfy(title, msg, pri=4, tags='soccer'):
    try: topic = os.environ.get('NTFY_TOPIC') or open(TOPIC_F).read().strip()
    except Exception: return
    hr = (datetime.now(timezone.utc).hour + 8) % 24
    if hr >= 23 or hr < 8: pri = min(pri, 2)   # 夜晚 23:00–08:00 靜音（照出通知，唔響唔震）
    try:
        body = json.dumps(dict(topic=topic, title=title, message=msg, priority=pri, tags=[tags], click=SITE)).encode()
        r = urllib.request.Request('https://ntfy.sh/', data=body, headers={'Content-Type': 'application/json'})
        urllib.request.urlopen(r, timeout=10).read()
    except Exception as e: print('ntfy fail', e, flush=True)
def push(x):
    h, a = (x['match'].split(' vs ') + [''])[:2]
    ntfy('走地值得買（測試中）', f"{h} vs {a}  {x.get('clock') or ''} {x['sc'][0]}:{x['sc'][1]}\n{x['mkt']}：{x['side']} {x['line']} @ {x['odds']:.2f}\n模型 {x['p']*100:.0f}%，公平價 {x['fair']:.2f}，期望值 +{x['ev']*100:.1f}%\n落注前睇清楚馬會賠率仲係咪一樣")
def settle():
    rows = db.execute('SELECT k,espn,sl,mkt,side,line,odds FROM live_tips WHERE res IS NULL AND ts<?', [time.time() - 1800]).fetchall()
    cal = db.execute('SELECT k,espn,sl,g0 FROM live_cal WHERE hit IS NULL AND ts<?', [time.time() - 1200]).fetchall()
    need = {r[1]: r[2] for r in rows} | {r[1]: r[2] for r in cal}
    fin = {}
    for eid, sl in need.items():
        e = S['ev'].get(eid)
        if not e or not e['competitions'][0]['status']['type'].get('completed'):
            try: e = _get('https://site.api.espn.com/apis/site/v2/sports/soccer/%s/summary?event=%s' % (sl, eid)).get('header'); e = e and {'competitions': e['competitions']}
            except Exception: e = None
        if e and e['competitions'][0]['status']['type'].get('completed'):
            T = {x['homeAway']: x for x in e['competitions'][0]['competitors']}; fin[eid] = (int(T['home']['score']), int(T['away']['score']))
    for k, eid, sl, mkt, side, line, o in rows:
        if eid not in fin: continue
        fh, fa = fin[eid]
        if mkt == '入球大細': r = settle_ou(line, side == '大', fh + fa)
        else: r = 1 if (side == '主勝' and fh > fa) or (side == '和' and fh == fa) or (side == '客勝' and fa > fh) else -1
        pnl = r * (o - 1) if r > 0 else r
        db.execute('UPDATE live_tips SET fh=?,fa=?,res=?,pnl=? WHERE k=?', [fh, fa, {1: '贏', .5: '贏半', 0: '走盤', -.5: '輸半', -1: '輸'}[r], round(pnl, 4), k])
    for k, eid, sl, g0 in cal:
        if eid in fin: fg = sum(fin[eid]); db.execute('UPDATE live_cal SET fg=?,hit=? WHERE k=?', [fg, int(fg > g0), k])
    db.commit()

def loop():
    while True:
        try: busy = step()
        except Exception as e: busy = False; S['err'] = '走地計算出錯：%s' % str(e)[:80]
        S['loop'] = time.time()
        publish()
        time.sleep(40 if busy else 600)

def start():
    threading.Thread(target=loop, daemon=True).start()

def summary():
    c = sqlite3.connect(DB)
    T = c.execute('SELECT ts,match,mkt,side,line,odds,p,fair,ev,minute,gh,ga,fh,fa,res,pnl FROM live_tips ORDER BY ts DESC').fetchall()
    st = [r for r in T if r[14]]; n = len(st); pnl = sum(r[15] for r in st)
    C = c.execute('SELECT minute,p,hit FROM live_cal WHERE hit IS NOT NULL').fetchall()
    DBT = [list(r) for r in c.execute('SELECT * FROM live_tips').fetchall()]; DBC = [list(r) for r in c.execute('SELECT * FROM live_cal').fetchall()]
    c.close()
    cal = {}
    for mi, p, hit in C:
        c = cal.setdefault(mi, [0, 0, 0]); c[0] += 1; c[1] += p; c[2] += hit
    ll = -sum(math.log(max(1e-6, p if hit else 1 - p)) for _, p, hit in C) / len(C) if C else None
    with LOCK:
        return dict(_db=dict(tips=DBT, cal=DBC), runner=os.environ.get('LIVE_RUNNER', 'sandbox'), upd=S['upd'], ok=S['ok'], err=S['err'], last_ok=S['last_ok'], hk_n=S['hk_n'], loop=S['loop'], ev_min=EV_MIN, matches=S['matches'], now=S['now'],
                    rec=dict(n=len(T), settled=n, win=sum(1 for r in st if r[15] > 0), pnl=round(pnl, 2), roi=round(pnl / n, 4) if n else None,
                             last=[dict(ts=r[0], match=r[1], mkt=r[2], side=r[3], line=r[4], odds=r[5], p=round(r[6], 3), fair=round(r[7], 2), ev=round(r[8], 3), minute=r[9], sc=[r[10], r[11]], fin=[r[12], r[13]] if r[12] is not None else None, res=r[14], pnl=r[15]) for r in T[:30]]),
                    cal=dict(n=len(C), ll=round(ll, 4) if ll else None, by=[[mi, c[0], round(c[1] / c[0], 3), round(c[2] / c[0], 3)] for mi, c in sorted(cal.items())]))

def restore():
    """GitHub 每次換班：由 Supabase 攞返之前嘅走地記錄（鎖定咗嘅提示同準確度測試）"""
    try:
        d = _get(SUPA + '/api/live_value', t=20).get('_db') or {}
        for r in d.get('tips', []): db.execute('INSERT OR IGNORE INTO live_tips VALUES(%s)' % ','.join('?' * len(r)), r)
        for r in d.get('cal', []): db.execute('INSERT OR IGNORE INTO live_cal VALUES(%s)' % ','.join('?' * len(r)), r)
        db.commit(); print('restored', len(d.get('tips', [])), len(d.get('cal', [])), flush=True)
    except Exception as e: print('restore fail', e, flush=True)

if __name__ == '__main__':
    # GitHub Actions：每班行最多約 5 小時 45 分鐘，下一班自動接手
    restore(); end = time.time() + int(os.environ.get('LIVE_MAX_S', '20700'))
    while time.time() < end:
        try: busy = step()
        except Exception as e: busy = False; S['err'] = '走地計算出錯：%s' % str(e)[:80]
        S['loop'] = time.time(); publish()
        print(time.strftime('%H:%M:%S'), 'ok' if S['ok'] else S['err'], 'hk', S['hk_n'], 'busy', busy, flush=True)
        time.sleep(max(1, min(40 if busy else 600, end - time.time())))
