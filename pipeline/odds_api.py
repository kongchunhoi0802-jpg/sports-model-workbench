"""可選：The Odds API 多莊家賠率（需要 GitHub Secret ODDS_API_KEY；免費版每月 500 credits）。
每次賠率請求成本 = 市場數 × 地區數；查詢賽程（/events）不收 credits。
做法：
- 17 個足球聯賽 + NBA，只喺未來 36 小時有比賽先攞賠率（足球每聯賽最多每 20 小時一次，2 credits；NBA 每 12 小時一次，3 credits）。
- 按本月剩餘 credits ÷ 剩餘日數，限制每日用量，唔會一開頭就用晒。
- 剩餘 credits 少於 20 會自動停止。
"""
import os, json, time, calendar, datetime as dt, urllib.request, urllib.parse
KEY = os.environ.get('ODDS_API_KEY', '').strip()
OUT = 'odds_api.json'
API = 'https://api.the-odds-api.com/v4/sports/{}/{}/?'
REGION = os.environ.get('ODDS_API_REGION', 'eu')
# (Odds API 代號, football-data 代號 / 'nba', 市場, 最短間隔小時)
JOBS = [('basketball_nba', 'nba', 'h2h,spreads,totals', 12),
        ('soccer_epl', 'E0', 'h2h,totals', 20), ('soccer_spain_la_liga', 'SP1', 'h2h,totals', 20),
        ('soccer_italy_serie_a', 'I1', 'h2h,totals', 20), ('soccer_germany_bundesliga', 'D1', 'h2h,totals', 20),
        ('soccer_france_ligue_one', 'F1', 'h2h,totals', 20), ('soccer_efl_champ', 'E1', 'h2h,totals', 20),
        ('soccer_england_league1', 'E2', 'h2h,totals', 20), ('soccer_spl', 'SC0', 'h2h,totals', 20),
        ('soccer_netherlands_eredivisie', 'N1', 'h2h,totals', 20), ('soccer_belgium_first_div', 'B1', 'h2h,totals', 20),
        ('soccer_portugal_primeira_liga', 'P1', 'h2h,totals', 20), ('soccer_turkey_super_league', 'T1', 'h2h,totals', 20),
        ('soccer_greece_super_league', 'G1', 'h2h,totals', 20), ('soccer_germany_bundesliga2', 'D2', 'h2h,totals', 20),
        ('soccer_italy_serie_b', 'I2', 'h2h,totals', 20), ('soccer_spain_segunda_division', 'SP2', 'h2h,totals', 20),
        ('soccer_france_ligue_two', 'F2', 'h2h,totals', 20)]
CODE = {s: c for s, c, *_ in JOBS}
RESERVE = 20

def get(url):
    time.sleep(1.5)   # 免費版有每秒請求限制
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30) as r:
        return json.load(r), r.headers.get('x-requests-remaining')

def parse(data):
    ev = []
    for e in data:
        bks = []
        for b in e.get('bookmakers', []):
            row = {'b': b['title']}
            for m in b.get('markets', []):
                oc = {o['name']: o for o in m['outcomes']}
                if m['key'] == 'h2h':
                    row['ml'] = [oc.get(e['home_team'], {}).get('price'), oc.get('Draw', {}).get('price'), oc.get(e['away_team'], {}).get('price')]
                elif m['key'] == 'spreads':
                    h = oc.get(e['home_team'], {}); a = oc.get(e['away_team'], {})
                    row['sp'] = [h.get('point'), h.get('price'), a.get('price')]
                elif m['key'] == 'totals':
                    o_ = oc.get('Over', {}); u = oc.get('Under', {})
                    row['tot'] = [o_.get('point'), o_.get('price'), u.get('price')]
            bks.append(row)
        ev.append({'t': e['commence_time'], 'home': e['home_team'], 'away': e['away_team'], 'books': bks})
    return ev

def main():
    st = json.load(open(OUT)) if os.path.exists(OUT) else {}
    st.setdefault('sports', {}); st.setdefault('remaining', None); st.setdefault('day', {}); st.setdefault('next', {})
    if not KEY: print('odds_api: 未設定 ODDS_API_KEY，略過'); return
    now = time.time(); today = dt.datetime.now(dt.timezone.utc)
    dkey = today.strftime('%Y-%m-%d'); spent = st['day'].get(dkey, 0)
    days_left = calendar.monthrange(today.year, today.month)[1] - today.day + 1
    rem = st['remaining']
    cap = 40 if rem is None else max(0, (rem - RESERVE) / days_left)
    # 先查邊啲聯賽 36 小時內有波（/events 唔收 credits；每 6 小時查一次）
    soon = {}
    for sport, code, mk, hrs in JOBS:
        nx = st['next'].get(sport)
        if nx and now - nx.get('chk', 0) < 6*3600: soon[sport] = nx.get('t'); continue
        try:
            evs, _ = get(API.format(sport, 'events') + urllib.parse.urlencode(dict(apiKey=KEY, dateFormat='unix')))
            ts = sorted(e['commence_time'] for e in evs if e['commence_time'] > now)
            st['next'][sport] = {'chk': now, 't': ts[0] if ts else None}; soon[sport] = ts[0] if ts else None
        except Exception as e:
            print('odds_api events error', sport, e); soon[sport] = (st['next'].get(sport) or {}).get('t')
    todo = []
    for sport, code, mk, hrs in JOBS:
        prev = st['sports'].get(sport, {})
        if now - prev.get('t', 0) < hrs*3600 - 600: continue
        t0 = soon.get(sport)
        if not t0 or t0 - now > 36*3600: continue
        todo.append((t0, sport, mk))
    todo.sort()   # 越快開波越優先
    for t0, sport, mk in todo:
        cost = len(mk.split(',')) * len(REGION.split(','))
        if rem is not None and rem - cost < RESERVE: print('odds_api: credits 不足，停止'); break
        if spent + cost > cap: print(f'odds_api: 今日已用 {spent}，上限 {cap:.0f}，餘下留俾之後'); break
        q = urllib.parse.urlencode(dict(apiKey=KEY, regions=REGION, markets=mk, oddsFormat='decimal', dateFormat='iso'))
        try:
            data, r_ = get(API.format(sport, 'odds') + q)
        except Exception as e:
            print('odds_api error', sport, e); continue
        rem = int(float(r_)) if r_ else rem; spent += cost
        st['sports'][sport] = {'t': now, 'events': parse(data)}
        print('odds_api', sport, len(data), 'events; remaining', rem)
    st['remaining'] = rem; st['day'] = {dkey: spent}
    json.dump(st, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))

if __name__ == '__main__': main()
