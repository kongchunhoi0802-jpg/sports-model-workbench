"""足球走地（免費 ESPN）：為未來 30 小時內同啱啱開波嘅足球場次，
① 用模型賽前勝負＋大小 2.5 勝率反推兩隊預期入球（Poisson）；② 對應 ESPN 比賽編號。
網站走地頁用即時比分、時間、紅牌，加上 fb_live_model.json（今季約 2000 場擬合）計即時勝率。輸出 data.json 嘅 fb_live。"""
import json, os, re, difflib, unicodedata, datetime as dt, math, requests
import numpy as np
from scipy.optimize import minimize
from scipy.stats import poisson
from season import FBL
SLUG = {z: e for c, z, e, _ in FBL}
now = dt.datetime.now(dt.timezone.utc)
ts = lambda u: dt.datetime.fromisoformat(u.replace('Z', '+00:00'))
P = 'fb_live.json'
C = json.load(open(P, encoding='utf-8')) if os.path.exists(P) else {}
C.setdefault('eid', {}); C.setdefault('sb', {})
S = requests.Session(); S.headers.update({'User-Agent': 'Mozilla/5.0'})
def norm(t):
    t = unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'\b(fc|cf|afc|sc|ac|calcio|club|de|the)\b|[^a-z ]', '', t).strip()
sim = lambda a, b: difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()
def board(slug, d):
    k = f'{slug}|{d:%Y%m%d}'; c = C['sb'].get(k)
    if c and (now - ts(c['at'])).total_seconds() < 6 * 3600: return c['ev']
    try: j = S.get(f'https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={d:%Y%m%d}&limit=200', timeout=20).json()
    except Exception: return c['ev'] if c else []
    ev = [[e['id'], {t['homeAway']: t['team']['displayName'] for t in e['competitions'][0]['competitors']}] for e in j.get('events', [])]
    C['sb'][k] = {'at': now.isoformat(), 'ev': ev}; return ev
def find(k, m):
    if C['eid'].get(k): return C['eid'][k]
    slug = SLUG.get(m.get('lg'))
    if not slug: return None
    for d in (ts(m['utc']), ts(m['utc']) - dt.timedelta(days=1)):
        for eid, c in board(slug, d):
            if sim(c.get('home', ''), m['home']) >= .6 and sim(c.get('away', ''), m['away']) >= .6:
                C['eid'][k] = [slug, eid]; return C['eid'][k]
    return None
def lam(pH, pA, pO):
    n = np.arange(11); I = np.add.outer(n, n)
    def err(x):
        a, b = np.exp(x); M = np.outer(poisson.pmf(n, a), poisson.pmf(n, b))
        return (np.tril(M, -1).sum() - pH) ** 2 + (np.triu(M, 1).sum() - pA) ** 2 + (0 if pO is None else (M[I > 2.5].sum() - pO) ** 2)
    return [round(float(v), 3) for v in np.exp(minimize(err, [.3, .1], method='Nelder-Mead').x)]
D = json.load(open('data.json', encoding='utf-8'))
out = []
for m in (D.get('markets') or {}).get('football') or []:
    h = (ts(m['utc']) - now).total_seconds() / 3600
    if not (-3 <= h <= 30): continue
    k = f"football|{m['utc']}|{m['home']}|{m['away']}"
    w = {r['s']: r.get('ps') for r in m['mkts'] if r['m'] == '勝負'}
    ou = next((r.get('ps') for r in m['mkts'] if r['m'] == '大小' and r['s'] == '大' and r.get('line') == 2.5), None)
    if w.get('主勝') is None or w.get('客勝') is None: continue
    e = find(k, m)
    if not e: continue
    out.append({'k': k, 'utc': m['utc'], 'lg': m.get('lg'), 'home': m['home'], 'away': m['away'], 'sl': e[0], 'id': e[1], 'lam': lam(w['主勝'], w['客勝'], ou)})
C['eid'] = {k: v for k, v in C['eid'].items() if (now - ts(k.split('|')[1])).days <= 3}
C['sb'] = {k: v for k, v in C['sb'].items() if (now - ts(v['at'])).days <= 2}
json.dump(C, open(P, 'w', encoding='utf-8'), ensure_ascii=False)
D['fb_live'] = {'m': out, 'model': json.load(open('fb_live_model.json', encoding='utf-8'))}
json.dump(D, open('data.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('fb live', len(out))
