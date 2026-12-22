"""AI 賽前分析（可選）。設定任一環境變數即啟用：
PPLX_API_KEY（Perplexity，內建網上搜尋，推薦）/ OPENAI_API_KEY / GEMINI_API_KEY / DEEPSEEK_API_KEY。
DeepSeek 不能上網，只會根據本系統已收集的資料（ESPN 傷病、缺陣價值、多莊家賠率、模型勝率）分析。
可用 AI_MODEL 覆蓋預設模型，AI_HOURS 設定分析未來多少小時內的場次（預設 36），AI_MAX 每次最多分析場數（預設 12）。
足球只分析「優質賽事」（設 AI_ALL=1 則全部）；每場只分析一次並緩存於 ai_auto.json；結果寫回 data.json。"""
import os,json,re,time,datetime as dt,requests
from concurrent.futures import ThreadPoolExecutor
_T0=float(os.environ.get('START') or time.time())
def _late(): return time.time()-_T0>float(os.environ.get('AI_BUDGET_MIN',24))*60  # GitHub 限時 40 分鐘，留時間儲存；做唔完嘅下次更新再做
NAMES_ZH={}
# 中轉站（按次序試）：RELAY2 = 詞元流墟（按 token 收費，平啲）；RELAY = zly168（按次收費）
RELAYS=[(k,b.rstrip('/'),[x for x in ms.split(',') if x]) for k,b,ms in [
    ('RELAY2_API_KEY',os.environ.get('RELAY2_BASE') or 'https://api.tiantoken.com',os.environ.get('RELAY2_MODELS') or 'gemini-3.8-flash,gemini-3.5-flash-lite,gemini-4-hydrogen'),
    ('RELAY3_API_KEY',os.environ.get('RELAY2_BASE') or 'https://api.tiantoken.com',os.environ.get('RELAY3_MODELS') or 'gemini-3.8-flash'),  # 詞元流墟「優質」令牌（官方 Gemini，2.4x）做後備
    ('RELAY_API_KEY',os.environ.get('RELAY_BASE') or 'https://sapi.zly168.cn',os.environ.get('RELAY_MODELS') or 'gemini-3.1-pro,gemini-3.5-flash,gemini-3.8-flash')] if os.environ.get(k) and (k!='RELAY_API_KEY' or os.environ.get('USE_ZLY'))]  # 全部用詞元流墟；zly168 只喺設定 USE_ZLY 先用
if RELAYS: os.environ.setdefault('RELAY_ANY','1')
P=[('RELAY_ANY','relay','gemini'),
   ('PPLX_API_KEY','https://api.perplexity.ai/chat/completions','sonar-pro'),
   ('OPENAI_API_KEY','https://api.openai.com/v1/chat/completions','gpt-4o-search-preview'),
   ('GEMINI_API_KEY','https://generativelanguage.googleapis.com/v1beta/openai/chat/completions','gemini-2.5-flash'),
   ('DEEPSEEK_API_KEY','https://api.deepseek.com/chat/completions','deepseek-v4-pro')]
