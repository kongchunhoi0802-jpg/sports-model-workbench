"""AI 賽前分析（可選）。設定任一環境變數即啟用：
PPLX_API_KEY（Perplexity，內建網上搜尋，推薦）/ OPENAI_API_KEY / GEMINI_API_KEY / DEEPSEEK_API_KEY。
DeepSeek 不能上網，只會根據本系統已收集的資料（ESPN 傷病、缺陣價值、多莊家賠率、模型勝率）分析。
可用 AI_MODEL 覆蓋預設模型，AI_HOURS 設定分析未來多少小時內的場次（預設 36），AI_MAX 每次最多分析場數（預設 12）。
足球只分析「優質賽事」（設 AI_ALL=1 則全部）；每場只分析一次並緩存於 ai_auto.json；結果寫回 data.json。"""
import os,json,re,datetime as dt,requests
NAMES_ZH={}
P=[('RELAY_API_KEY',os.environ.get('RELAY_BASE','https://sapi.zly168.cn'),'gemini-3.8-flash'),
   ('PPLX_API_KEY','https://api.perplexity.ai/chat/completions','sonar-pro'),
   ('OPENAI_API_KEY','https://api.openai.com/v1/chat/completions','gpt-4o-search-preview'),
   ('GEMINI_API_KEY','https://generativelanguage.googleapis.com/v1beta/openai/chat/completions','gemini-2.5-flash'),
   ('DEEPSEEK_API_KEY','https://api.deepseek.com/chat/completions','deepseek-v4-pro')]
NOSEARCH={'DEEPSEEK_API_KEY'}
prov=next(((k,u,m) for k,u,m in P if os.environ.get(k)),None)
D=json.load(open('data.json'));M=D['markets']
cache=json.load(open('ai_auto.json')) if os.path.exists('ai_auto.json') else {}
now=dt.datetime.now(dt.timezone.utc);H=float(os.environ.get('AI_HOURS',36));MAX=int(os.environ.get('AI_MAX',12))
def key(sp,m): return f"{sp}|{m['utc']}|{m['home']}|{m['away']}"
def ts(m): return dt.datetime.fromisoformat(m['utc'].replace('Z','+00:00'))
def pct(x): return 'NA' if x is None else f'{x*100:.1f}%'
def brief(sp,m):
    L=[f"賽事：{'NBA' if sp=='nba' else m.get('lg','')}　主隊 {m['home']} 對 客隊 {m['away']}，開賽 UTC {m['utc']}"]
    if sp=='nba': L.append(f"本地模型（已計缺陣調整）：主隊淨勝 {m['pred']['margin']:+.1f} 分，總分 {m['pred']['total']:.1f}")
    else: L.append(f"本地模型預期入球：主 {m['xg'][0]}　客 {m['xg'][1]}")
    for r in m['mkts']:
        if r.get('o'): L.append(f"- {r['m']} {r['s']} {'' if r['line'] is None else r['line']}：賠率 {r['o']}，莊家隱含 {pct(r.get('pm'))}，融合模型 {pct(r.get('ps'))}")
    if sp=='nba' and m.get('inj'):
        for side in('home','away'):
            x=[f"{i['n']}({i['st']})" for i in m['inj'].get(side,[]) if i['st'] in('Out','Doubtful','Questionable')]
            if x: L.append(f"ESPN 傷兵 {m[side]}：{'、'.join(x[:8])}")
    av=m.get('avail')
    if sp=='nba' and av:
        L.append(f"本地缺陣調整：模型讓分因傷病變動 {av['adj']:+.1f} 分（以主隊計）")
        for side in('home','away'):
            for x in av[side]['d']: L.append(f"- {m[side]} 輪換球員 {x['n']}：價值 {x['v']}，缺陣權重 {x['w']}")
    for b in (m.get('books') or [])[:8]:
        L.append(f"莊家 {b['b']}：" + '；'.join(f"{k} {v}" for k,v in b.items() if k!='b'))
    return '\n'.join(L)
