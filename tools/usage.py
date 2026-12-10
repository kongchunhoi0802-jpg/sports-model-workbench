import os, requests, datetime as dt
d0 = dt.date.today()
for name, base in [('RELAY2', 'https://api.tiantoken.com'), ('RELAY3', 'https://api.tiantoken.com'), ('RELAY', 'https://sapi.zly168.cn')]:
    k = os.environ.get(name + '_API_KEY')
    if not k: continue
    H = {'Authorization': 'Bearer ' + k}
    for path in ['/api/usage/token', '/v1/dashboard/billing/subscription']:
        try: r = requests.get(base + path, headers=H, timeout=30); print(name, path, r.status_code, r.text[:400])
        except Exception as e: print(name, path, 'ERR', repr(e)[:100])
    for i in range(4, -1, -1):
        a = d0 - dt.timedelta(days=i); b = a + dt.timedelta(days=1)
        try: r = requests.get(f'{base}/v1/dashboard/billing/usage?start_date={a}&end_date={b}', headers=H, timeout=30); print(name, a, r.status_code, r.text[:200])
        except Exception as e: print(name, a, 'ERR', repr(e)[:100])