NOSEARCH={'DEEPSEEK_API_KEY','RELAY2_API_KEY'}  # RELAY2 只喺後備（唔上網 deepseek）時用作 prov
prov=next(((k,u,m) for k,u,m in P if os.environ.get(k)),None)
D=json.load(open('data.json'));M=D['markets']
cache=json.load(open('ai_auto.json')) if os.path.exists('ai_auto.json') else {}
HL=dict(ok=0,fail=0,at=0,af=0,fm='',am='',nobal=0)  # 今次更新 AI 成功／失敗次數，用嚟做失靈提示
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
    try:
        LR=json.load(open('learn.json'))
        cs=[f"{k.split('|')[1]} 實盤 {v['n']} 注、回報 {v['roi']*100:+.1f}%{'（已收緊推介）' if v['rule']=='raise' else '（已暫停推介）' if v['rule']=='block' else ''}" for k,v in LR['cats'].items() if k.count('|')==1 and k.startswith(sp+'|') and v['n']>=10]
        if cs: L.append('本系統過往實盤（模型推介）：'+'；'.join(cs))
        ls=[x['txt'] for x in LR.get('lessons',[]) if x['sp']==sp][:4]
        if ls: L.append('過往賽後檢討教訓（請參考，避免重犯）：'+' / '.join(ls))
    except Exception: pass
    try:
        NT=[n['text'] for n in json.load(open('learner.json')).get('notes',[]) if n.get('st')=='ok' and n.get('sp') in (None,sp)][:5]
        if NT: L.append('學習員筆記（由過往結果整理嘅規律，請參考）：'+' / '.join(NT))
        TP=(json.load(open('learner.json')).get('ai_tips') or {}).get('tips') or []
        if TP: L.append('學習員畀你嘅提示（根據你哋之前否決／發現啱定錯整理）：'+' / '.join(TP))
    except Exception: pass
    gap=[f"{r['m']} {r['s']} {'' if r['line'] is None else r['line']}：模型 {pct(r.get('ps'))} vs 市場 {pct(r.get('pm'))}" for r in m['mkts'] if r.get('o') and r.get('ps') is not None and r.get('pm') is not None and r['ps']-r['pm']>=.04]
    if gap: L.append('【模型比市場睇好得多嘅選項（最需要你查證點解市場唔同意）】'+'；'.join(gap[:4]))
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
1. 只根據可查證的資料，不要編造球員或數據。資料互相矛盾（例如同一個球員又話傷缺、又喺預計首發）要寫入 conflict。如果完全搵唔到最近兩星期內、有日期嘅資料，nd 設為 true（資料不足），系統唔會計你呢場嘅概率同否決。
2. 你的勝率應以融合模型和莊家隱含勝率為基礎，只在有具體理由時調整，通常不超過正負 5 個百分點。
3. 特別評估冷門一方（賠率 2.5 或以上的選項）：不要因為賠率低就偏向熱門；如果資料顯示冷門被低估（例如熱門有重要缺陣、盤口與模型分歧大），可以把冷門放入 lean。dog 欄填你對冷門的判斷。
4. 如果沒有明確優勢，lean 用空陣列。信心只可用「低」「低至中」「中」「中至高」「高」。
5. 【最重要嘅任務：搵模型漏咗嘅事實】模型只識用過往入球／得分、賠率同 ESPN 傷兵表，唔知道：主力確定缺陣或停賽、正式首發嘅大輪換（例如歐戰／盃賽前休息主力）、換教練、已保級／已降班／冇嘢爭、球場或天氣、背靠背作賽等。請列出你搵到、而模型可能未計嘅具體事實（要有來源，冇就留空陣列），唔好寫一般性嘅「狀態」「士氣」「主場氣氛」。每條事實要寫 date（新聞發布日期 YYYY-MM-DD，搵唔到就寫「不明」）同 src（網站名）；冇日期或者超過 14 日嘅事實，系統唔會用嚟否決。每條事實要喺 range 寫影響範圍：足球寫預期入球（例如「主 -0.1 至 -0.3 球」），NBA 寫分差（例如「主 -2 至 -4 分」）；唔肯定就寫闊啲嘅範圍，唔好扮精確。另外每條事實都要喺 tot 寫對【兩隊合計總入球（NBA 係總分）】嘅影響 [最低,最高]，正數＝總數會多啲（偏大），負數＝總數會少啲（偏細）：前鋒缺陣通常係負數，後衛或門將缺陣通常係正數，因為對手會入多啲；影響唔到總數就寫 [0,0]。
6. 【否決】如果某個「模型比市場睇好得多」嘅選項，市場唔同意嘅原因可以用上面嘅具體事實解釋（即係模型漏咗嘢），就放入 veto。冇具體事實就唔好否決；唔好因為近況或者感覺而否決。
7. 只輸出一個 JSON 物件，不要其他文字：
{{"summary":"2-4 句重點（傷兵、狀態、與盤口的關係）",{SCHEMA_NBA if sp=='nba' else SCHEMA_FB},"ou":{{"line":{ou if ou is not None else 'null'},"over":大分機率}},"ou_why":"1-2 句，只講總入球／總分點解偏大或者偏細（攻防缺陣、節奏、近期入球失球），唔好講邊隊贏","lean":[{{"m":"勝負|讓球|大小","s":"主勝|和|客勝|主|客|大|小","conf":"低"}}],"dog":{{"s":"冷門選項，例如 客勝","view":"值博|不值博|不確定","why":"一兩句理由"}},"risk":"一句主要風險","flags":[{{"fact":"具體事實（邊個、點解、幾時公佈）","side":"主|客|兩隊","impact":"小|中|大","range":"影響範圍，例如 主 -0.1 至 -0.3 球","tot":[對總數影響最低,最高],"src":"網站名","date":"YYYY-MM-DD 或 不明"}}],"veto":[{{"m":"勝負|讓球|大小","s":"選項","why":"用邊條事實解釋市場點解唔同意模型"}}],"src":[{{"t":"來源名稱","u":"https://..."}}]}}"""
USED={}
USE=[]  # 每次叫主 AI：[完成時間, 模型, 用途]，費用記錄用嚟分「上網搵資料／AI 分析」
def _gem(rl,mdl,text,search,stage=None):
    body={'contents':[{'role':'user','parts':[{'text':text}]}],'generationConfig':{'temperature':0.2}}
    if search: body['tools']=[{'google_search':{}}]
    kv=os.environ[rl[0]]
    r=requests.post(f"{rl[1]}/v1beta/models/{mdl}:generateContent",headers={'Authorization':'Bearer '+kv,'x-goog-api-key':kv,'Content-Type':'application/json'},json=body,timeout=240)
    if r.status_code in(429,500,502,503,504): raise ConnectionError(f'{mdl} {r.status_code}')
    r.raise_for_status();j=r.json();c=j['candidates'][0]
    txt=''.join(p.get('text','') for p in c['content'].get('parts',[]) if not p.get('thought'))
    gm=c.get('groundingMetadata') or {}
    u=j.get('usageMetadata') or {};TOK[0]+=u.get('promptTokenCount',0);TOK[1]+=u.get('candidatesTokenCount',0)+u.get('thoughtsTokenCount',0)
    USE.append([round(time.time(),1),mdl,stage or ('search' if search else 'ana')])
    return txt,[x['web'] for x in gm.get('groundingChunks',[]) if x.get('web',{}).get('uri')]
TOK=[0,0]
def _try(fn):
    import time
    last=None
    for rl in RELAYS:
        for mdl in rl[2]:
            for t in range(2):
                try: return (('詞元流墟 ' if rl[0]=='RELAY2_API_KEY' else '詞元流墟（優質）' if rl[0]=='RELAY3_API_KEY' else '')+mdl),fn(rl,mdl)
                except ConnectionError as e: last=str(e);time.sleep(5*(t+1))
                except requests.HTTPError as e: last=f'{mdl} {e.response.status_code}';break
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
       "列出：雙方傷兵同停賽、已公佈或預計首發、換教練或輪換、最近 5 場成績同狀態、其他重要新聞。只用最近兩星期內嘅資料，搵唔到就寫「搵唔到」。每條資料前面要寫 [發布日期 YYYY-MM-DD｜網站名]，搵唔到日期就寫 [日期不明｜網站名]。用香港繁體中文，300 字內，唔好估。")
    def s1(rl,mdl):
        txt,ch=_gem(rl,mdl,q,True)
        if not ch:
            # 12/19：中轉站常常有搜尋但唔交 groundingMetadata；只要內文有 ≥2 條最近 14 日嘅日期資料就當有效
            ds=[x for x in re.findall(r'\[(20\d\d-\d\d-\d\d)',txt) if abs((dt.date.fromisoformat(x)-(now+dt.timedelta(hours=8)).date()).days)<=14]
            if len(ds)<2: raise ValueError('no search results')
            ch=[{'title':'Google 搜尋（中轉站冇畀連結）','uri':'https://www.google.com/search?q='+requests.utils.quote(f"{m['home']} vs {m['away']}")}]
        return txt,ch
    m1,(news,ch)=_try(s1)
    p=prompt(sp,m).replace('請先用搜尋查最新','以下附上剛剛用 Google 搜尋到的最新')
    ex=espn_extra(sp,m)
    if ex: p+='\n\n'+ex+'\n（如果首發已公佈，請比較同搜尋到嘅主力名單，指出邊個主力冇上，並據此調整。）'
    p+=f"\n\n剛剛用 Google 搜尋到的最新消息（只可以引用呢度同上面系統數據，唔好加其他）：\n{news[:2500]}\n\n只輸出 JSON。"
    if HIST: p+='\n\n'+HIST
    if AITX.get('Gemini'): p+='\n'+AITX['Gemini']
    def s2(rl,mdl):
        txt,_=_gem(rl,mdl,p,False);g=re.search(r'\{.*\}',txt,re.S);return json.loads(g.group(0))
    m2,v=_try(s2)
    v['src']=[{'t':(w.get('title') or 'Google 搜尋')[:40],'u':w['uri']} for w in ch[:4]]
    v['_lu']=bool(ex and '已公佈首發' in ex)
    v['_by']=f'{m2}（Google 搜尋）';USED[m2]=USED.get(m2,0)+2
    v['_p']=p
    if sp=='football' and os.environ.get('AI_XP','1')!='0':
        try: v['_xp']=xp_test(sp,m,news,p)
        except Exception as e: print('xp fail',repr(e)[:120])
    return v
# ---------- 上網試驗（12/14 起）：同一注精選，分三組否決，睇邊組有用 ----------
# news＝只睇上網搵到嘅新聞；data＝只睇系統數據（唔畀新聞）；both＝兩樣一齊（即係原本主 AI）
XP_NOSEARCH='你不能上網，只可以根據以下由系統提供的資料分析（ESPN 傷病報告、缺陣價值、多莊家賠率、模型勝率）。唔好提及資料以外嘅新聞、球員近況或傷病；你嘅訓練資料可能過時。'
def xp_test(sp,m,news,p_both):
    C=[r for r in m['mkts'] if r.get('o') and (r.get('ps') or 0)>=.5 and (r.get('ev') or -1)>0]
    od=[{'m':r['m'],'s':r['s'],'line':r.get('line'),'o':r['o']} for r in C]
    out={'asof':dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).strftime('%Y-%m-%d %H:%M HKT'),'odds':od}
    if not C: return out
    d=(ts(m)+dt.timedelta(hours=8)).strftime('%Y-%m-%d')
    pk='；'.join(f"{r['m']} {r['s']}{'' if r.get('line') is None else ' '+str(r['line'])}（賠率 {r['o']}）" for r in C)
    qn=(f"你係審慎嘅足球資料核對員。比賽：{m['home']}（主）對 {m['away']}（客），{m.get('lg','')}，{d} 香港時間開波。\n"
        f"系統打算推介：{pk}。\n你只可以用下面呢段上網搵到嘅新聞，唔可以用其他資料或者你自己嘅印象。\n"
        "搵出新聞入面有日期、有來源、而且會影響上面推介嘅具體事實（傷停、停賽、輪換、換教練、天氣、動機）。如果有事實清楚對某個推介不利，就放入 veto；冇具體事實就唔好否決，唔好估。\n"
        '只輸出 JSON：{"flags":[{"fact":"具體事實","side":"主|客|兩隊","impact":"小|中|大","src":"網站名","date":"YYYY-MM-DD 或 不明"}],"veto":[{"m":"勝負|讓球|大小","s":"選項","why":"用邊條事實"}]}'
        f"\n\n新聞：\n{news[:2500]}")
    pd=re.sub(r'(?:請先用搜尋查最新|以下附上剛剛用 Google 搜尋到的最新).*?再分析以下賽事。',XP_NOSEARCH+'再分析以下賽事。',p_both.split('\n\n剛剛用 Google 搜尋到的最新消息')[0],flags=re.S)
    pd=re.sub(r'\n\nESPN 已公佈首發[\s\S]*?調整。）','',pd)+'\n\n只輸出 JSON。'
    def run(text,stage):
        def f(rl,mdl):
            txt,_=_gem(rl,mdl,text,False,stage);g=re.search(r'\{.*\}',txt,re.S);return json.loads(g.group(0))
        c=clean(sp,m,_try(f)[1]);return {'flags':c.get('flags'),'veto':c.get('veto'),'p3':c.get('p3') if stage=='xp_data' else None}
    for nm,t,st_ in (('news',qn,'xp_news'),('data',pd,'xp_data')):
        try: out[nm]=run(t,st_)
        except Exception as e: out[nm]={'err':repr(e)[:80]}
    return out
# ---------- AI 過往表現（由 track.json 自動統計，放入提示詞，等 AI 知道自己準唔準） ----------
def _hist():
    try: T=json.load(open('track.json'))
    except Exception: return ''
    dn=dw=0;dp=0.;ln={}
    for x in T.get('matches',{}).values():
        a=x.get('ai') or {};r=x.get('res')
        if not r: continue
        d=a.get('dog') or {}
        if d.get('view')=='值博' and d.get('o') and d.get('m'):
            row=next((z for z in x['mkts'] if z['m']==d['m'] and z['s']==d['s']),None)
            if row and row.get('pnl') is not None:
                win=row['pnl']>0;dn+=1;dw+=win;dp+=(d['o']-1) if win else -1
        for l in a.get('lean') or []:
            row=next((z for z in x['mkts'] if z['m']==l['m'] and z['s']==l['s']),None)
            if row and row.get('pnl') is not None:
                c=l.get('conf','低');t=ln.setdefault(c,[0,0.]);t[0]+=1;t[1]+=row['pnl']
    L=[]
    if dn>=10: L.append(f"你之前判斷「冷門值博」{dn} 次，中 {dw} 次（{dw/dn*100:.0f}%），每注平均回報 {dp/dn*100:+.0f}%。")
    for c,(n_,p_) in ln.items():
        if n_>=10: L.append(f"你信心「{c}」嘅傾向 {n_} 注，平均回報 {p_/n_*100:+.0f}%。")
    if not L: return ''
    return '你過去嘅實盤表現（系統自動統計，用嚟校準你嘅信心；表現差就要更保守，唔好為咗搵冷門而搵冷門）：'+' '.join(L)
HIST=_hist()
# ---------- AI 擂台：同一份資料（系統數據＋Gemini 搜到嘅新聞），交俾其他 AI 各自分析，賽後比較邊個準 ----------
# 有詞元流墟 key：擂台全部用佢（國內模型按 token 計，平）；否則用 zly168（Grok／Claude 按次計）
A_KEY,A_BASE,A_DEF=(('RELAY2_API_KEY',os.environ.get('RELAY2_BASE') or 'https://api.tiantoken.com','deepseek-v4-pro,gpt-6.2-sol,grok-4.7,claude-sonnet-5-5,p4:gpt-6.2-astra,p4:gemini-3.1-pro-preview') if os.environ.get('RELAY2_API_KEY')
    else ('RELAY_API_KEY',os.environ.get('RELAY_BASE') or 'https://sapi.zly168.cn','grok-4.7,claude-opus-5-5[次],deepseek-v4-pro'))
ARENA=[x for x in (os.environ.get('ARENA_MODELS') or A_DEF).split(',') if x and (not x.startswith('zly:') or os.environ.get('RELAY_API_KEY')) and (not x.startswith('p4:') or os.environ.get('RELAY4_API_KEY'))]
try: AIST=json.load(open('ai_status.json',encoding='utf-8'))
except Exception: AIST={}
AITX={r['name']:r.get('txt','') for r in AIST.get('rows',[])}
ARENA_NAME={'p4:gpt-6.2-astra':'GPT Astra','p4:gemini-3.1-pro-preview':'Gemini Pro','claude-sonnet-5-5':'Claude Sonnet','claude-opus-5-5':'Claude','gpt-6.2-sol':'GPT','zly:grok-4.7':'Grok','grok-4.7':'Grok','claude-opus-5-5[次]':'Claude','deepseek-v4-pro':'DeepSeek Pro','qwen4-max':'Qwen','qwen3.8-max':'Qwen Max','glm-5.4':'GLM','deepseek-v4-flash':'DeepSeek','qwen3.8-flash':'Qwen','glm-5.3-flash':'GLM'}
_ST=lambda x:(AIST.get('ai',{}).get(ARENA_NAME.get(x,x)) or {}).get('st')
CH=[x for x in ARENA if _ST(x)=='cut']  # 人手停用（慳錢）嘅 AI：每月輪換挑戰用
ARENA=[x for x in ARENA if _ST(x) not in('off','cut')]  # 成績表停用咗嘅 AI 唔再叫
# 擂台每月上限（只計擂台，唔計主 AI）：由改版日（12/14）或者月頭起計，用 cost.json 嘅扣費記錄
ARENA_CAP=float(os.environ.get('ARENA_CAP',100))
def _arena_mtd():
    try: C=json.load(open('cost.json'))['days']
    except Exception: return 0.
    hk=(dt.datetime.now(dt.timezone.utc)+dt.timedelta(hours=8));m0=max(hk.strftime('%Y-%m-01'),'2026-12-14')
    AM=('deepseek','gpt-','grok','claude-sonnet','gemini-3.1-pro')
    return round(sum(v[1] for d,M in C.items() if d>=m0 and d[:7]==hk.strftime('%Y-%m') for mm,v in M.items() if any(a in mm for a in AM)),2)
# 過咗 ¥100 唔暫停：網站出通知問你要唔要繼續；只有到安全上限（預設 ¥150）先會停，免得冇人睇住無限燒錢
ARENA_HARD=float(os.environ.get('ARENA_HARD',150))
AMTD=_arena_mtd();ACAP_HIT=AMTD>=ARENA_CAP;AHARD_HIT=AMTD>=ARENA_HARD
if AHARD_HIT: print('擂台本月費用',AMTD,'到安全上限',ARENA_HARD,'，暫停擂台');ARENA=[]
_hk=dt.datetime.now(dt.timezone.utc)+dt.timedelta(hours=8)
NIGHT=_hk.hour>=23 or _hk.hour<8  # 香港時間 23:00-08:00 你瞓緊：唔做擂台（你要求嘅照做）
CH_MON=_hk.strftime('%Y-%m');CH_ON=_hk.day>=20 and not ACAP_HIT
print('擂台 AI',[ARENA_NAME.get(x,x) for x in ARENA])
def arena_one(mdl,p):
    import time
    base,key=A_BASE,os.environ[A_KEY]
    if mdl.startswith('p4:'): base,key,mdl=os.environ.get('RELAY4_BASE') or 'https://api.tiantoken.com',os.environ['RELAY4_API_KEY'],mdl[3:]  # 第 4 條 key（較貴嘅 GPT／Gemini）
    if mdl.startswith('zly:'): base,key,mdl=os.environ.get('RELAY_BASE') or 'https://sapi.zly168.cn',os.environ['RELAY_API_KEY'],mdl[4:]
    for t in range(2):
        r=requests.post(base.rstrip('/')+'/v1/chat/completions',
            headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},
            json={'model':mdl,'temperature':0.2,'max_tokens':3000 if 'claude' in mdl else 16000,'messages':[{'role':'system','content':'只輸出有效 JSON。'},{'role':'user','content':p}]},timeout=(300 if ('qwen' in mdl or 'gemini' in mdl) else 180))
        if r.status_code in(429,500,502,503,504): time.sleep(5*(t+1));continue
        r.raise_for_status();txt=r.json()['choices'][0]['message']['content'] or ''
        txt=re.sub(r'<think>.*?</think>','',txt,flags=re.S);g=re.search(r'\{.*\}',txt,re.S)
        return json.loads(g.group(0))
    raise ConnectionError(f'{mdl} busy')
def indep(p):
    """擂台用：拎走模型數字同「跟模型」嘅要求，等每個 AI 自己判斷。"""
    p=re.sub(r'，莊家隱含 [0-9.NA%]+','',p);p=re.sub(r'，融合模型 [0-9.NA%]+','',p)
    p=re.sub(r'\n本地模型[^\n]*','',p);p=re.sub(r'\n本地缺陣調整[^\n]*','',p)
    p=re.sub(r'2\. 你的勝率應以融合模型[^\n]*','2. 你要獨立估計機會率：系統冇俾你任何模型數字，唔好照抄賠率換算出嚟嘅機會率；按傷兵、首發、近況、主客場、賽程密度、對賽等自己判斷。同賠率相差超過 3 個百分點就要喺 summary 講清楚理由。summary 要係你自己嘅分析，3-5 句。',p)
    if HIST: p=p.replace('\n\n'+HIST,'')
    if AITX.get('Gemini'): p=p.replace('\n'+AITX['Gemini'],'')
    p=p.replace('如果沒有明確優勢，lean 用空陣列。','lean 只放你估嘅機會率高過賠率保本所需（1/賠率）嘅選項；如果冇，用空陣列。')
    return p
import hashlib,inspect
PV=hashlib.sha1((inspect.getsource(brief)+inspect.getsource(prompt)+inspect.getsource(indep)).encode()).hexdigest()[:6]  # 提示詞版本號：改提示詞就自動變
print('提示詞版本',PV)
def arena(sp,m,p,only=None,ch=False):
    out={};p=indep(p);L=list(only or ARENA)+(CH if ch else []);HL['at']+=len(L)
    def one(mdl):
        try: return mdl,clean(sp,m,arena_one(mdl,p+('\n\n'+AITX[ARENA_NAME.get(mdl,mdl)] if AITX.get(ARENA_NAME.get(mdl,mdl)) else ''))),None
        except Exception as e: return mdl,None,e
    with ThreadPoolExecutor(max_workers=len(L) or 1) as ex: R=list(ex.map(one,L))  # 四個 AI 同時做，唔使一個等一個
    for mdl,c,e in R:
        if c is not None: out[ARENA_NAME.get(mdl,mdl)]=dict({k:c.get(k) for k in('p3','ml','lean','dog','ou','ou_why','summary','flags','veto','pv','conflict','nd')},ind=1,**({'obs':1} if mdl in CH else {}))  # obs＝輪換挑戰，只作觀察唔計票
        else: print('arena fail',mdl,repr(e)[:120]);HL['af']+=1;HL['am']=f'{ARENA_NAME.get(mdl,mdl)}：{repr(e)[:80]}'
    return out
def call(sp,m):
    if prov[0]=='RELAY_ANY':
        try: return call_relay(sp,m)
        except Exception as e:
            if not (os.environ.get('RELAY2_API_KEY') or os.environ.get('DEEPSEEK_API_KEY')): raise
            print('AI relay fail, fallback DeepSeek',repr(e)[:150])
            return call_ds(sp,m)
    return call_ds(sp,m)
def call_ds(sp,m):
    global prov
    if prov[0]=='RELAY_ANY':
        old=prov
        # 12/19 起：後備改用詞元流墟（RELAY2）嘅 deepseek-v4-pro；DeepSeek 官方戶口冇餘額（402），只喺冇 RELAY2 時先用
        prov=(('RELAY2_API_KEY',(os.environ.get('RELAY2_BASE') or 'https://api.tiantoken.com').rstrip('/')+'/v1/chat/completions','deepseek-v4-pro') if os.environ.get('RELAY2_API_KEY')
              else ('DEEPSEEK_API_KEY','https://api.deepseek.com/chat/completions','deepseek-v4-pro'))
        try: v=call_inner(sp,m);v['_by']='deepseek-v4-pro（%s，無上網，只用系統數據；主 AI 搜尋失敗）' % ('經詞元流墟' if prov[0]=='RELAY2_API_KEY' else 'DeepSeek 官方');USED['deepseek-v4-pro']=USED.get('deepseek-v4-pro',0)+1;return v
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
            a=[max(0.0,float(x)) for x in a][:n]
            if a and 95<=sum(a)<=105: a=[x/100 for x in a]  # 有啲 AI 用百分比（65,22,13）
            elif a and min(a)>1.01: a=[1/x for x in a]  # 有啲 AI 會畀賠率而唔係機率
            s=sum(a);return [round(x/s,3) for x in a] if len(a)==n and s>0 else None
        except Exception: return None
    out={'summary':str(v.get('summary',''))[:600],'risk':str(v.get('risk',''))[:200],'src':v.get('src',[]),
         'p3':norm(v.get('p3'),3) if sp!='nba' else None,'ml':norm(v.get('ml'),2) if sp=='nba' else None,'lean':[],'auto':True,
         'asof':dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).strftime('%Y-%m-%d %H:%M HKT'),'lu':v.get('_lu',False),'pv':PV,'by':v.get('_by') or ((os.environ.get('AI_MODEL') or prov[2])+('（無上網，只用系統數據）' if prov[0] in NOSEARCH else ''))}
    dg=v.get('dog') if isinstance(v.get('dog'),dict) else {}
    if dg.get('view') in('值博','不值博','不確定'):
        out['dog']={'s':str(dg.get('s',''))[:12],'view':dg['view'],'why':str(dg.get('why',''))[:200]}
        t=out['dog']['s'];ss='和' if '和' in t else ('客勝' if '客' in t else '主勝' if '主' in t else None)
        row=next((r for r in m['mkts'] if r['m']=='勝負' and r['s']==ss and r.get('o')),None) if ss else None
        if row: out['dog'].update(m='勝負',s=ss,o=row['o'],ev=row.get('ev'),ps=row.get('ps'))  # 記低分析當刻嘅賠率，之後同收市賠率比較
    ou=v.get('ou') or {}
    try: out['ou']={'line':float(ou['line']),'over':round(min(.95,max(.05,float(ou['over']))),3)}
    except Exception: out['ou']=None
    out['ou_why']=str(v.get('ou_why') or '')[:200]
    def tot(x):  # 對兩隊合計總數嘅影響；格式唔啱或者離譜就當冇
        try: a,b=sorted(float(z) for z in x);return [round(a,2),round(b,2)] if max(abs(a),abs(b))<=(40 if sp=='nba' else 2) else None
        except Exception: return None
    ok={(r['m'],r['s']) for r in m['mkts'] if r.get('o')}
    out['flags']=[{'fact':str(f.get('fact',''))[:160],'side':str(f.get('side',''))[:4],'impact':f.get('impact') if f.get('impact') in('小','中','大') else '小','rng':str(f.get('range') or '')[:40],'tot':tot(f.get('tot')),'src':str(f.get('src',''))[:40],'date':str(f.get('date') or '不明')[:10]} for f in (v.get('flags') or []) if isinstance(f,dict) and f.get('fact')][:5]
    ko=m['utc'][:10]
    for f in out['flags']:  # 有日期、而且開波前 14 日內先算可核實
        try: f['ok']=0<=(dt.date.fromisoformat(ko)-dt.date.fromisoformat(f['date'])).days<=14
        except Exception: f['ok']=False
    out['conflict']=str(v.get('conflict') or '')[:160]
    if v.get('nd') is True or str(v.get('nd')).lower()=='true': out['nd']=True;out['p3']=out['ml']=None
    okf=[f for f in out['flags'] if f['ok']]
    out['veto']=[{'m':x['m'],'s':x['s'],'why':str(x.get('why',''))[:200]} for x in (v.get('veto') or []) if isinstance(x,dict) and (x.get('m'),x.get('s')) in ok and okf and not out.get('nd')][:3]
    for l in v.get('lean') or []:
        if isinstance(l,dict) and (l.get('m'),l.get('s')) in ok: out['lean'].append({'m':l['m'],'s':l['s'],'conf':l.get('conf','低')})
    for l in out['lean']:  # 記低分析當刻嘅賠率，網站會同最新賠率比較（1.71 → 1.61）
        r=next((r for r in m['mkts'] if r['m']==l['m'] and r['s']==l['s'] and r.get('o') and (l['m']!='大小' or not out['ou'] or r.get('line')==out['ou']['line'])),None)
        if r: l['o']=r['o']
    return out
n=0;an=0;ACAP=0
# DeepSeek 省錢保護：餘額低於 AI_MIN_BAL（預設 ¥1）就停；繁忙時段（價錢雙倍）只分析 4 小時內開賽的場次
if prov and prov[0]=='DEEPSEEK_API_KEY':
    try:
        b=requests.get('https://api.deepseek.com/user/balance',headers={'Authorization':'Bearer '+os.environ[prov[0]]},timeout=20).json()
        bal=sum(float(x['total_balance']) for x in b['balance_infos'] if x['currency']=='CNY')
        print('DeepSeek balance CNY',bal)
        if bal<float(os.environ.get('AI_MIN_BAL') or 1): print('AI: DeepSeek 餘額不足，暫停');MAX=0;HL['nobal']=1
    except Exception as e: print('AI balance check fail',repr(e)[:120])
    if now.weekday()<5 and (1<=now.hour<4 or 6<=now.hour<10): H=min(H,4.0);print('AI: DeepSeek 繁忙時段，只分析 4 小時內場次')
BED=set();REDO_A=set()
NBA_WIN=float(os.environ.get('AI_NBA_WIN',1.3))  # NBA 只喺開波前呢幾個鐘內做 AI 分析同擂台（用戶只會臨場睇）
def _age(v):
    try: return (now-dt.datetime.strptime(v.get('asof','')[:16],'%Y-%m-%d %H:%M').replace(tzinfo=dt.timezone(dt.timedelta(hours=8)))).total_seconds()/3600
    except Exception: return 99
DAY=(now+dt.timedelta(hours=8)).strftime('%Y-%m-%d');DCAP=int(os.environ.get('AI_DAILY',60));dn=sum(1 for v in cache.values() if isinstance(v,dict) and str(v.get('asof','')).startswith(DAY))
# 今日精選（未來 24 小時、勝率 50%+ 嘅主推按期望值排頭 10 場）一定分析，唔受篩選限制，並且優先做
def _pev(r): return max(r.get('ev') if r.get('ev') is not None else -9,r.get('evb') if r.get('evb') is not None else -9)
def _short(sp,m):  # 「只揀呢幾注」條件（同網站一樣，未計 AI 否決）：足球、勝率 55%+、期望值正數、賠率 2.5 以下
    return sp=='football' and any(r.get('o') and (r.get('ps') or 0)>=.55 and (r.get('ev') or -1)>0 and r['o']<=2.5 and r.get('pb') in('Blend','Blend-Plus','Auto') for r in m['mkts'])
PKS=[]
for sp in('football','nba'):
    for m in M[sp]:
        hrs=(ts(m)-now).total_seconds()/3600
        if not(0<hrs<=24): continue
        c=[_pev(r) for r in m['mkts'] if r.get('o') and not(sp=='nba' and r.get('m')=='讓球') and r.get('pb') in('Blend','Blend-Plus','Auto') and r.get('ev') is not None and (r.get('ps') or 0)>=.5]
        if c: PKS.append((max(c),key(sp,m)))
PKS={k for _,k in sorted(PKS,reverse=True)[:int(os.environ.get('AI_PICKS',10))]}
# 今日精選入面嘅「冷門細注」（勝負賠率 2.5+、期望值正數）都一定有 AI 分析同擂台，全部都做（AI_DOGS 可設上限）
DG=[]
for sp in('football','nba'):
    for m in M[sp]:
        hrs=(ts(m)-now).total_seconds()/3600
        if not(0<hrs<=24): continue
        c=[r['ev'] for r in m['mkts'] if r.get('m')=='勝負' and (r.get('o') or 0)>=2.5 and r.get('ev') is not None and r['ev']>0 and r.get('pb') in('Blend','Blend-Plus','Auto')]
        if c and key(sp,m) not in PKS: DG.append((max(c),key(sp,m)))
PKS|={k for _,k in sorted(DG,reverse=True)[:int(os.environ.get('AI_DOGS',999))]};print('今日精選必分析（連冷門）',len(PKS))
# 你喺賽程撳「要 AI 分析」嘅場次（經 ntfy 傳過嚟，最多每日 10 場），當精選咁做（首次＋臨場＋擂台）
REQ=set()
try:
    _tp=os.environ.get('AI_REQ_TOPIC')
    if _tp:
        _ok={key(sp,m) for sp in('football','nba') for m in M[sp] if 0<(ts(m)-now).total_seconds()/3600<=24}
        for _ln in requests.get(f'https://ntfy.sh/{_tp}/json?poll=1&since=24h',timeout=15).text.splitlines():
            try: _k=json.loads(json.loads(_ln).get('message') or '{}').get('k')
            except Exception: continue
            if _k in _ok and len(REQ)<10: REQ.add(_k)
except Exception as e: print('AI 要求讀取失敗',repr(e)[:80])
PKS|=REQ;PKS={k for k in PKS if not k.startswith('nba|') or k in REQ};print('你要求分析',len(REQ))  # NBA 唔自動分析，只做你撳掣要求嘅
if prov and prov[0]=='RELAY_ANY':
    H=float(os.environ.get('AI_HOURS',12));MAX0=MAX;MAX=min(MAX,max(0,DCAP-dn));  # 臨場重做（精選）唔受每日上限限制
    print('AI relay: 今日已分析',dn,'上限',DCAP)
    an=sum(1 for v in cache.values() if isinstance(v,dict) and str(v.get('arena_asof') or '').startswith(DAY));ACAP=int(os.environ.get('ARENA_DAILY',12));print('AI 擂台今日',an,'上限',ACAP)
    # 開波前 1.3 小時內再分析（首發通常開波前 1 小時公佈；未有首發最多再試一次），只限仲有機會落注嘅場次
    for sp in('football','nba'):
        for m in M[sp]:
            k=key(sp,m);v=cache.get(k);hrs=(ts(m)-now).total_seconds()/3600
            if sp=='nba':  # NBA 只做開波前一次：如果已經係開波前 2 小時內做嘅就唔使再做
                if v and v.get('auto') and 0<hrs<=NBA_WIN and _age(v)>2 and not v.get('nbaone'):
                    cache[k+'|old']=v;cache.pop(k);REDO_A.add(k)
                continue
            if v and v.get('auto') and k in PKS and not v.get('lu') and v.get('lp',0)<2 and 0<hrs<=1.3 and any(r.get('o') and (r.get('ps') or 0)>=.5 and max(r.get('ev') or -1,r.get('evb') or -1)>-.01 for r in m['mkts']):
                cache[k+'|old']=v;cache.pop(k)
                if sp=='nba' and k in PKS: REDO_A.add(k)  # NBA 多數香港朝早開波，你醒咗睇得到，臨場連擂台重做
    # 瞓前分析：每晚香港時間 21:30–24:00（12/22 起，之前係 22:00–01:59），今晚通宵至明早 11 點前開波嘅今日精選，連擂台重新分析一次（每場一次）
    hk=now+dt.timedelta(hours=8)
    if (hk.hour,hk.minute)>=(21,30) or os.environ.get('AI_BED_FORCE'):
        b0=hk if hk.hour>=12 else hk-dt.timedelta(days=1)
        lim=(b0.replace(hour=11,minute=0,second=0,microsecond=0)+dt.timedelta(days=1))-dt.timedelta(hours=8)
        for sp in('football','nba'):
            for m in M[sp]:
                k=key(sp,m);v=cache.get(k)
                if sp=='nba' or not(v and v.get('auto') and k in PKS and not v.get('bed') and now+dt.timedelta(hours=1.5)<ts(m)<=lim): continue
                try: age=(now-dt.datetime.strptime(v.get('asof','')[:16],'%Y-%m-%d %H:%M').replace(tzinfo=dt.timezone(dt.timedelta(hours=8)))).total_seconds()/3600
                except Exception: age=99
                if age<2.5: v['bed']=1;continue  # 啱啱先分析過，唔使重做
                cache[k+'|old']=v;cache.pop(k);BED.add(k);print('瞓前分析（只主 AI，擂台保留）',k)  # 擂台冇自己上網，題目差唔多，重做結果幾乎一樣，慳錢
    # 補做擂台：早前分析咗但未有擂台、而家值得落（主推或冷門 EV>0）嘅場次，按 EV 高至低補，受每日擂台上限限制
    def _aq(m): return any(r.get('o') and (((r.get('ps') or 0)>=.5 and max(r.get('ev') or -1,r.get('evb') or -1)>-.01) or (r['m']=='勝負' and r['o']>=2.5 and (r.get('ev') or -1)>0)) for r in m['mkts'])
    def _bev(m): return max([max(r.get('ev') or -1,r.get('evb') or -1) for r in m['mkts'] if r.get('o')] or [-1])
    if ARENA and os.environ.get(A_KEY):
        cand=[]
        for sp in('football','nba'):
            for m in M[sp]:
                k=key(sp,m);v=cache.get(k);hrs=(ts(m)-now).total_seconds()/3600
                if v and not v.get('arena') and not v.get('ap') and not v.get('arr') and 0<hrs<=(NBA_WIN if sp=='nba' else 24 if k in PKS else H) and k in PKS and (k in REQ or not NIGHT): cand.append((k in REQ,_short(sp,m),_bev(m),k,v))
        cand.sort(reverse=True);room=max(0,ACAP-an)
        for rq_,sh_,_,k,v in cand:
            if k not in REQ:  # 精選都計入每日擂台上限；「只揀呢幾注」優先，其他精選要留低 3 場位先做
                if room<=0 or (not sh_ and room<=3): continue
                room-=1
            cache[k+'|old']=v;cache.pop(k);print('擂台補做',k)
        # 擂台有 AI 冇回覆：下一次更新只補返缺咗嗰幾個（每場補一次）
        MM={key(sp,m):(sp,m) for sp in('football','nba') for m in M[sp]}
        # 新加入擂台嘅 AI：用返同一份題目補做（每場一次），等全部場次都有齊所有 AI
        for k,v in list(cache.items()):
            if not(isinstance(v,dict) and v.get('ap0') and v.get('arena') and not v.get('ap')) or k not in MM: continue
            sp,m=MM[k]
            if ts(m)<=now: v.pop('ap0',None);continue
            miss=[x for x in ARENA if ARENA_NAME.get(x,x) not in v['arena']]
            if miss and v.get('newfill')!=len(ARENA): v['ap']=v['ap0'];v['arr']=max(0,int(os.environ.get('ARENA_RETRY',3))-1);v['newfill']=len(ARENA);print('擂台補新 AI',k,miss)
        for k,v in list(cache.items()):
            if not(isinstance(v,dict) and v.get('ap')) or k not in MM: continue
            sp,m=MM[k]
            if ts(m)<=now: v.pop('ap',None);continue
            A=v.get('arena') or {};miss=[x for x in ARENA if ARENA_NAME.get(x,x) not in A]
            if miss and not _late():
                B=arena(sp,m,v['ap'],miss);A.update(B);print('擂台補缺',k,list(B),'仍缺',[x for x in miss if ARENA_NAME.get(x,x) not in B])
                if A: v['arena']=A;v.setdefault('arena_asof',v.get('asof'))
            v['arr']=v.get('arr',0)+1
            A=v.get('arena') or {}
            if v['arr']>=int(os.environ.get('ARENA_RETRY',3)) or all(ARENA_NAME.get(x,x) in A for x in ARENA): v.pop('ap',None)  # 缺咗嘅 AI 最多補 3 次
if prov:
    HN=max(H,float(os.environ.get('AI_HOURS_NBA',22)))  # NBA 多數喺香港早上開波，提早分析
    for sp,m in sorted([(sp,m) for sp in('football','nba') for m in M[sp]],key=lambda x:(key(*x) not in PKS,x[0]!='nba',x[1]['utc'])):
        if True:
            k=key(sp,m);hrs=(ts(m)-now).total_seconds()/3600
            pk_=k in PKS
            if k in cache or not pk_ or not (0<hrs<=(24 if k in REQ else NBA_WIN if sp=='nba' else 24 if pk_ else H)) or not any(r.get('o') for r in m['mkts']) or n>=(globals().get('MAX0',MAX) if k+'|old' in cache else MAX) or _late(): continue
            if sp=='football' and not pk_ and not os.environ.get('AI_ALL') and k+'|old' not in cache and not ((m.get('q') or {}).get('good') or (m.get('q') or {}).get('dog') or any(r.get('o') and (r.get('ps') or 0)>=.5 and max(r.get('ev') or -1,r.get('evb') or -1)>-.01 for r in m['mkts'])): continue  # 足球只分析優質賽事或有冷門值博的場次，控制費用
            oldA=None
            try:
                raw=call(sp,m);cache[k]=clean(sp,m,raw);n+=1;cache[k]['xp']=raw.get('_xp');HL['ok']+=1;print('AI ok',k)
                if sp=='nba': cache[k]['nbaone']=1
                if k+'|old' in cache:
                    o_=cache.pop(k+'|old');cache[k]['lp']=o_.get('lp',0)+(0 if k in BED else 1)
                    if o_.get('asof'):
                        snap={k2:o_.get(k2) for k2 in('asof','lean','p3','ml','ou')}
                        cache[k]['prev']=snap;cache[k]['first']=o_.get('first') or o_.get('prev') or snap  # prev = 上一次分析（睇有冇改口）；first = 最早一次（日後比較早定遲分析準）
                        cache[k]['stage']='bed' if k in BED else 'late'
                    if k in BED or o_.get('bed'): cache[k]['bed']=1
                    if o_.get('arena') and k not in REDO_A: cache[k]['arena']=o_['arena'];cache[k]['arena_asof']=o_.get('arena_asof')
                    oldA=(o_.get('arena'),o_.get('arena_asof')) if k in REDO_A else None
                if not cache[k].get('arena') and raw.get('_p') and os.environ.get(A_KEY) and ARENA and (k in REQ or (not NIGHT and (an<ACAP if _short(sp,m) else an<ACAP-3))) and (pk_ or any(r.get('o') and (((r.get('ps') or 0)>=.5 and max(r.get('ev') or -1,r.get('evb') or -1)>-.01) or (r['m']=='勝負' and r['o']>=2.5 and (r.get('ev') or -1)>0)) for r in m['mkts'])):
                    _ch=CH_ON and CH and sum(1 for z in cache.values() if isinstance(z,dict) and z.get('ch')==CH_MON)<12
                    A=arena(sp,m,raw['_p'],ch=_ch)
                    if _ch and A: cache[k]['ch']=CH_MON;print('輪換挑戰',k,CH)
                    if A: cache[k]['arena']=A;cache[k]['arena_asof']=cache[k]['asof'];an+=1;print('arena ok',k,list(A))
                    if A: cache[k]['ap0']=raw['_p']  # 保留題目：日後加新 AI 可以用同一份資料補做
                    if len(A)<len(ARENA): cache[k]['ap']=raw['_p'];cache[k].pop('arr',None)  # 有 AI 冇回覆，下次更新補
                    if not A and oldA and oldA[0]: cache[k]['arena'],cache[k]['arena_asof']=oldA  # 重做全部失敗就用返舊意見
            except Exception as e:
                if k+'|old' in cache: cache[k]=cache.pop(k+'|old')
                HL['fail']+=1;HL['fm']=repr(e)[:100];print('AI fail',k,repr(e)[:200]);continue
    for k in [k for k in cache if k.endswith('|old')]:
        b=k[:-4]
        if b not in cache: cache[b]=cache[k]
        cache.pop(k)
    json.dump(cache,open('ai_auto.json','w'),ensure_ascii=False,indent=1)
    if TOK[0]: print('AI tokens in/out',TOK)
    try:  # 主 AI 每次呼叫嘅用途（保留 3 日），cost_log.py 用時間對返扣費記錄
        U=json.load(open('ai_use.json')) if os.path.exists('ai_use.json') else []
        U=[u for u in U+USE if u[0]>time.time()-3*86400];json.dump(U,open('ai_use.json','w'))
    except Exception as e: print('ai_use fail',repr(e)[:80])
else: print('AI: no API key set, skipped')
# attach views (manual first, else auto)
legs=[]
for sp in('football','nba'):
    for m in M[sp]:
        v=cache.get(key(sp,m))
        if not v: continue
        m['ai']={kk:vv for kk,vv in v.items() if kk!='ap'}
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
M['ai_parlays']=[];M['ai_req']=sorted(REQ)  # 串關已刪除
M['ai_asof']=max([v['asof'] for v in cache.values()],default='')
M['ai_enabled']=bool(prov)
# 失靈提示：連續失敗次數跨次更新累計（health.json），有一次成功就歸零
try: HP=json.load(open('health.json'))
except Exception: HP={}
if HL['ok']: HP['ai_streak']=0;HP['ai_ok']=now.strftime('%Y-%m-%dT%H:%M:%SZ')
elif HL['fail']: HP['ai_streak']=HP.get('ai_streak',0)+HL['fail'];HP['ai_msg']=HL['fm']
if HL['at']:
    if HL['af']<HL['at']: HP['ar_streak']=0
    else: HP['ar_streak']=HP.get('ar_streak',0)+1;HP['ar_msg']=HL['am']
HP['nobal']=HL['nobal']
_miss=[]
for sp in('football','nba'):
    for m in M[sp]:
        k=key(sp,m);hrs=(ts(m)-now).total_seconds()/3600
        if k in PKS and 0<hrs<=(0.75 if sp=='nba' else 3) and k not in cache: _miss.append([m["home"],m["away"]])
HP['miss']=_miss[:5]
_soon=[m for sp in('football','nba') for m in M[sp] if 0<(ts(m)-now).total_seconds()/3600<=24]
HP['n24']=len(_soon);HP['o24']=sum(1 for m in _soon if any(r.get('o') for r in m['mkts']))
json.dump(HP,open('health.json','w'),ensure_ascii=False)
M['health']=dict(HP,enabled=bool(prov),arena_mtd=AMTD,arena_cap=ARENA_CAP,arena_cap_hit=ACAP_HIT,arena_hard=ARENA_HARD,arena_hard_hit=AHARD_HIT)
D['generated_at']=now.strftime('%Y-%m-%dT%H:%M:%SZ')
open('data.json','w').write(json.dumps(D,ensure_ascii=False).replace('NaN','null'))
print('AI views attached',sum(1 for sp in('football','nba') for m in M[sp] if 'ai' in m),'parlays',len(M['ai_parlays']))
