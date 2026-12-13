"""賽後檢討：已完場、有推介（勝率 50%+ 而且期望值正數）嘅場次，
用 ESPN 技術統計（射門、射正、角球、紅牌、入球時間／NBA 命中率）分析點解贏或者輸，
再（有 key 就）叫 AI 寫兩三句總結。結果緩存喺 review.json，寫入 data.json 嘅 track.reviews。"""
import json, os, re, difflib, unicodedata, datetime as dt, requests
from season import FBL
SLUG = {z: e for c, z, e, _ in FBL}
now = dt.datetime.now(dt.timezone.utc)
ts = lambda u: dt.datetime.fromisoformat(u.replace('Z', '+00:00'))
T = json.load(open('track.json')); D = json.load(open('data.json'))
R = json.load(open('review.json')) if os.path.exists('review.json') else {}
S = requests.Session(); S.headers.update({'User-Agent': 'Mozilla/5.0'})
def gj(u):
    for _ in range(2):
        try:
            r = S.get(u, timeout=25)
            if r.status_code == 200: return r.json()
        except Exception: pass
    return None
def norm(t):
    t = unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'\b(fc|cf|afc|sc|ac|calcio|club|de|the)\b|[^a-z ]', '', t).strip()
def sim(a, b): return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()
def base(sp, slug): return 'basketball/nba' if sp == 'nba' else f'soccer/{slug}'
def find(x):
    if x.get('eid'): return x['eid']
    slug = 'nba' if x['sp'] == 'nba' else SLUG.get(x['lg'])
    if not slug: return None
    d0 = ts(x['utc'])
    for d in (d0, d0 - dt.timedelta(days=1)):
        j = gj(f"https://site.api.espn.com/apis/site/v2/sports/{base(x['sp'], slug)}/scoreboard?dates={d:%Y%m%d}&limit=200") or {}
        for e in j.get('events', []):
            c = {t['homeAway']: t['team']['displayName'] for t in e['competitions'][0]['competitors']}
            if sim(c.get('home', ''), x['home']) >= .6 and sim(c.get('away', ''), x['away']) >= .6: return [slug, e['id']]
    return None
def stats(x, eid):
    j = gj(f"https://site.api.espn.com/apis/site/v2/sports/{base(x['sp'], eid[0])}/summary?event={eid[1]}")
    if not j: return None
    tm = {}
    hid = next((c['team']['id'] for c in j['header']['competitions'][0]['competitors'] if c['homeAway'] == 'home'), None)
    for t in j.get('boxscore', {}).get('teams', []):
        side = 'h' if t['team']['id'] == hid else 'a'
        tm[side] = {s['name']: s['displayValue'] for s in t.get('statistics', [])}
    if 'h' not in tm or 'a' not in tm: return None
    ev = []
    for k in j.get('keyEvents', []) or []:
        ty = (k.get('type') or {}).get('text', '')
        if any(w in ty for w in ('Goal', 'Penalty - Scored', 'Own Goal', 'Red Card')):
            ev.append([(k.get('clock') or {}).get('displayValue', ''), ty, (k.get('text') or '')[:110]])
    return {'t': tm, 'ev': ev[:14]}
def num(v):
    try: return float(str(v).split('-')[0])
    except Exception: return None
