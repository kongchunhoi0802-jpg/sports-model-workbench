"""首發測試（免費 ESPN）：開波前約 1 小時首發公佈後，同每隊最近 6 場聯賽首發比較，
搵出「主力冇上」（最近 6 場正選 4 場或以上、今場唔係正選）。記低之後，賽後睇精選入面
「買嗰邊缺 2 個或以上主力」嘅注係咪明顯差啲 —— 用嚟決定值唔值得俾錢買早一日知嘅傷兵資料。
結果：lineup.json（緩存＋記錄），data.json 嘅 track.lineup。"""
import json, os, re, difflib, unicodedata, datetime as dt, requests
from season import FBL
SLUG = {z: e for c, z, e, _ in FBL}
now = dt.datetime.now(dt.timezone.utc)
ts = lambda u: dt.datetime.fromisoformat(u.replace('Z', '+00:00'))
P = 'lineup.json'
C = json.load(open(P, encoding='utf-8')) if os.path.exists(P) else {}
for k in ('ev', 'sched', 'log', 'eid'): C.setdefault(k, {})
S = requests.Session(); S.headers.update({'User-Agent': 'Mozilla/5.0'}); BUD = [int(os.environ.get('LINEUP_BUDGET', 250))]
NLAST, NCORE, NMISS = 6, 4, 2
def gj(u):
    if BUD[0] <= 0: return None
    BUD[0] -= 1
    for _ in range(2):
        try:
            r = S.get(u, timeout=20)
            if r.status_code == 200: return r.json()
        except Exception: pass
    return None
def norm(t):
    t = unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'\b(fc|cf|afc|sc|ac|calcio|club|de|the)\b|[^a-z ]', '', t).strip()
sim = lambda a, b: difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()
API = 'https://site.api.espn.com/apis/site/v2/sports/soccer/'
def find(k, x):
    if k in C['eid']: return C['eid'][k]
    slug = SLUG.get(x['lg'])
    if not slug: return None
    for d in (ts(x['utc']), ts(x['utc']) - dt.timedelta(days=1)):
        j = gj(f"{API}{slug}/scoreboard?dates={d:%Y%m%d}&limit=200")
        if j is None: return None
        for e in j.get('events', []):
            c = {t['homeAway']: t['team']['displayName'] for t in e['competitions'][0]['competitors']}
            if sim(c.get('home', ''), x['home']) >= .6 and sim(c.get('away', ''), x['away']) >= .6:
                C['eid'][k] = [slug, e['id']]; return C['eid'][k]
    C['eid'][k] = None; return None
def starters(slug, eid):
    if eid in C['ev']: return C['ev'][eid]
    j = gj(f"{API}{slug}/summary?event={eid}")
    if not j: return None
    out = {}
    for r in j.get('rosters') or []:
        s = {p['athlete']['id']: p['athlete']['displayName'] for p in r.get('roster', []) if p.get('starter') and p.get('athlete')}
        if len(s) < 11: return None
        out[r.get('homeAway', '')] = {'tid': r['team']['id'], 's': s}
    if 'home' not in out or 'away' not in out: return None
    C['ev'][eid] = out; return out
def recent(slug, tid, before):
    key = f'{slug}|{tid}'; c = C['sched'].get(key)
    if not c or (now - ts(c['at'])).total_seconds() > 12 * 3600:
        j = gj(f"{API}{slug}/teams/{tid}/schedule")
        if j is None: return None
        c = {'at': now.isoformat(), 'ev': sorted([[e['id'], e['date']] for e in j.get('events', []) if any(cc.get('status', {}).get('type', {}).get('completed') for cc in e.get('competitions', []))], key=lambda z: z[1])}
        C['sched'][key] = c
    return [e for e in c['ev'] if e[1] < before][-NLAST:]
def core(slug, tid, before):
    L = recent(slug, tid, before)
    if L is None or len(L) < NCORE: return None
    cnt, nm = {}, {}
    for eid, _ in L:
        st = starters(slug, eid)
        if st is None: return None
        side = next((v for v in st.values() if v['tid'] == tid), None)
        if not side: continue
        for i, n in side['s'].items(): cnt[i] = cnt.get(i, 0) + 1; nm[i] = n
    return {i: nm[i] for i, c in cnt.items() if c >= NCORE}
def process(k, slug, eid, utc):
    st = starters(slug, eid)
    if not st: return False
    rec = {'at': now.isoformat()}
    for side, ab in (('home', 'h'), ('away', 'a')):
        cr = core(slug, st[side]['tid'], utc[:16])
        if cr is None: return False
        rec[ab] = {'core': len(cr), 'miss': [n for i, n in cr.items() if i not in st[side]['s']]}
    C['log'][k] = rec; return True
T = json.load(open('track.json')); D = json.load(open('data.json'))
# 1) 就快開波（首發已公佈）嘅場次
for m in (D.get('markets') or {}).get('football', []):
    k = f"football|{m['utc']}|{m['home']}|{m['away']}"; dtm = (ts(m['utc']) - now).total_seconds() / 60
    if m.get('espn') and k not in C['log'] and -150 < dtm < 80: process(k, *m['espn'], m['utc'])
# 2) 補返最近 14 日已完場嘅場次（賽後首發一樣查到），用嚟即刻有樣本
for k, x in sorted(T['matches'].items(), key=lambda kv: kv[1]['utc'], reverse=True):
    if BUD[0] <= 20: break
    if x['sp'] != 'football' or not x.get('res') or k in C['log'] or (now - ts(x['utc'])).days > 14: continue
    e = find(k, x)
    if e: process(k, e[0], e[1], x['utc'])
# 3) 評估：精選入面，買嗰邊缺 2 個或以上主力，結果係咪差啲
PK = ((D.get('track') or {}).get('pkday')) or {}
G = {'mine': [], 'ok': [], 'opp': []}
for d, L in PK.items():
    for z in L:
        if not z[0].startswith('football') or z[7] is None or z[0] not in C['log']: continue
        side = 'h' if z[2] in ('主勝', '主') else 'a' if z[2] in ('客勝', '客') else None
        if not side: continue
        lg = C['log'][z[0]]; my = len(lg[side]['miss']); op = len(lg['a' if side == 'h' else 'h']['miss'])
        G['mine' if my >= NMISS else 'ok'].append(z[7])
        if op >= NMISS: G['opp'].append(z[7])
st = lambda L: {'n': len(L), 'hit': round(sum(v > 0 for v in L) / len(L), 4), 'roi': round(sum(L) / len(L), 4)} if L else {'n': 0}
out = {k: st(v) for k, v in G.items()}
out['n_log'] = len(C['log']); out['rule'] = {'NLAST': NLAST, 'NCORE': NCORE, 'NMISS': NMISS}
out['decision'] = 'wait' if out['mine']['n'] < 30 else ('useful' if out['ok']['roi'] - out['mine']['roi'] >= .1 else 'not_useful')
out['log'] = {k: v for k, v in C['log'].items() if (now - ts(k.split('|')[1])).days <= 2}
C['ev'] = dict(list(C['ev'].items())[-3000:])
json.dump(C, open(P, 'w', encoding='utf-8'), ensure_ascii=False)
D.setdefault('track', {})['lineup'] = out
json.dump(D, open('data.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('lineup log', len(C['log']), 'budget left', BUD[0], {k: v for k, v in out.items() if k != 'log'})
