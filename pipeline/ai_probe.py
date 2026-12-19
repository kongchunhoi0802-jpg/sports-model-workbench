"""一次性測試：中轉站邊啲 AI 識上網搜尋（唔會改任何設定），結果只印喺 log。"""
import os, time, json, requests
Q = ("Use Google search. Latest team news for Southampton vs Blackburn Rovers (EFL Championship, 19 December 2026): "
     "injuries, suspensions, expected line-ups, manager news. List each fact with [publish date | site]. 150 words.")
BASE = 'https://api.tiantoken.com'
GEM = ['gemini-3.8-flash', 'gemini-3.7-flash', 'gemini-3.6-flash', 'gemini-3.5-flash-lite', 'gemini-4-hydrogen', 'gemini-4-neon', 'gemini-4-carbon', 'gemini-3.5-flash']
OAI = ['gpt-6-luna', 'gpt-6-sol', 'gpt-6-astra', 'gpt-5.4-mini', 'deepseek-v4-pro', 'deepseek-v4.1-flash-1214', 'qwen3.8-max', 'glm-5.4', 'kimi-k3', 'MiniMax-M4']
def gem(k, m):
    body = {'contents': [{'role': 'user', 'parts': [{'text': Q}]}], 'tools': [{'google_search': {}}], 'generationConfig': {'temperature': 0.2}}
    kv = os.environ[k]; t = time.time()
    r = requests.post(f'{BASE}/v1beta/models/{m}:generateContent', headers={'Authorization': 'Bearer ' + kv, 'x-goog-api-key': kv}, json=body, timeout=180)
    if r.status_code != 200: return f'HTTP {r.status_code} {r.text[:90]}'
    j = r.json(); c = j['candidates'][0]; g = c.get('groundingMetadata') or {}
    n = len([x for x in g.get('groundingChunks', []) if x.get('web')]); u = j.get('usageMetadata') or {}
    txt = ''.join(p.get('text', '') for p in c['content'].get('parts', []) if not p.get('thought'))
    return f"搜尋來源 {n}｜{time.time()-t:.0f}s｜in {u.get('promptTokenCount')} out {(u.get('candidatesTokenCount') or 0)+(u.get('thoughtsTokenCount') or 0)}｜{txt[:160]!r}"
def oai(k, m):
    kv = os.environ[k]; t = time.time()
    body = {'model': m, 'messages': [{'role': 'user', 'content': Q}], 'web_search_options': {}}
    r = requests.post(f'{BASE}/v1/chat/completions', headers={'Authorization': 'Bearer ' + kv}, json=body, timeout=180)
    if r.status_code == 400:
        body.pop('web_search_options'); r = requests.post(f'{BASE}/v1/chat/completions', headers={'Authorization': 'Bearer ' + kv}, json=body, timeout=180); nw = '（唔支援搜尋參數）'
    else: nw = ''
    if r.status_code != 200: return f'HTTP {r.status_code} {r.text[:90]}'
    j = r.json(); msg = j['choices'][0]['message']; an = [a for a in (msg.get('annotations') or []) if a.get('type') == 'url_citation']
    u = j.get('usage') or {}
    return f"搜尋來源 {len(an)}{nw}｜{time.time()-t:.0f}s｜in {u.get('prompt_tokens')} out {u.get('completion_tokens')}｜{(msg.get('content') or '')[:160]!r}"
for k in ('RELAY2_API_KEY', 'RELAY3_API_KEY', 'RELAY4_API_KEY'):
    if not os.environ.get(k): print(k, '冇設定'); continue
    for m in GEM + OAI:
        try: res = (gem if m.startswith('gemini') else oai)(k, m)
        except Exception as e: res = 'ERR ' + repr(e)[:100]
        print(f'PROBE {k[:6]} {m}: {res}', flush=True)