def fb_view(r, st, res):
    h, a = st['t']['h'], st['t']['a']; g = res[0] + res[1]
    sh = (num(h.get('totalShots')) or 0) + (num(a.get('totalShots')) or 0)
    so = (num(h.get('shotsOnTarget')) or 0) + (num(a.get('shotsOnTarget')) or 0)
    sv = (num(h.get('saves')) or 0) + (num(a.get('saves')) or 0)
    red = [e for e in st['ev'] if 'Red' in e[1]]
    win = (r.get('pnl') or 0) > 0; tag, why = '正常波動', ''
    if r['m'] == '大小':
        big = r['s'] == '大'
        if win: tag, why = ('中得穩陣', f'兩隊合共射正 {so:.0f} 次，入咗 {g} 球，同模型估計一致。') if (so >= 9) == big else ('中得有啲運氣', f'兩隊合共只射正 {so:.0f} 次，但入咗 {g} 球。')
        elif big:
            if so >= 10 or sh >= 28: tag, why = '運氣', f'兩隊合共射門 {sh:.0f} 次、射正 {so:.0f} 次，兩個門將救咗 {sv:.0f} 球，機會唔少，只係射唔入。呢類輸法多數係運氣，模型方向冇錯。'
            elif so <= 6: tag, why = '模型估錯', f'兩隊合共只射正 {so:.0f} 次，比賽比預期悶，模型高估咗入球。'
            else: tag, why = '正常波動', f'兩隊合共射正 {so:.0f} 次，屬於普通水平，入唔夠 {r["line"]} 球係模型本身估咗會有嘅輸面。'
        else:
            if so <= 7: tag, why = '運氣', f'兩隊合共只射正 {so:.0f} 次，但入咗 {g} 球，入波效率異常地高。'
            elif so >= 11: tag, why = '模型估錯', f'兩隊合共射正 {so:.0f} 次，比賽好開放，模型低估咗入球。'
            else: tag, why = '正常波動', f'兩隊合共射正 {so:.0f} 次，入咗 {g} 球，屬於正常波動。'
    else:
        me, op = (h, a) if r['s'].startswith('主') else (a, h)
        ms, os_ = num(me.get('shotsOnTarget')) or 0, num(op.get('shotsOnTarget')) or 0
        if win: tag, why = ('中得穩陣', f'射正 {ms:.0f} 比 {os_:.0f}，表現佔優。') if ms >= os_ else ('中得有啲運氣', f'射正 {ms:.0f} 比 {os_:.0f}，對手其實唔差。')
        elif r['s'] == '和': tag, why = '正常波動', f'射正 {num(h.get("shotsOnTarget")) or 0:.0f} 比 {num(a.get("shotsOnTarget")) or 0:.0f}。打和本身就難估。'
        elif ms >= os_ + 3: tag, why = '運氣', f'射正 {ms:.0f} 比 {os_:.0f}，表現明顯佔優但冇贏到，屬於運氣唔好。'
        elif os_ >= ms + 3 and (r.get('ps') or 0) < .42: tag, why = '正常波動', f'射正 {ms:.0f} 比 {os_:.0f}，對手表現好啲；不過呢注本身係冷門，模型都估輸面大過贏面，輸係預咗會有嘅結果。'
        elif os_ >= ms + 3: tag, why = '模型估錯', f'射正 {ms:.0f} 比 {os_:.0f}，對手表現好啲，模型高估咗呢邊。'
        else: tag, why = '正常波動', f'射正 {ms:.0f} 比 {os_:.0f}，雙方表現接近，細節決定勝負。'
    if red: why += f'另外有紅牌（{red[0][0]}），打亂咗比賽。'
    if not win: why += f'模型估呢注有 {r["ps"]*100:.0f}% 會中，即係本身都有 {(1-r["ps"])*100:.0f}% 機會輸；單場輸唔代表模型壞，要睇長期。'
    return tag, why
def nba_view(r, st, res):
    h, a = st['t']['h'], st['t']['a']; win = (r.get('pnl') or 0) > 0
    def pct(t, k):
        v = t.get(k);  # e.g. '45.1'
        try: return float(v)
        except Exception: return None
    h3, a3 = pct(h, 'threePointFieldGoalPct'), pct(a, 'threePointFieldGoalPct')
    hf, af = pct(h, 'fieldGoalPct'), pct(a, 'fieldGoalPct')
    s = f'命中率 主 {hf}% / 客 {af}%，三分 主 {h3}% / 客 {a3}%。'
    if win: return '中咗', s
    hot = [n for n, v in (('主隊', h3), ('客隊', a3)) if v and (v >= 42 or v <= 28)]
    if hot: return '運氣', s + f'{"、".join(hot)}三分手風異常（高過 42% 或低過 28%），呢類輸法多數係手風，唔係模型錯。'
    return '正常波動', s + f'模型估呢注有 {r["ps"]*100:.0f}% 會中，單場輸屬於正常波動。'