SCHEMA_FB='"p3":[主勝,和,客勝]（三個 0-1 小數，總和 1）'
SCHEMA_NBA='"ml":[主勝,客勝]（兩個 0-1 小數，總和 1）'
def prompt(sp,m):
    ou=next((r['line'] for r in m['mkts'] if r['m']=='大小' and r.get('o')),None)
    intro=('你是審慎的體育數據分析員。你不能上網，只可以根據以下由系統提供的資料分析（ESPN 傷病報告、缺陣價值、多莊家賠率、模型勝率）。不要提及資料以外的新聞、球員近況或傷病；你的訓練資料可能過時，球員可能已轉會。用香港繁體中文。'
           if prov and prov[0] in NOSEARCH else f'你是審慎的體育數據分析員。今日係 {dt.datetime.now(dt.timezone(dt.timedelta(hours=8))):%Y-%m-%d}（香港時間）。請先用搜尋查最新嘅傷兵、停賽、已公佈或預計首發、換教練、輪換同近況，只採用今季、最近兩星期內嘅資料，再分析以下賽事。用香港繁體中文。')
    return f"""{intro}
{brief(sp,m)}

要求：
1. 只根據可查證的資料，不要編造球員或數據；資料互相矛盾時要指出。
2. 你的勝率應以融合模型和莊家隱含勝率為基礎，只在有具體理由時調整，通常不超過正負 5 個百分點。
3. 特別評估冷門一方（賠率 2.5 或以上的選項）：不要因為賠率低就偏向熱門；如果資料顯示冷門被低估（例如熱門有重要缺陣、盤口與模型分歧大），可以把冷門放入 lean。dog 欄填你對冷門的判斷。
4. 如果沒有明確優勢，lean 用空陣列。信心只可用「低」「低至中」「中」「中至高」「高」。
5. 只輸出一個 JSON 物件，不要其他文字：
{{"summary":"2-4 句重點（傷兵、狀態、與盤口的關係）",{SCHEMA_NBA if sp=='nba' else SCHEMA_FB},"ou":{{"line":{ou if ou is not None else 'null'},"over":大分機率}},"lean":[{{"m":"勝負|讓球|大小","s":"主勝|和|客勝|主|客|大|小","conf":"低"}}],"dog":{{"s":"冷門選項，例如 客勝","view":"值博|不值博|不確定","why":"一兩句理由"}},"risk":"一句主要風險","src":[{{"t":"來源名稱","u":"https://..."}}]}}"""
RELAY_MODELS=[x for x in (os.environ.get('RELAY_MODELS') or 'gemini-3.1-pro,gemini-3.5-flash,gemini-3.8-flash').split(',') if x]
USED={}
def _gem(mdl,text,search):
    body={'contents':[{'role':'user','parts':[{'text':text}]}],'generationConfig':{'temperature':0.2}}
    if search: body['tools']=[{'google_search':{}}]
    r=requests.post(f"{prov[1]}/v1beta/models/{mdl}:generateContent",headers={'Authorization':'Bearer '+os.environ['RELAY_API_KEY'],'Content-Type':'application/json'},json=body,timeout=240)
    if r.status_code in(429,500,502,503,504): raise ConnectionError(f'{mdl} {r.status_code}')
    r.raise_for_status();c=r.json()['candidates'][0]
    txt=''.join(p.get('text','') for p in c['content'].get('parts',[]) if not p.get('thought'))
    gm=c.get('groundingMetadata') or {}
    return txt,[x['web'] for x in gm.get('groundingChunks',[]) if x.get('web',{}).get('uri')]
def _try(fn):
    import time
    last=None
    for mdl in RELAY_MODELS:
        for t in range(2):
            try: return mdl,fn(mdl)
            except ConnectionError as e: last=str(e);time.sleep(5*(t+1))
            except (ValueError,KeyError,AttributeError,IndexError) as e: last=f'{mdl} bad output {e!r}'[:120];break
    raise RuntimeError('relay failed: '+str(last))
def espn_extra(sp,m):
    """ESPN 免費數據：已公佈首發（開波前約 1 小時）、陣型、ESPN 新聞標題。"""
    if sp!='football' or not m.get('espn'): return ''
    try:
        lg,eid=m['espn'];d=requests.get(f'https://site.api.espn.com/apis/site/v2/sports/soccer/{lg}/summary?event={eid}',timeout=20).json()
    except Exception: return ''
    L=[]
    for r in d.get('rosters') or []:
        st=[p['athlete']['displayName'] for p in r.get('roster',[]) if p.get('starter')]
        if len(st)>=11: L.append(f"ESPN 已公佈首發 {r['team']['displayName']}（{r.get('formation') or '陣型未知'}）：{'、'.join(st)}")
    for n in ((d.get('news') or {}).get('articles') or [])[:3]:
        if n.get('headline'): L.append('ESPN 新聞標題：'+n['headline'][:120])
    return '\n'.join(L)
