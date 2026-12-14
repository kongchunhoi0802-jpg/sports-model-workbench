"""每日 AI 費用：讀 tiantoken 每次叫 AI 嘅扣費記錄（唔使叫 AI，唔收錢），按香港日期同 AI 加總，寫入 data.json 嘅 cost。唔會印出 key。"""
import os, json, requests, datetime as dt
f = 'cost.json'; C = json.load(open(f)) if os.path.exists(f) else {'seen': {}, 'days': {}}
HK = dt.timezone(dt.timedelta(hours=8))
# 主 AI 每次呼叫嘅用途（ai_analysis.py 記低完成時間），用時間對返扣費記錄：上網搵資料／AI 分析／試驗
try: USE = json.load(open('ai_use.json'))
except Exception: USE = []
TAKEN = set()
ARENA_M = ('deepseek', 'gpt-', 'grok', 'claude-sonnet', 'gemini-3.1-pro')
def kind(m, t):
    best = None
    for i, (tu, mu, stg) in enumerate(USE):
        if i in TAKEN or mu != m or abs(tu - t) > 45: continue
        if best is None or abs(tu - t) < abs(USE[best][0] - t): best = i
    if best is not None: TAKEN.add(best); return USE[best][2]
    if any(a in m for a in ARENA_M): return 'arena'
    return 'other'
for name in ('RELAY2', 'RELAY3', 'RELAY4'):
    k = os.environ.get(name + '_API_KEY')
    if not k: continue
    try:
        j = requests.get('https://api.tiantoken.com/api/log/token', params={'key': k}, headers={'Authorization': 'Bearer ' + k}, timeout=30).json()
        last = C['seen'].get(name, 0); mx = last
        for x in j.get('data') or []:
            i = x.get('id') or 0
            if i <= last: continue
            mx = max(mx, i)
            d = dt.datetime.fromtimestamp(x.get('created_at') or 0, HK).strftime('%Y-%m-%d')
            m = x.get('model_name') or '?'
            r = C['days'].setdefault(d, {}).setdefault(m, [0, 0.0])
            r[0] += 1; r[1] = round(r[1] + (x.get('quota') or 0) / 500000, 4)
            q = C.setdefault('split', {}).setdefault(d, {}).setdefault(kind(m, x.get('created_at') or 0), [0, 0.0])
            q[0] += 1; q[1] = round(q[1] + (x.get('quota') or 0) / 500000, 4)
        C['seen'][name] = mx
    except Exception as e: print('cost fail', name, repr(e)[:80])
C['days'] = dict(sorted(C['days'].items())[-60:]); C['split'] = dict(sorted(C.get('split', {}).items())[-60:])
json.dump(C, open(f, 'w'), ensure_ascii=False, indent=0)
try:
    D = json.load(open('data.json'))
    D['cost'] = {'asof': dt.datetime.now(HK).strftime('%Y-%m-%d %H:%M'), 'days': dict(sorted(C['days'].items())[-30:]), 'split': dict(sorted(C.get('split', {}).items())[-30:])}
    open('data.json', 'w').write(json.dumps(D, ensure_ascii=False).replace('NaN', 'null'))
except Exception as e: print('cost inject fail', repr(e)[:80])
print('cost days', {d: round(sum(v[1] for v in M.values()), 2) for d, M in list(C['days'].items())[-3:]})