KEY = os.environ.get('RELAY2_API_KEY'); BASE = (os.environ.get('RELAY2_BASE') or 'https://api.tiantoken.com').rstrip('/')
DAY = (now + dt.timedelta(hours=8)).strftime('%Y-%m-%d'); CAP = int(os.environ.get('REVIEW_DAILY', 20))
used = sum(1 for v in R.values() if v.get('ai_day') == DAY)
def ai(x, picks, st):
    global used
    if not KEY or used >= CAP: return None
    L = [f"{x['lg']}：{x['home']} {x['res'][0]}-{x['res'][1]} {x['away']}"]
    for p in picks: L.append(f"賽前推介 {p['m']} {p['s']} {'' if p['line'] is None else p['line']} @{p['o']}，模型估中機會 {p['ps']*100:.0f}%，結果：{'贏' if p['pnl']>0 else '輸' if p['pnl']<0 else '走盤'}；系統判斷：{p['tag']}（{p['why']}）")
    L.append('技術統計（主 / 客）：' + '；'.join(f"{k} {st['t']['h'].get(k)} / {st['t']['a'].get(k)}" for k in ('totalShots', 'shotsOnTarget', 'wonCorners', 'possessionPct', 'saves', 'fieldGoalPct', 'threePointFieldGoalPct', 'totalRebounds', 'turnovers') if k in st['t']['h']))
    for e in st['ev']: L.append(f"{e[0]} {e[1]}：{e[2]}")
    p = ('你係審慎嘅體育分析員。以下係一場已完場比賽同賽前推介。用香港繁體中文廣東話口語，根據資料解釋推介點解贏／輸，'
         '分清楚係運氣（例如射正多但入唔到、手風、紅牌、傷退）定係賽前判斷有問題。唔好編造資料以外嘅事。只輸出 JSON：'
         '{"why":"2-3 句原因","lesson":"一句下次要留意乜（冇就寫「呢場唔使改」）"}\n\n' + '\n'.join(L))
    for mdl in [os.environ.get('REVIEW_MODEL') or 'gemini-3.8-flash', 'gemini-2.5-flash', 'deepseek-v4-flash']:
        try:
            r = requests.post(BASE + '/v1/chat/completions', headers={'Authorization': 'Bearer ' + KEY},
                              json={'model': mdl, 'temperature': .2, 'max_tokens': 4000,
                                    'messages': [{'role': 'user', 'content': p}]}, timeout=120)
            r.raise_for_status(); t = r.json()['choices'][0]['message']['content'] or ''
            g = re.search(r'\{.*\}', re.sub(r'<think>.*?</think>', '', t, flags=re.S), re.S); v = json.loads(g.group(0)); used += 1
            return {'why': str(v.get('why', ''))[:400], 'lesson': str(v.get('lesson', ''))[:160], 'mdl': mdl}
        except Exception as e:
            print('review ai fail', mdl, repr(e)[:150])
    return None
n = 0
for k, x in T['matches'].items():
    if not x.get('res') or (k in R and R[k].get('v') == 2 and (R[k].get('ai') or not any(p.get('rec') for p in R[k]['picks']) or R[k].get('ait', 0) >= 3)) or ts(x['utc']) < now - dt.timedelta(days=4): continue
    # 所有盤口都檢討（網站只顯示用戶買咗嘅）；rec=1 係模型當時嘅推介
    picks = [dict(m=r['m'], s=r['s'], line=r['line'], o=r['o'], ps=r.get('ps') or 0, pnl=r.get('pnl'),
                  rec=int((r.get('ps') or 0) >= .5 and max(r.get('ev') or -1, r.get('evb') or -1) > (-.01 if 'evb' in r else -.03)))
             for r in x['mkts'] if r.get('pnl') is not None and r.get('o')]
    if not picks: continue
    old = R.get(k) or {}
    eid = find(x); st = stats(x, eid) if eid else None
    if not st: print('review: no stats', k); continue
    for p in picks: p['tag'], p['why'] = (nba_view if x['sp'] == 'nba' else fb_view)(p, st, x['res'])
    R[k] = {'sp': x['sp'], 'utc': x['utc'], 'lg': x['lg'], 'home': x['home'], 'away': x['away'], 'res': x['res'], 'picks': picks,
            'st': {s: {kk: st['t'][s].get(kk) for kk in ('totalShots', 'shotsOnTarget', 'wonCorners', 'possessionPct', 'saves', 'redCards', 'fieldGoalPct', 'threePointFieldGoalPct', 'totalRebounds', 'turnovers') if kk in st['t'][s]} for s in ('h', 'a')},
            'ev': st['ev'], 'v': 2, 'ai': old.get('ai') or (ai(x, [p for p in picks if p['rec']], st) if any(p['rec'] for p in picks) else None)}
    if not R[k]['ai'] and any(p['rec'] for p in picks): R[k]['ait'] = old.get('ait', 0) + 1
    if R[k]['ai'] and not old.get('ai'): R[k]['ai_day'] = DAY
    elif old.get('ai_day'): R[k]['ai_day'] = old['ai_day']
    n += 1
R = {k: v for k, v in R.items() if ts(v['utc']) > now - dt.timedelta(days=14)}
json.dump(R, open('review.json', 'w'), ensure_ascii=False, indent=1)
D.setdefault('track', {}).pop('reviews', None)
open('reviews.json', 'w').write(json.dumps(sorted(({'k': k, **v} for k, v in R.items() if ts(v['utc']) > now - dt.timedelta(days=7)), key=lambda v: v['utc'], reverse=True), ensure_ascii=False))
open('data.json', 'w').write(json.dumps(D, ensure_ascii=False).replace('NaN', 'null'))
print('review new', n, 'total', len(R), 'ai today', used)
