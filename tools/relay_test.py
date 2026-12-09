"""測試中轉站：AI 擂台模型（zly168 chat）同詞元流墟 Gemini 搜尋。唔會印出 key。"""
import os,json,requests,time
def chat(base,key,mdl):
    t=time.time()
    try:
        r=requests.post(base+'/v1/chat/completions',headers={'Authorization':'Bearer '+key},json={'model':mdl,'max_tokens':300,'messages':[{'role':'user','content':'只輸出 JSON：{"p3":[主勝,和,客勝]}，阿森納主場對富咸。'}]},timeout=120)
        j=r.json() if r.headers.get('content-type','').startswith('application/json') else {}
        txt=((j.get('choices') or [{}])[0].get('message') or {}).get('content') or str(j)[:150]
        print('CHAT',mdl,r.status_code,f'{time.time()-t:.0f}s',repr(txt[:120]),j.get('usage'))
    except Exception as e: print('CHAT',mdl,'ERR',repr(e)[:150])
def gem(base,key,mdl):
    t=time.time()
    try:
        r=requests.post(f'{base}/v1beta/models/{mdl}:generateContent',headers={'Authorization':'Bearer '+key,'x-goog-api-key':key},json={'contents':[{'role':'user','parts':[{'text':'用 Google 搜尋：Arsenal 最新傷兵消息，50 字內。'}]}],'tools':[{'google_search':{}}]},timeout=180)
        j=r.json() if r.headers.get('content-type','').startswith('application/json') else {}
        c=(j.get('candidates') or [{}])[0];gm=c.get('groundingMetadata') or {}
        txt=''.join(p.get('text','') for p in (c.get('content') or {}).get('parts',[]) if not p.get('thought'))
        print('GEM',mdl,r.status_code,f'{time.time()-t:.0f}s','grounding',len(gm.get('groundingChunks',[])),'usage',j.get('usageMetadata'),repr((txt or str(j))[:120]))
    except Exception as e: print('GEM',mdl,'ERR',repr(e)[:150])
k1=os.environ.get('RELAY_API_KEY');k2=os.environ.get('RELAY2_API_KEY')
if k1:
    for m in (os.environ.get('T_ARENA') or 'grok-4.7,claude-opus-5-5[次],deepseek-v4-pro').split(','): chat('https://sapi.zly168.cn',k1,m)
if k2:
    for m in (os.environ.get('T_GEM') or 'gemini-3.8-flash,gemini-4-hydrogen').split(','): gem('https://api.tiantoken.com',k2,m)
    for m in 'deepseek-v4-pro,qwen4-max,glm-5.4'.split(','): chat('https://api.tiantoken.com',k2,m)
else: print('RELAY2_API_KEY 未設定')