def call_relay(sp,m):
    """中轉站 Gemini：第一步用短問題 Google 搜尋最新消息；第二步將消息連同系統數據做分析（輸出 JSON）。"""
    d=(dt.datetime.fromisoformat(m['utc'].replace('Z','+00:00'))+dt.timedelta(hours=8)).strftime('%Y-%m-%d')
    lg='NBA' if sp=='nba' else m.get('lg','')
    q=(f"用 Google 搜尋 {m['home']} vs {m['away']}（{lg}，{d} 香港時間）賽前最新消息。今日係 {(now+dt.timedelta(hours=8)):%Y-%m-%d}。"
       "列出：雙方傷兵同停賽、已公佈或預計首發、換教練或輪換、最近 5 場成績同狀態、其他重要新聞。只用最近兩星期內嘅資料，搵唔到就寫「搵唔到」。用香港繁體中文，200 字內，唔好估。")
    def s1(mdl):
        txt,ch=_gem(mdl,q,True)
        if not ch: raise ValueError('no search results')
        return txt,ch
    m1,(news,ch)=_try(s1)
    p=prompt(sp,m).replace('請先用搜尋查最新','以下附上剛剛用 Google 搜尋到的最新')
    ex=espn_extra(sp,m)
    if ex: p+='\n\n'+ex+'\n（如果首發已公佈，請比較同搜尋到嘅主力名單，指出邊個主力冇上，並據此調整。）'
    p+=f"\n\n剛剛用 Google 搜尋到的最新消息（只可以引用呢度同上面系統數據，唔好加其他）：\n{news[:2500]}\n\n只輸出 JSON。"
    def s2(mdl):
        txt,_=_gem(mdl,p,False);g=re.search(r'\{.*\}',txt,re.S);return json.loads(g.group(0))
    m2,v=_try(s2)
    v['src']=[{'t':(w.get('title') or 'Google 搜尋')[:40],'u':w['uri']} for w in ch[:4]]
    v['_lu']=bool(ex and '已公佈首發' in ex)
    v['_by']=f'{m2}（Google 搜尋）';USED[m2]=USED.get(m2,0)+2
    return v
def call(sp,m):
    if prov[0]=='RELAY_API_KEY':
        try: return call_relay(sp,m)
        except Exception as e:
            if not os.environ.get('DEEPSEEK_API_KEY'): raise
            print('AI relay fail, fallback DeepSeek',repr(e)[:150])
            return call_ds(sp,m)
    return call_ds(sp,m)
def call_ds(sp,m):
    global prov
    if prov[0]=='RELAY_API_KEY':
        old=prov;prov=('DEEPSEEK_API_KEY','https://api.deepseek.com/chat/completions','deepseek-v4-pro')
        try: v=call_inner(sp,m);v['_by']='deepseek-v4-pro（無上網，只用系統數據；中轉站暫時唔用得）';return v
        finally: prov=old
    return call_inner(sp,m)
def call_inner(sp,m):
    k,u,mdl=prov;mdl=os.environ.get('AI_MODEL') or mdl
    body={'model':mdl,'max_tokens':16000,'messages':[{'role':'system','content':'只輸出有效 JSON。'},{'role':'user','content':prompt(sp,m)}]}
    if 'search-preview' not in mdl: body['temperature']=0.2
    r=requests.post(u,headers={'Authorization':'Bearer '+os.environ[k],'Content-Type':'application/json'},json=body,timeout=300)
    r.raise_for_status();j=r.json();txt=j['choices'][0]['message']['content']
    txt=re.sub(r'<think>.*?</think>','',txt,flags=re.S);g=re.search(r'\{.*\}',txt,re.S)
    v=json.loads(g.group(0))
    cites=j.get('search_results') or [{'title':c,'url':c} for c in (j.get('citations') or [])]
    src=[s for s in (v.get('src') or []) if isinstance(s,dict) and str(s.get('u','')).startswith('http')]
    if cites:  # 以實際搜尋結果為準，避免模型自行生成網址
        real={c.get('url') for c in cites}
        src=[s for s in src if s['u'] in real] or [{'t':(c.get('title') or c.get('url'))[:40],'u':c.get('url')} for c in cites[:3]]
    if k in NOSEARCH:  # 不能上網：來源只列系統實際使用的數據
        src=[{'t':'ESPN 傷病報告','u':'https://www.espn.com/nba/injuries'} if sp=='nba' else {'t':'ESPN 賽程及賠率','u':'https://www.espn.com/soccer/schedule'},
             {'t':'football-data.co.uk 賠率','u':'https://www.football-data.co.uk/'} if sp!='nba' else {'t':'ESPN NBA 技術統計','u':'https://www.espn.com/nba/scoreboard'}]
    v['src']=src[:4];return v
