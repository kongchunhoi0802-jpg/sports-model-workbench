"""NBA 球員出場數據：為每場已完場常規賽收集 ESPN 技術統計。
按月份存放於 nba_box/YYYY-MM.json.gz（只改寫有新比賽的月份，避免倉庫膨脹）。"""
import json, gzip, os, urllib.request, concurrent.futures as cf
UA = {'User-Agent': 'Mozilla/5.0'}
SUM = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={}'
DIR = 'nba_box'
def get(u):
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30) as r: return json.load(r)
        except Exception: pass
def num(x):
    try: return float(x)
    except Exception: return 0.0
def parse(eid):
    try: return _parse(eid)
    except Exception: return None
def _parse(eid):
    d = get(SUM.format(eid))
    if not d: return None
    try: comp = d['header']['competitions'][0]
    except Exception: return None
    if not comp.get('status', {}).get('type', {}).get('completed'): return None
    side = {c['team']['id']: c['homeAway'] for c in comp['competitors']}
    out = {}
    for p in d.get('boxscore', {}).get('players', []):
        ha = side.get(p['team']['id']); rows = []
        st = p['statistics'][0]; keys = st['keys']
        for a in st['athletes']:
            if 'id' not in a.get('athlete', {}): continue
            pid = a['athlete']['id']; nm = a['athlete'].get('shortName') or a['athlete']['displayName']
            if a.get('didNotPlay') or not a.get('stats'):
                rows.append([pid, nm, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, int(bool(a.get('starter')))]); continue
            v = dict(zip(keys, a['stats']))
            fg = v.get('fieldGoalsMade-fieldGoalsAttempted', '0-0').split('-'); ft = v.get('freeThrowsMade-freeThrowsAttempted', '0-0').split('-')
            rows.append([pid, nm, num(v.get('minutes')), num(v.get('points')), num(fg[0]), num(fg[1]), num(ft[0]), num(ft[1]),
                         num(v.get('offensiveRebounds')), num(v.get('defensiveRebounds')), num(v.get('assists')), num(v.get('steals')),
                         num(v.get('blocks')), num(v.get('turnovers')), num(v.get('fouls')), int(bool(a.get('starter')))])
        out[ha] = rows
    if 'home' not in out or 'away' not in out: return None
    return out
SB = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={}&limit=50'
OLD = 'nba_ids_old.json'
def old_ids():
    # 2017-18 至 2021-22 季的 ESPN 賽事編號（nba_odds.jsonl 由 2022-23 季開始）
    if os.path.exists(OLD): return json.load(open(OLD))
    import datetime as dt
    days = []; d = dt.date(2017, 10, 15)
    while d < dt.date(2022, 6, 30):
        if d.month not in (7, 8, 9): days.append(d)
        d += dt.timedelta(days=1)
    def sb(d):
        j = get(SB.format(d.strftime('%Y%m%d'))) or {}; out = []
        for e in j.get('events', []):
            if (e.get('season') or {}).get('type') != 2: continue
            c = e['competitions'][0]; t = {x['homeAway']: x for x in c['competitors']}
            out.append({'id': e['id'], 'date': e['date'], 'home': t['home']['team']['displayName'], 'away': t['away']['team']['displayName'], 'hs': t['home'].get('score'), 'type': 2})
        return out
    with cf.ThreadPoolExecutor(16) as ex: L = [g for l in ex.map(sb, days) for g in l]
    json.dump(L, open(OLD, 'w'), separators=(',', ':')); return L
def load():
    box = {}
    if os.path.isdir(DIR):
        for f in sorted(os.listdir(DIR)):
            if f.endswith('.json.gz'): box.update(json.load(gzip.open(os.path.join(DIR, f), 'rt')))
    return box
def save(box, months):
    os.makedirs(DIR, exist_ok=True)
    for m in months:
        part = {k: v for k, v in box.items() if v['date'][:7] == m}
        with open(os.path.join(DIR, m + '.json.gz'), 'wb') as fh, gzip.GzipFile(fileobj=fh, mode='wb', mtime=0) as gz:
            gz.write(json.dumps(part, separators=(',', ':'), sort_keys=True).encode())
def main():
    box = load()
    games = old_ids() + [json.loads(l) for l in open('nba_odds.jsonl')]
    todo = [g for g in games if g['id'] not in box and g.get('hs') not in (None, '', '0') and g.get('type', 2) == 2]
    print('nba_box: have', len(box), 'todo', len(todo))
    changed = set()
    with cf.ThreadPoolExecutor(16) as ex:
        for g, r in zip(todo, ex.map(lambda g: parse(g['id']), todo)):
            if r: box[g['id']] = {'date': g['date'], 'hn': g['home'], 'an': g['away'], **r}; changed.add(g['date'][:7])
    save(box, changed)
    print('nba_box: total', len(box), 'months written', sorted(changed))
if __name__ == '__main__': main()
