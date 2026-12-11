import json
"""測試中轉站：AI 擂台模型（zly168 chat）同詞元流墟 Gemini 搜尋。唔會印出 key。"""
import os,json,requests,time
def chat(base,key,mdl):
    t=time.time()
    try:
        r=requests.post(base+'/v1/chat/completions',headers={'Authorization':'Bearer '+key},json={'model':mdl,'max_tokens':int(os.environ.get('T_MAXTOK') or 300),'messages':[{'role':'user','content':'只輸出 JSON：{"p3":[主勝,和,客勝]}，阿森納主場對富咸。'}]},timeout=240)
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
k1=os.environ.get('RELAY_API_KEY');k2=os.environ.get('RELAY2_API_KEY');k3=os.environ.get('RELAY3_API_KEY');k4=os.environ.get('RELAY4_API_KEY')
TT=os.environ.get('T_TT')
if TT is not None:
    import re
    for nm,base,k in [('zly168','https://sapi.zly168.cn',k1),('tt-normal','https://api.tiantoken.com',k2),('tt-premium','https://api.tiantoken.com',k3),('tt4','https://api.tiantoken.com',k4),('zly4','https://sapi.zly168.cn',k4)]:
        if not k: continue
        try:
            ids=[x['id'] for x in requests.get(base+'/v1/models',headers={'Authorization':'Bearer '+k},timeout=60).json().get('data',[])]
            print('MODELS',nm,len(ids),ids)
        except Exception as e: print('MODELS',nm,'ERR',repr(e)[:120])
    for spec in [x for x in TT.split(',') if x]:
        nm,m=spec.split(':',1);base='https://sapi.zly168.cn' if nm=='zly168' else 'https://api.tiantoken.com';k={'zly168':k1,'tt-normal':k2,'tt-premium':k3,'tt4':k4,'zly4':k4}[nm]
        if k: chat(base,k,m)
    time.sleep(5)
    for nm,k in [('tt-normal',k2),('tt-premium',k3),('tt4',k4)]:
        if not k: continue
        try:
            j=requests.get('https://api.tiantoken.com/api/log/token',params={'key':k},headers={'Authorization':'Bearer '+k},timeout=60).json()
            print('LOGRAW',nm,{k:(v if k!='data' else None) for k,v in j.items()},type(j.get('data')).__name__,len(j.get('data') or []),json.dumps((j.get('data') or [{}])[0],ensure_ascii=False)[:600])
            for x in (j.get('data') or [])[:12]: print('LOG',nm,x.get('model_name'),'quota',x.get('quota'),'¥',round((x.get('quota') or 0)/500000,4),'in',x.get('prompt_tokens'),'out',x.get('completion_tokens'))
        except Exception as e: print('LOG',nm,'ERR',repr(e)[:120])
    raise SystemExit
if k1:
    for m in (os.environ.get('T_ARENA') or 'grok-4.7,claude-opus-5-5[次],deepseek-v4-pro').split(','): chat('https://sapi.zly168.cn',k1,m)
if k2:
    for m in (os.environ.get('T_GEM') or 'gemini-3.8-flash,gemini-4-hydrogen').split(','): gem('https://api.tiantoken.com',k2,m)
    for m in 'deepseek-v4-pro,qwen4-max,glm-5.4'.split(','): chat('https://api.tiantoken.com',k2,m)
else: print('RELAY2_API_KEY 未設定')