def clean(sp,m,v):
    def norm(a,n):
        try:
            a=[max(0.0,float(x)) for x in a][:n];s=sum(a);return [round(x/s,3) for x in a] if len(a)==n and s>0 else None
        except Exception: return None
    out={'summary':str(v.get('summary',''))[:600],'risk':str(v.get('risk',''))[:200],'src':v.get('src',[]),
         'p3':norm(v.get('p3'),3) if sp!='nba' else None,'ml':norm(v.get('ml'),2) if sp=='nba' else None,'lean':[],'auto':True,
         'asof':dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).strftime('%Y-%m-%d %H:%M HKT'),'lu':v.get('_lu',False),'by':v.get('_by') or ((os.environ.get('AI_MODEL') or prov[2])+('（無上網，只用系統數據）' if prov[0] in NOSEARCH else ''))}
    dg=v.get('dog') if isinstance(v.get('dog'),dict) else {}
    if dg.get('view') in('值博','不值博','不確定'): out['dog']={'s':str(dg.get('s',''))[:12],'view':dg['view'],'why':str(dg.get('why',''))[:200]}
    ou=v.get('ou') or {}
    try: out['ou']={'line':float(ou['line']),'over':round(min(.95,max(.05,float(ou['over']))),3)}
    except Exception: out['ou']=None
    ok={(r['m'],r['s']) for r in m['mkts'] if r.get('o')}
    for l in v.get('lean') or []:
        if isinstance(l,dict) and (l.get('m'),l.get('s')) in ok: out['lean'].append({'m':l['m'],'s':l['s'],'conf':l.get('conf','低')})
    return out
n=0
# DeepSeek 省錢保護：餘額低於 AI_MIN_BAL（預設 ¥1）就停；繁忙時段（價錢雙倍）只分析 4 小時內開賽的場次
if prov and prov[0]=='DEEPSEEK_API_KEY':
    try:
        b=requests.get('https://api.deepseek.com/user/balance',headers={'Authorization':'Bearer '+os.environ[prov[0]]},timeout=20).json()
        bal=sum(float(x['total_balance']) for x in b['balance_infos'] if x['currency']=='CNY')
        print('DeepSeek balance CNY',bal)
        if bal<float(os.environ.get('AI_MIN_BAL') or 1): print('AI: DeepSeek 餘額不足，暫停');MAX=0
    except Exception as e: print('AI balance check fail',repr(e)[:120])
    if now.weekday()<5 and (1<=now.hour<4 or 6<=now.hour<10): H=min(H,4.0);print('AI: DeepSeek 繁忙時段，只分析 4 小時內場次')
DAY=(now+dt.timedelta(hours=8)).strftime('%Y-%m-%d');DCAP=int(os.environ.get('AI_DAILY',60));dn=sum(1 for v in cache.values() if isinstance(v,dict) and str(v.get('asof','')).startswith(DAY))
if prov and prov[0]=='RELAY_API_KEY':
    H=float(os.environ.get('AI_HOURS',12));MAX=min(MAX,max(0,DCAP-dn));print('AI relay: 今日已分析',dn,'上限',DCAP)
    # 開波前 1.3 小時內再分析（首發通常開波前 1 小時公佈；未有首發最多再試一次），只限仲有機會落注嘅場次
    for sp in('football','nba'):
        for m in M[sp]:
            k=key(sp,m);v=cache.get(k);hrs=(ts(m)-now).total_seconds()/3600
            if v and v.get('auto') and not v.get('lu') and v.get('lp',0)<2 and 0<hrs<=1.3 and any(r.get('o') and (r.get('ps') or 0)>=.5 and (r.get('ev') or -1)>-.01 for r in m['mkts']):
                cache[k+'|old']=v;cache.pop(k)
