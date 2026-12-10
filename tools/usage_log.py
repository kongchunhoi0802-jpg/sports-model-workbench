"""每次更新記低中轉站累計用量（唔使叫 AI，唔收錢），用嚟計每日花費。"""
import os, json, requests, datetime as dt
f = 'usage.json'; L = json.load(open(f)) if os.path.exists(f) else []
now = dt.datetime.now(dt.timezone.utc)
if L and (now - dt.datetime.fromisoformat(L[-1]['t'])).total_seconds() < 3000: raise SystemExit
row = {'t': now.isoformat(timespec='minutes')}
for name, base in [('RELAY2', 'https://api.tiantoken.com'), ('RELAY3', 'https://api.tiantoken.com'), ('RELAY', 'https://sapi.zly168.cn')]:
    k = os.environ.get(name + '_API_KEY')
    if not k: continue
    try: row[name] = requests.get(base + '/api/usage/token', headers={'Authorization': 'Bearer ' + k}, timeout=20).json()['data']['total_used'] / 500000
    except Exception as e: print('usage fail', name, repr(e)[:80])
L = (L + [row])[-400:]; json.dump(L, open(f, 'w'), indent=0)
print('usage', row)
