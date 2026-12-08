"""可選：The Odds API 多莊家賠率（需要 GitHub Secret ODDS_API_KEY；免費版每月 500 credits）。
每次請求成本 = 市場數 × 地區數。預設：NBA 每 8 小時一次（3 credits，約 279/月）；
五大聯賽每 48 小時一次（主客和 + 大小 = 2 credits × 5 聯賽，約 155/月）。合共約 434/月。
剩餘 credits 少於 30 會自動停止。"""
import os, json, time, urllib.request, urllib.parse
KEY = os.environ.get('ODDS_API_KEY', '').strip()
OUT = 'odds_api.json'
BASE = 'https://api.the-odds-api.com/v4/sports/{}/odds/?'
JOBS = [('basketball_nba', 'h2h,spreads,totals', 8),
        ('soccer_epl', 'h2h,totals', 48), ('soccer_spain_la_liga', 'h2h,totals', 48), ('soccer_italy_serie_a', 'h2h,totals', 48),
        ('soccer_germany_bundesliga', 'h2h,totals', 48), ('soccer_france_ligue_one', 'h2h,totals', 48)]
REGION = os.environ.get('ODDS_API_REGION', 'eu')
def main():
    st = json.load(open(OUT)) if os.path.exists(OUT) else {'sports': {}, 'remaining': None}
    if not KEY: print('odds_api: 未設定 ODDS_API_KEY，略過'); return
    now = time.time()
    for sport, mk, hrs in JOBS:
        prev = st['sports'].get(sport, {})
        if now - prev.get('t', 0) < hrs*3600 - 600: continue
        if st.get('remaining') is not None and st['remaining'] < 30: print('odds_api: credits 不足，停止'); break
        q = urllib.parse.urlencode(dict(apiKey=KEY, regions=REGION, markets=mk, oddsFormat='decimal', dateFormat='iso'))
        try:
            with urllib.request.urlopen(urllib.request.Request(BASE.format(sport)+q, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30) as r:
                data = json.load(r); rem = r.headers.get('x-requests-remaining')
        except Exception as e:
            print('odds_api error', sport, e); continue
        st['remaining'] = int(float(rem)) if rem else st.get('remaining')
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
        st['sports'][sport] = {'t': now, 'events': ev}
        print('odds_api', sport, len(ev), 'events; remaining', st['remaining'])
    json.dump(st, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
if __name__ == '__main__': main()