if prov:
    for sp in('football','nba'):
        for m in sorted(M[sp],key=lambda x:x['utc']):
            k=key(sp,m);hrs=(ts(m)-now).total_seconds()/3600
            if k in cache or not (0<hrs<=H) or not any(r.get('o') for r in m['mkts']) or n>=MAX: continue
            if sp=='football' and not os.environ.get('AI_ALL') and not ((m.get('q') or {}).get('good') or (m.get('q') or {}).get('dog') or any(r.get('o') and (r.get('ps') or 0)>=.5 and (r.get('ev') or -1)>-.01 for r in m['mkts'])): continue  # 足球只分析優質賽事或有冷門值博的場次，控制費用
            try:
                cache[k]=clean(sp,m,call(sp,m));n+=1;print('AI ok',k)
                if k+'|old' in cache: cache[k]['lp']=cache.pop(k+'|old').get('lp',0)+1
            except Exception as e:
                if k+'|old' in cache: cache[k]=cache.pop(k+'|old')
                print('AI fail',k,repr(e)[:200]);continue
    for k in [k for k in cache if k.endswith('|old')]:
        b=k[:-4]
        if b not in cache: cache[b]=cache[k]
        cache.pop(k)
    json.dump(cache,open('ai_auto.json','w'),ensure_ascii=False,indent=1)
else: print('AI: no API key set, skipped')
# attach views (manual first, else auto)
legs=[]
for sp in('football','nba'):
    for m in M[sp]:
        v=cache.get(key(sp,m))
        if not v: continue
        m['ai']=v
        for l in v.get('lean',[]):
            if l['conf'] in('中','中至高','高'):
                r=next((r for r in m['mkts'] if r['m']==l['m'] and r['s']==l['s'] and r.get('o')),None)
                if r and (ts(m)-now).total_seconds()>0:
                    p=(v.get('ml') if sp=='nba' else v.get('p3')) or []
                    ap={'主勝':p[0] if p else None,'客勝':p[-1] if p else None,'和':p[1] if len(p)==3 else None}.get(l['s'],r['ps'])
                    legs.append((ap or r['ps'],[m['home'],m['away'],l['m'],l['s']],ts(m)))
dogs=[]
for sp in('football','nba'):
    for m in M[sp]:
        v=m.get('ai')
        if not v or (ts(m)-now).total_seconds()<=0: continue
        for l in v.get('lean',[]):
            r=next((r for r in m['mkts'] if r['m']==l['m'] and r['s']==l['s'] and r.get('o')),None)
            if r and r['o']>=2.5 and l['conf'] in('低至中','中','中至高','高'): dogs.append((r.get('ev') or -1,[m['home'],m['away'],l['m'],l['s']]))
dogs.sort(key=lambda x:-x[0]);du=[];ds=set()
for e,l in dogs:
    if (l[0],l[1]) in ds: continue
    ds.add((l[0],l[1]));du.append(l)
legs.sort(key=lambda x:-x[0]);seen=set();uniq=[]
for p,l,t in legs:
    if (l[0],l[1]) in seen: continue
    seen.add((l[0],l[1]));uniq.append(l)
auto_p=[]
if len(uniq)>=2: auto_p.append({'name':'AI 精選 2 串','note':'由 AI 分析中信心「中」或以上、AI 勝率最高的兩項自動組成。仍是負期望值居多，只作參考。','legs':uniq[:2]})
if len(uniq)>=3: auto_p.append({'name':'AI 精選 3 串','note':'同上，取三項。關數越多，莊家水錢相乘越多。','legs':uniq[:3]})
if len(du)>=2: auto_p.append({'name':'AI 冷門 2 串','note':'由 AI 認為被低估、賠率 2.5 或以上的兩個冷門組成。命中率很低（兩關都中約一成或以下），波動極大，只作參考。','legs':du[:2]})
M['ai_parlays']=auto_p
M['ai_asof']=max([v['asof'] for v in cache.values()],default='')
M['ai_enabled']=bool(prov)
D['generated_at']=now.strftime('%Y-%m-%dT%H:%M:%SZ')
open('data.json','w').write(json.dumps(D,ensure_ascii=False).replace('NaN','null'))
print('AI views attached',sum(1 for sp in('football','nba') for m in M[sp] if 'ai' in m),'parlays',len(M['ai_parlays']))
