"""實盤追蹤：每次運行時，為未開賽且已有賠率的場次保存最新賽前快照（開賽後即凍結），
並用賽果自動結算。輸出 track.json（完整記錄）並把摘要寫入 data.json。"""
import json,os,glob,difflib,datetime as dt,unicodedata,math
import pandas as pd
from season import NBS
now=dt.datetime.now(dt.timezone.utc)
D=json.load(open('data.json'));M=D['markets']
T=json.load(open('track.json')) if os.path.exists('track.json') else {'since':now.strftime('%Y-%m-%d'),'matches':{},'parlays':{}}
ts=lambda u:dt.datetime.fromisoformat(u.replace('Z','+00:00'))
key=lambda sp,m:f"{sp}|{m['utc']}|{m['home']}|{m['away']}"
# ---------- 1) snapshot upcoming ----------
for sp in('football','nba'):
    for m in M[sp]:
        if ts(m['utc'])<=now or not any(r.get('o') for r in m['mkts']): continue
        k0=key(sp,m);old=T['matches'].get(k0) or {}
        rows=[{k:r.get(k) for k in('m','s','line','o','pm','ps','ev','ag','n','pb','evb','ob','bb')} for r in m['mkts'] if r.get('o')]
        for r in rows:
            o_=next((z for z in old.get('mkts',[]) if z['m']==r['m'] and z['s']==r['s'] and z['line']==r['line']),None) or {}
            r['o1']=o_.get('o1') or o_.get('o') or r['o']  # 第一次見到嘅賠率
            r['t1']=o_.get('t1') or now.strftime('%Y-%m-%dT%H:%MZ')
            # 賠率路線：每次變動 2% 以上就記一筆（最多保留 8 筆：第一筆 + 最近 7 筆）
            oh=list(o_.get('oh') or [[r['o1'],r['t1']]])
            if r.get('o') and abs(r['o']/oh[-1][0]-1)>=0.02: oh.append([r['o'],now.strftime('%Y-%m-%dT%H:%MZ')])
            r['oh']=oh[:1]+oh[1:][-7:]
            if o_.get('qo'): r['qo']=o_['qo'];r['qt']=o_.get('qt');r['qev']=o_.get('qev')
            elif r['m']=='勝負' and r['o']>=2.5 and (r.get('ev') or -1)>0 and r.get('pb') in('Blend','Auto','Blend-Plus'):
                r['qo']=r['o'];r['qt']=now.strftime('%Y-%m-%dT%H:%MZ');r['qev']=r.get('ev')  # 第一次符合「模型冷門」條件嘅賠率（即係你落注嗰陣）
        # CLV：AI 分析出嚟嗰刻（即你最早可以落注）同開波前約 1.5 小時嘅賠率；收盤 = 開波前最後一次快照嘅 o
        late=ts(m['utc'])-now<=dt.timedelta(minutes=90)
        for r in rows:
            o_=next((z for z in old.get('mkts',[]) if z['m']==r['m'] and z['s']==r['s'] and z['line']==r['line']),None) or {}
            for f in('ao','at','aev','aps','av','lo'):
                if o_.get(f) is not None: r[f]=o_[f]
            if r.get('ao') is None and m.get('ai'):
                r['ao']=r['o'];r['at']=now.strftime('%Y-%m-%dT%H:%MZ');r['aev']=r.get('ev');r['aps']=r.get('ps')
                r['av']=int(r.get('ev') is not None and r['ev']>=.03 and (r.get('ag') or 0)>=-(-(r.get('n') or 0)//2))
            if r.get('lo') is None and late: r['lo']=r['o']
        T['matches'][k0]={'eid':m.get('eid') or old.get('eid'),'sp':sp,'utc':m['utc'],'lg':m.get('lg','NBA'),'home':m['home'],'away':m['away'],'snap':now.strftime('%Y-%m-%dT%H:%MZ'),
            'mkts':rows,'ai':({k:m['ai'].get(k) for k in('lean','p3','ml','ou','by','dog','arena','asof','stage','flags','veto','pv','conflict','nd','xp')} if m.get('ai') else None),'res':None}
        # 最早一次 AI 意見（之後重做都唔覆蓋），用嚟比較早分析同瞓前／臨場分析邊個準
        if old.get('ai0'): T['matches'][k0]['ai0']=old['ai0']
        elif m.get('ai'):
            f_=m['ai'].get('first') or m['ai'];T['matches'][k0]['ai0']={k:f_.get(k) for k in('lean','p3','ml','asof')}
# 將「第一次見到嘅賠率」放返入 data.json，俾前端顯示賠率走勢
for sp in('football','nba'):
    for m in M[sp]:
        x=T['matches'].get(key(sp,m))
        if not x: continue
        for r in m['mkts']:
            z=next((z for z in x.get('mkts',[]) if z['m']==r['m'] and z['s']==r['s'] and z['line']==r.get('line')),None)
            if z and z.get('o1') and r.get('o'):
                r['o1']=z['o1'];r['t1']=z.get('t1')
                if z.get('oh') and len(z['oh'])>2: r['oh']=[x[0] for x in z['oh']]
# parlays (AI + model 穩健 2 串), frozen when first leg starts
allm={(m['home'],m['away']):(sp,m) for sp in('football','nba') for m in M[sp]}
def legrow(h,a,mk,s):
    sp,m=allm.get((h,a),(None,None))
    if not m: return None
    r=next((r for r in m['mkts'] if r['m']==mk and r['s']==s and r.get('o')),None)
    return r and {'k':key(sp,m),'utc':m['utc'],'m':mk,'s':s,'line':r['line'],'o':r['o'],'ps':r['ps']}
cands=[]
for p in M.get('ai_parlays',[]): cands.append(('AI',p['name'],[legrow(*l) for l in p['legs']]))
pool=[]
for sp in('football','nba'):
    for m in M[sp]:
        t=ts(m['utc'])
        if not(now<t<=now+dt.timedelta(hours=72)): continue
        rs=[r for r in m['mkts'] if r.get('o') and r['o']>=1.25 and r.get('pb') in ('Blend','Auto','Blend-Plus')]
        if rs: r=max(rs,key=lambda r:r['ps']);pool.append((r['ps'],m['home'],m['away'],r['m'],r['s']))
pool.sort(reverse=True)
if len(pool)>=2: cands.append(('模型','穩健 2 串',[legrow(*x[1:]) for x in pool[:2]]))
dp=[]
for sp in('football','nba'):
    for m in M[sp]:
        t=ts(m['utc'])
        if not(now<t<=now+dt.timedelta(hours=72)): continue
        rs=[r for r in m['mkts'] if r['m']=='勝負' and r.get('o') and r['o']>=2.5 and r.get('pb') in ('Blend','Auto','Blend-Plus') and (r.get('ev') or -1)>0]
        if rs: r=max(rs,key=lambda r:r['ev']);dp.append((r['ev'],m['home'],m['away'],r['m'],r['s']))
dp.sort(reverse=True)
if len(dp)>=2: cands.append(('模型','冷門 2 串',[legrow(*x[1:]) for x in dp[:2]]))
cands=[];T['parlays']={}  # 串關已刪除
for src,name,legs in cands:
    if not legs or not all(legs): continue
    first=min(l['utc'] for l in legs);pk=f"{first[:10]}|{src}|{name}"
    old=T['parlays'].get(pk)
    if old and ts(min(l['utc'] for l in old['legs']))<=now: continue  # frozen
    T['parlays'][pk]={'src':src,'name':name,'legs':legs,'snap':now.strftime('%Y-%m-%dT%H:%MZ')}
# ---------- 2) results ----------
norm=lambda t:''.join(c for c in unicodedata.normalize('NFD',str(t)) if unicodedata.category(c)!='Mn').lower()
from season import FBL,fxfile
fx={z:json.load(open(fxfile(c))) for c,z,*_ in FBL if os.path.exists(fxfile(c))}
nb=pd.concat([pd.read_csv(f) for f in glob.glob(f'nba/{NBS}.csv')+glob.glob(f'nba/{NBS-1}.csv')],ignore_index=True) if glob.glob(f'nba/{NBS}.csv') else pd.DataFrame()
import requests as _rq
_FBC=json.load(open('fb_live.json',encoding='utf-8')) if os.path.exists('fb_live.json') else {}
_SLUG={z:e for c,z,e,*_ in FBL};_SB={}
def _sb(slug,d):
    k=slug+d
    if k not in _SB:
        try:_SB[k]=_rq.get(f'https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={d}&limit=200',timeout=20,headers={'User-Agent':'Mozilla/5.0'}).json().get('events',[])
        except Exception:_SB[k]=[]
    return _SB[k]
def espn_res(x):
    """官方賽果檔（fixturedownload）有時遲一兩日先更新：用 ESPN 完場比分補上（只計已完場）"""
    slug=_SLUG.get(x['lg'])
    if not slug: return None
    k=f"football|{x['utc']}|{x['home']}|{x['away']}";eid=(_FBC.get('eid') or {}).get(k)
    t=pd.Timestamp(x['utc'])
    for d in {t.strftime('%Y%m%d'),(t-pd.Timedelta(days=1)).strftime('%Y%m%d')}:
        for e in _sb(slug,d):
            c=e['competitions'][0];T={q['homeAway']:q for q in c['competitors']}
            ok=(eid and e['id']==eid[1]) or (difflib.SequenceMatcher(None,norm(T['home']['team']['displayName']),norm(x['home'])).ratio()>=.6 and difflib.SequenceMatcher(None,norm(T['away']['team']['displayName']),norm(x['away'])).ratio()>=.6 and abs((pd.Timestamp(e['date'])-t).total_seconds())<3*3600)
            if not ok: continue
            st=e['status']['type']
            if not st.get('completed') or st.get('name') not in ('STATUS_FULL_TIME','STATUS_FINAL'): return None  # 加時／十二碼嘅盃賽唔用（盤口只計 90 分鐘）
            return [int(T['home']['score']),int(T['away']['score'])]
    return None
def result(x):
    if x['sp']=='football':
        L=[e for e in fx.get(x['lg'],[]) if e['DateUtc'][:16].replace(' ','T')==x['utc'][:16] and e.get('HomeTeamScore') is not None]
        if not L: return espn_res(x)
        e=max(L,key=lambda e:difflib.SequenceMatcher(None,norm(e['HomeTeam']),norm(x['home'])).ratio()+difflib.SequenceMatcher(None,norm(e['AwayTeam']),norm(x['away'])).ratio())
        return [int(e['HomeTeamScore']),int(e['AwayTeamScore'])]
    if nb.empty: return None
    d=pd.Timestamp(x['utc']).tz_convert('America/New_York').strftime('%a, %b %d, %Y')
    r=nb[(nb.Date==d)&(nb['Home/Neutral']==x['home'])&(nb['Visitor/Neutral']==x['away'])&nb['PTS'].notna()]
    return None if r.empty else [int(r['PTS.1'].iloc[0]),int(r['PTS'].iloc[0])]
def settle(m,s,line,o,hs,as_):
    """回傳每 1 單位的盈虧（支援四分一盤）"""
    if m=='勝負':
        w={'主勝':hs>as_,'客勝':as_>hs,'和':hs==as_}[s];return o-1 if w else -1.
    if m=='讓球': base=(hs-as_) if s=='主' else (as_-hs)
    else: base=(hs+as_) if s=='大' else -(hs+as_)
    ln=float(line) if m=='讓球' else (-float(line) if s=='大' else float(line))
    q=round(ln*4)%2==1;parts=[ln-.25,ln+.25] if q else [ln];t=0
    for h in parts:
        d=base+h;t+=(o-1 if d>1e-9 else -1. if d<-1e-9 else 0.)/len(parts)
    return round(t,4)
for k,x in T['matches'].items():
    if x['res'] is None and ts(x['utc'])<now-dt.timedelta(hours=2):
        r=result(x)
        if r: x['res']=r
    if x['res']:
        for r in x['mkts']:
            r['pnl']=settle(r['m'],r['s'],r['line'],r['o'],*x['res'])
            if r.get('qo'): r['qpnl']=settle(r['m'],r['s'],r['line'],r['qo'],*x['res'])
for pk,p in T['parlays'].items():
    rs=[]
    for l in p['legs']:
        x=T['matches'].get(l['k'])
        if not x or not x['res']: rs=None;break
        rs.append(settle(l['m'],l['s'],l['line'],l['o'],*x['res']))
    if rs is not None:
        # 串關：每關以 (1+pnl) 為回報倍數（贏=o，輸=0，走=1，半贏/半輸按比例）
        mult=1.
        for r_ in rs: mult*=max(0.,1+r_)
        p['pnl']=round(mult-1,4);p['legs_pnl']=rs
json.dump(T,open('track.json','w'),ensure_ascii=False,separators=(',',':'))
# ---------- 3) picks per source, compact for site ----------
picks=[]  # [key, source, m, s, line, o, prob, pnl or None]
for k,x in T['matches'].items():
    by={}
    for r in x['mkts']: by.setdefault(r['m'],[]).append(r)
    for mk,rs in by.items():
        top=max(rs,key=lambda r:r['ps'] or 0);fav=max(rs,key=lambda r:r['pm'] or 0)
        picks.append([k,'模型首選',mk,top['s'],top['line'],top['o'],top['ps'],top.get('pnl')])
        picks.append([k,'莊家熱門',mk,fav['s'],fav['line'],fav['o'],fav['pm'],fav.get('pnl')])
        for r in rs:
            if r.get('ev') is not None and r['ev']>=.03 and (r.get('ag') or 0)>=-(-(r.get('n') or 0)//2):
                picks.append([k,'模型值博',mk,r['s'],r['line'],r['o'],r['ps'],r.get('pnl')])
    clv=lambda a,b:round(a/b-1,4) if a and b else None
    d=(x.get('ai') or {}).get('dog') or {}
    for r in x['mkts']:
        if r.get('qo'):
            av=d.get('view') if d.get('s')==r['s'] and d.get('m')==r['m'] else None
            picks.append([k,'冷門細注',r['m'],r['s'],r['line'],r['qo'],r['ps'],r.get('qpnl'),av,clv(r['qo'],r['o']),r.get('qev')])
    if d.get('view')=='值博' and d.get('o'):
        r=next((r for r in x['mkts'] if r['m']==d['m'] and r['s']==d['s']),None)
        if r: picks.append([k,'AI 冷門值博',r['m'],r['s'],r['line'],d['o'],d.get('ps'),None if not x['res'] else settle(r['m'],r['s'],r['line'],d['o'],*x['res']),None,clv(d['o'],r['o'])])
    if x.get('ai'):
        for l in x['ai'].get('lean') or []:
            r=next((r for r in x['mkts'] if r['m']==l['m'] and r['s']==l['s']),None)
            if r: picks.append([k,'AI 傾向',r['m'],r['s'],r['line'],r['o'],r.get('ps'),r.get('pnl'),l.get('conf')])  # 概率用模型對同一邊嘅勝率，方便同其他來源按勝率分組比較
import math
def _ll(p,i): return -math.log(max(1e-6,p[i]))
AR={}
for k,x in T['matches'].items():
    a=x.get('ai') or {};r=x.get('res')
    if not r: continue
    nba=x['sp']=='nba';hs,as_=r;i=(0 if hs>as_ else 1) if nba else (0 if hs>as_ else 1 if hs==as_ else 2)
    w={z['s']:z for z in x['mkts'] if z['m']=='勝負'}
    keys=['主勝','客勝'] if nba else ['主勝','和','客勝']
    if not all(s_ in w for s_ in keys): continue
    pm=[w[s_]['pm'] or 0 for s_ in keys];sm=sum(pm) or 1;pm=[v/sm for v in pm]
    ps=[w[s_]['ps'] or 0 for s_ in keys];sp_=sum(ps) or 1;ps=[v/sp_ for v in ps]
    ents=[]
    if a.get('p3' if not nba else 'ml'): ents.append(('Gemini',a))
    for nm,v in (a.get('arena') or {}).items(): ents.append((nm,v))
    for nm,v in ents:
        p=v.get('ml' if nba else 'p3')
        if not p or len(p)!=len(keys): continue
        t=AR.setdefault(nm,{'n':0,'ll':0.,'llm':0.,'lls':0.,'hit':0,'ln':0,'lw':0,'lp':0.,'dn':0,'dp':0.,'dc':0.,'dcn':0})
        t['n']+=1;t['ll']+=_ll(p,i);t['llm']+=_ll(pm,i);t['lls']+=_ll(ps,i);t['hit']+=int(max(range(len(p)),key=lambda j:p[j])==i)
        for l in v.get('lean') or []:
            z=next((z for z in x['mkts'] if z['m']==l['m'] and z['s']==l['s']),None)
            if z and z.get('pnl') is not None: t['ln']+=1;t['lp']+=z['pnl'];t['lw']+=z['pnl']>0
        d=v.get('dog') or {}
        if d.get('view')=='值博':
            z=w.get(d.get('s') if d.get('s') in w else ('和' if '和' in str(d.get('s')) else '客勝' if '客' in str(d.get('s')) else '主勝'))
            o=d.get('o') or (z and z['o'])
            if z and o:
                t['dn']+=1;t['dp']+=settle('勝負',z['s'],None,o,hs,as_)
                if z.get('o'): t['dc']+=o/z['o']-1;t['dcn']+=1
arena_out=[{'name':nm,'n':t['n'],'ll':round(t['ll']/t['n'],4),'llm':round(t['llm']/t['n'],4),'lls':round(t['lls']/t['n'],4),'hit':round(t['hit']/t['n'],4),
    'ln':t['ln'],'lroi':round(t['lp']/t['ln'],4) if t['ln'] else None,'lhit':round(t['lw']/t['ln'],4) if t['ln'] else None,'dn':t['dn'],'droi':round(t['dp']/t['dn'],4) if t['dn'] else None,'dclv':round(t['dc']/t['dcn'],4) if t['dcn'] else None} for nm,t in AR.items() if t['n']]
OLD={'Qwen','Qwen Max','Claude','DeepSeek','GLM'}  # 已停用嘅 AI
arena_out=[r for r in arena_out if r['name'] not in OLD]
arena_out.sort(key=lambda r:r['ll'])
# 早分析 vs 重做（瞓前／臨場）：只計有重做過嘅已完場場次
EL={}
for k,x in T['matches'].items():
    a=x.get('ai') or {};a0=x.get('ai0') or {};r=x.get('res')
    if not r or not a0 or not a.get('asof') or a0.get('asof')==a.get('asof'): continue
    nba=x['sp']=='nba';hs,as_=r;i=(0 if hs>as_ else 1) if nba else (0 if hs>as_ else 1 if hs==as_ else 2)
    w={z['s']:z for z in x['mkts'] if z['m']=='勝負'};keys=['主勝','客勝'] if nba else ['主勝','和','客勝']
    if not all(s_ in w for s_ in keys): continue
    pm=[w[s_]['pm'] or 0 for s_ in keys];sm=sum(pm) or 1;pm=[v/sm for v in pm]
    p0=a0.get('ml' if nba else 'p3');p1=a.get('ml' if nba else 'p3')
    if not p0 or not p1 or len(p0)!=len(keys) or len(p1)!=len(keys): continue
    for g in('全部',{'bed':'瞓前','late':'臨場'}.get(a.get('stage'),'臨場')):
        t=EL.setdefault(g,{'n':0,'ll0':0.,'ll1':0.,'llm':0.,'h0':0,'h1':0,'l0':0,'p0':0.,'l1':0,'p1':0.,'chg':0,'cw0':0,'cw1':0})
        t['n']+=1;t['ll0']+=_ll(p0,i);t['ll1']+=_ll(p1,i);t['llm']+=_ll(pm,i)
        t['h0']+=int(max(range(len(p0)),key=lambda j:p0[j])==i);t['h1']+=int(max(range(len(p1)),key=lambda j:p1[j])==i)
        L0={(l.get('m'),l.get('s')) for l in a0.get('lean') or []};L1={(l.get('m'),l.get('s')) for l in a.get('lean') or []}
        for L,c,q in((L0,'l0','p0'),(L1,'l1','p1')):
            for mk,sd in L:
                z=next((z for z in x['mkts'] if z['m']==mk and z['s']==sd),None)
                if z and z.get('pnl') is not None: t[c]+=1;t[q]+=z['pnl']
        if L0!=L1:
            t['chg']+=1
            for L,c in((L0,'cw0'),(L1,'cw1')):
                for mk,sd in L:
                    z=next((z for z in x['mkts'] if z['m']==mk and z['s']==sd),None)
                    if z and (z.get('pnl') or 0)>0: t[c]+=1;break
el_out={g:{'n':t['n'],'ll0':round(t['ll0']/t['n'],4),'ll1':round(t['ll1']/t['n'],4),'llm':round(t['llm']/t['n'],4),'h0':round(t['h0']/t['n'],4),'h1':round(t['h1']/t['n'],4),
    'l0':t['l0'],'r0':round(t['p0']/t['l0'],4) if t['l0'] else None,'l1':t['l1'],'r1':round(t['p1']/t['l1'],4) if t['l1'] else None,'chg':t['chg'],'cw0':t['cw0'],'cw1':t['cw1']} for g,t in EL.items() if t['n']}
# 冷門：AI 有冇幫到？（模型冷門按 AI 意見分組比較）
def st(L):
    L=[p for p in L if p[7] is not None];n=len(L)
    if not n: return {'n':0}
    w=sum(1 for p in L if p[7]>0);c=[p[9] for p in L if p[9] is not None]
    return {'n':n,'hit':round(w/n,4),'roi':round(sum(p[7] for p in L)/n,4),'clv':round(sum(c)/len(c),4) if c else None,'beat':round(sum(1 for v in c if v>0)/len(c),4) if c else None}
dg=[p for p in picks if p[1]=='冷門細注'];A_=st(dg);Y=st([p for p in dg if p[8]=='值博']);N_=st([p for p in dg if p[8] in('不值博','不確定')])
dec='insufficient'
if Y['n']>=100 and A_['n']>=100:
    dec='ai_helps' if Y['roi']-A_['roi']>=.05 and (Y.get('clv') or 0)>(A_.get('clv') or 0) else 'ai_no_help'
dogl={'all':A_,'ai_yes':Y,'ai_no':N_,'ai_only':st([p for p in picks if p[1]=='AI 冷門值博']),'decision':dec}
# 今日精選（勝率 50%+、EV 正數）：AI 同意 vs 唔同意
def _sd(t): return 'h' if '主' in t else 'a' if '客' in t else t
def aip(sp,v,r):
    if r['m']=='勝負':
        p=v.get('ml' if sp=='nba' else 'p3');ix=({'主勝':0,'客勝':1} if sp=='nba' else {'主勝':0,'和':1,'客勝':2}).get(r['s'])
        return p[ix] if p and ix is not None and ix<len(p) else None
    ou=v.get('ou') or {}
    if r['m']=='大小' and ou.get('line')==r['line'] and ou.get('over') is not None: return ou['over'] if r['s']=='大' else 1-ou['over']
    return None
import aiscore as _as
def _live(x,nm,v):  # 計票用：唔計舊 AI、輪換挑戰（obs），同埋 12/15 起人手停用嘅 AI
    return nm not in OLD and not v.get('obs') and not (nm in _as.CUT and x['utc']>='2026-12-13T16:00:00Z')
def votes(x,r):
    a=x.get('ai') or {};E=([a] if a else [])+[v for nm,v in (a.get('arena') or {}).items() if _live(x,nm,v)];E=[v for v in E if not v.get('nd')];y=n=0
    hv=lambda m:m in('勝負','讓球')
    for v in E:
        L=v.get('lean') or [];p=aip(x['sp'],v,r)
        if p is not None and r.get('ps') is not None and abs(p-r['ps'])<.006 and not v.get('ind'): pass
        elif p is not None and r.get('o'): y+=p*r['o']>1;n+=p*r['o']<=1
        elif any((l.get('m')==r['m'] and l.get('s')==r['s']) or (hv(l.get('m')) and hv(r['m']) and _sd(l.get('s',''))==_sd(r['s']) and len(_sd(r['s']))==1) for l in L): y+=1
        elif any(l.get('m')==r['m'] or (hv(l.get('m')) and hv(r['m'])) for l in L): n+=1
    return y,n,len(E)
def dedup(E):
    """概率完全一樣嘅 AI 當一票（第一個保留）；資料不足（nd）嘅唔計"""
    seen=set();out=[]
    for v in E:
        if v.get('nd'): continue
        p=v.get('p3') or v.get('ml');k=json.dumps(p) if p else None
        if k and k in seen: continue
        if k: seen.add(k)
        out.append(v)
    return out
def vetoed(x,m,s):
    """AI 否決：Gemini（有上網）否決，或者一半或以上 AI 否決，而且要有具體事實（flags）"""
    a=x.get('ai') or {};E=([a] if a else [])+[v for nm,v in (a.get('arena') or {}).items() if _live(x,nm,v)]
    E=dedup(E)
    hit=lambda v:any(f.get('ok',True) for f in (v.get('flags') or [])) and any(z.get('m')==m and z.get('s')==s for z in (v.get('veto') or []))
    return int(bool(E) and (hit(a) or 2*sum(hit(v) for v in E)>=len(E)))
PA={'yes':[],'no':[],'none':[]}
for k,x in T['matches'].items():
    for r in x['mkts']:
        if (r.get('ps') or 0)>=.5 and (r.get('ev') or -1)>0 and r.get('o'):
            y,n,t=votes(x,r);g='none' if not t else 'yes' if y>n else 'no'
            PA[g].append([k,g,r['m'],r['s'],r['line'],r['o'],r['ps'],r.get('pnl'),None,None])
pkai={g:st(L) for g,L in PA.items()}
# 每日精選回顧：pk_hist.json（pk_drop.py 記低每場入過今日精選頭 6 名、期望值正數時嘅選項同賠率），按晚（香港時間，06:00 前算前一晚）分組
XPR={}
PH=json.load(open('pk_hist.json',encoding='utf-8')) if os.path.exists('pk_hist.json') else {}
PD={}
for k,h in PH.items():
    x=T['matches'].get(k)
    C=[z for z in x['mkts'] if z['m']==h['m'] and z['s']==h['s']] if x else []
    r=min(C,key=lambda z:abs((z.get('line') or 0)-(h.get('line') or 0))) if C else None
    pl=round(settle(h['m'],h['s'],h.get('line'),h['o'],*x['res']),4) if x and x.get('res') else None;g='none';y=t=0
    if r:
        y,n,t=votes(x,dict(r,o=h['o'],ps=h['ps']));g='none' if not t else 'yes' if y>n else 'no'
    d=(dt.datetime.fromisoformat(h['utc'].replace('Z','+00:00'))+dt.timedelta(hours=2)).strftime('%Y-%m-%d')
    X=((x or {}).get('ai') or {}).get('xp') or {}
    if d>='2026-12-14' and k.startswith('football') and X.get('news') and r:
        oa=next((q['o'] for q in X.get('odds') or [] if q['m']==h['m'] and q['s']==h['s'] and (q.get('line') or 0)==(h.get('line') or 0)),None)
        cl=round(oa/r['o']-1,4) if oa and r.get('o') else None  # 正數＝分析嗰陣嘅賠率好過收盤
        hv=lambda v:any(f.get('ok') for f in (v.get('flags') or [])) and any(q.get('m')==h['m'] and q.get('s')==h['s'] for q in (v.get('veto') or []))
        for arm,v in (('news',X.get('news') or {}),('data',X.get('data') or {}),('both',(x or {}).get('ai') or {})):
            if v.get('err'): continue
            XPR.setdefault(arm,{'veto':[],'pass':[]})['veto' if hv(v) else 'pass'].append([k,arm,h['m'],h['s'],h.get('line'),h['o'],h['ps'],pl,None,cl])
    PD.setdefault(d,[]).append([k,h['m'],h['s'],h.get('line'),h['o'],h['ps'],h['ev'],pl,g,y,t,vetoed(x,h['m'],h['s']) if x else 0,n if r else 0])
pkday={d:sorted(L,key=lambda z:-z[6]) for d,L in sorted(PD.items())[-30:]}
# 每週健康報告：近 7 日 vs 全部
def _hw(days):
    lim=now-dt.timedelta(days=days) if days else None
    X=[x for x in T['matches'].values() if x.get('res') and (lim is None or ts(x['utc'])>=lim)]
    out={'n_match':len(X)}
    for sp in ('football','nba'):
        S=['主勝','和','客勝'] if sp=='football' else ['主勝','客勝'];A=[];M=[];Y=[]
        for x in X:
            if x['sp']!=sp: continue
            w={r['s']:r for r in x['mkts'] if r['m']=='勝負'}
            if not all(s in w and w[s].get('ps') is not None and w[s].get('pm') is not None for s in S): continue
            hs,as_=x['res'];i=(0 if hs>as_ else 1) if sp=='nba' else (0 if hs>as_ else 1 if hs==as_ else 2)
            p=[w[s]['ps'] for s in S];q=[w[s]['pm'] for s in S];sp_=sum(p) or 1;sq=sum(q) or 1
            A.append([v/sp_ for v in p]);M.append([v/sq for v in q]);Y.append(i)
        if Y:
            f=lambda P:(round(-sum(math.log(max(1e-6,P[j][Y[j]])) for j in range(len(Y)))/len(Y),4),round(sum(sum((P[j][k]-(k==Y[j]))**2 for k in range(len(S))) for j in range(len(Y)))/len(Y),4))
            (a1,a2),(m1,m2)=f(A),f(M);out[sp]={'n':len(Y),'ll':a1,'br':a2,'llm':m1,'brm':m2}
    B=[]
    for x in X:
        for r in x['mkts']:
            if r['m'] in('勝負','大小') and r.get('ps') and r['ps']>=.5 and r.get('pnl') not in (None,0): B.append((r['ps'],r['pnl']>0))
    out['cal']=[{'bin':f'{int(lo*100)}–{min(100,int(hi*100))}%','n':len(z),'stated':round(sum(p for p,_ in z)/len(z),4),'actual':round(sum(w for _,w in z)/len(z),4)} for lo,hi in((.5,.55),(.55,.6),(.6,.7),(.7,1.01)) for z in [[b for b in B if lo<=b[0]<hi]] if z]
    C=[p[9] for p in picks if len(p)>9 and p[9] is not None and p[1] in('模型首選','模型值博','冷門細注','AI 傾向') and (lim is None or ts(T['matches'][p[0]]['utc'])>=lim)]
    out['clv']={'n':len(C),'avg':round(sum(C)/len(C),4),'beat':round(sum(c>0 for c in C)/len(C),4)} if C else {'n':0}
    seq=[z[7] for d,L in sorted(pkday.items()) if lim is None or d>=(lim+dt.timedelta(hours=8)).strftime('%Y-%m-%d') for z in L if z[7] is not None]
    cum=pk_=dd=0.
    for v in seq: cum+=v;pk_=max(pk_,cum);dd=max(dd,pk_-cum)
    out['pk']={'n':len(seq),'pnl':round(cum,2),'roi':round(cum/len(seq),4) if seq else None,'dd':round(dd,2),'hit':round(sum(v>0 for v in seq)/len(seq),4) if seq else None}
    return out
health_wk={'d7':_hw(7),'all':_hw(0)}
# AI 同意分組：同「每日精選回顧」一樣，只計真正入過今日精選嘅選項（第一次入榜嗰陣嘅賠率同 AI 意見）
pkai={g:st([[z[0],g,z[1],z[2],z[3],z[4],z[5],z[7],None,None] for L in pkday.values() for z in L if z[8]==g]) for g in('yes','no','none')}
pkai['veto']=st([[z[0],'v',z[1],z[2],z[3],z[4],z[5],z[7],None,None] for d,L in pkday.items() if d>='2026-12-14' for z in L if len(z)>11 and z[11]]);pkai['pass']=st([[z[0],'p',z[1],z[2],z[3],z[4],z[5],z[7],None,None] for d,L in pkday.items() if d>='2026-12-14' for z in L if not(len(z)>11 and z[11])])  # 新版 AI（搵錯員）由 12/13 開始
# 版本：新版 v2 由 12/14 起計；舊版 v1（12/13）保留作對照，唔加埋
pkai['ver']={'v':'v2','from':'2026-12-14','chg':['擂台只留 GPT Astra 同 GPT（停用 DeepSeek Pro、Gemini Pro、Grok、Claude Sonnet）','香港時間 23:00–08:00 唔做擂台','「只揀呢幾注」優先做擂台','擂台每月 ¥100 預算（過咗出通知問你）','上網搵資料試驗分開記錄']}
_v1=lambda f:st([[z[0],'v',z[1],z[2],z[3],z[4],z[5],z[7],None,None] for d,L in pkday.items() if d=='2026-12-13' for z in L if len(z)>11 and f(z)])
try: _snap=json.load(open('v1_snapshot.json',encoding='utf-8'))
except Exception: _snap={}
pkai['v1']=dict(_snap,veto=_v1(lambda z:z[11]),pass_=_v1(lambda z:not z[11]))
pkai['xp']={arm:{g:st(L) for g,L in G.items()} for arm,G in XPR.items()}
# 上網試驗 log loss：同一批場，只睇數據 vs 兩樣一齊 vs 市場
_XL={'data':[0,0.],'both':[0,0.],'mkt':[0,0.]}
for k,x in T['matches'].items():
    a=x.get('ai') or {};X=a.get('xp') or {};r=x.get('res');pd_=(X.get('data') or {}).get('p3')
    if x['sp']!='football' or not r or not pd_ or not a.get('p3'): continue
    w={z['s']:z.get('pm') for z in x['mkts'] if z['m']=='勝負'};pm=[w.get(q) for q in('主勝','和','客勝')]
    if None in pm: continue
    i=0 if r[0]>r[1] else 1 if r[0]==r[1] else 2
    for nm,p in(('data',pd_),('both',a['p3']),('mkt',pm)):
        sm=sum(p) or 1;_XL[nm][0]+=1;_XL[nm][1]+=-math.log(max(1e-6,p[i]/sm))
pkai['xp_ll']={nm:{'n':v[0],'ll':round(v[1]/v[0],4) if v[0] else None} for nm,v in _XL.items()}  # 上網試驗：只睇新聞／只睇數據／兩樣一齊，各自否決同冇否決
# 三組分開（改版 12/14 起：主 AI＋GPT Astra＋GPT，同舊 7 票分開；只計有 AI 分析嘅場次）：支持＝同意多過反對；冇表態＝兩邊一樣多（通常全部冇講）；多數反對＝反對多過同意
_g3=lambda z:'sup' if z[9]>z[12] else 'opp' if z[12]>z[9] else 'neu'
for g in('sup','neu','opp'):
    pkai[g]=st([[z[0],g,z[1],z[2],z[3],z[4],z[5],z[7],None,None] for d,L in pkday.items() if d>='2026-12-14' for z in L if len(z)>12 and z[10] and _g3(z)==g])
import aiscore
try: aiscore_out=aiscore.run(T,pkday,OLD,now)
except Exception as e: print('aiscore fail',repr(e)[:200]);aiscore_out=None
pkai['decision']='insufficient' if min(pkai['yes']['n'],pkai['no']['n'])<100 else ('ai_helps' if pkai['yes']['roi']-pkai['no']['roi']>=.05 else 'ai_no_help')
# ---------- CLV（收盤價比較）----------
def clvst(L):
    L=[v for v in L if v is not None];n=len(L)
    return {'n':n,'avg':round(sum(L)/n,4),'beat':round(sum(1 for v in L if v>0)/n,4),'lose':round(sum(1 for v in L if v<0)/n,4)} if n else {'n':0}
CG={'值博':[],'精選':[],'AI':[],'全部':[]};EL=[];LC=[];CR=[]
for k,x in T['matches'].items():
    if ts(x['utc'])>now: continue
    lean={(l.get('m'),l.get('s')) for l in ((x.get('ai') or {}).get('lean') or [])}
    for r in x['mkts']:
        ao,c=r.get('ao'),r.get('o')
        if not(ao and c): continue
        v=round(ao/c-1,4);CG['全部'].append(v)
        tag=[]
        if r.get('av'): CG['值博'].append(v);tag.append('值博')
        if (r.get('aps') or 0)>=.5 and (r.get('aev') or -1)>0: CG['精選'].append(v);tag.append('精選')
        if (r['m'],r['s']) in lean: CG['AI'].append(v);tag.append('AI')
        if tag:
            if r.get('lo'): EL.append(round(ao/r['lo']-1,4));LC.append(round(r['lo']/c-1,4))
            CR.append([k,r['m'],r['s'],r['line'],ao,r.get('lo'),c,v,'/'.join(tag)])
CR.sort(key=lambda z:T['matches'][z[0]]['utc'],reverse=True)
# 每個盤口嘅結論：用精選條件（分析時勝率 50%+、EV 正數）嘅選項，計命中、回報、CLV，同模型 vs 莊家嘅對數損失。
# 夠 100 注先判斷；回報同 CLV 都係負數就停止喺精選推介呢個盤口。
VD={}
for k,x in T['matches'].items():
    if not x.get('res'): continue
    for r in x['mkts']:
        g=VD.setdefault(f"{x['sp']}|{r['m']}",{'P':[],'C':[],'L':[]})
        if r.get('pnl') not in (None,0) and r.get('ps') and r.get('pm') and 0<r['pm']<1 and 0<r['ps']<1:
            w=r['pnl']>0;g['L'].append((-math.log(r['ps'] if w else 1-r['ps']),-math.log(r['pm'] if w else 1-r['pm'])))
# 注數、命中、回報、CLV 用「每日精選回顧」同一批：真正入過精選嘅選項，用入榜賠率；CLV = 入榜賠率對收市去水勝率
for d_,Lz in pkday.items():
    for z in Lz:
        x=T['matches'].get(z[0])
        if not x or z[7] is None: continue
        g=VD.setdefault(f"{x['sp']}|{z[1]}",{'P':[],'C':[],'L':[]});g['P'].append(z[7])
        C_=[r for r in x['mkts'] if r['m']==z[1] and r['s']==z[2] and r.get('o')]
        if C_:
            r=min(C_,key=lambda r:abs((r.get('line') or 0)-(z[3] or 0)))
            if abs((r.get('line') or 0)-(z[3] or 0))<1e-9 and r.get('pm'): g['C'].append(z[4]*r['pm']-1)  # 入榜賠率 × 收市去水勝率 − 1
verdict={}
for key,g in VD.items():
    P,C,L=g['P'],g['C'],g['L'];n=len(P)
    v={'n':n,'need':100,'hit':round(sum(p>0 for p in P)/n,4) if n else None,'roi':round(sum(P)/n,4) if n else None,
       'clv':round(sum(C)/len(C),4) if C else None,'ll':round(sum(a for a,_ in L)/len(L),4) if L else None,'llm':round(sum(b for _,b in L)/len(L),4) if L else None,'nl':len(L)}
    if n<100: v['st']='wait'
    elif (v['roi'] or 0)<0 and (v['clv'] if v['clv'] is not None else -1)<0: v['st']='off'
    elif (v['roi'] or 0)>0 and (v['clv'] or 0)>0: v['st']='good'
    else: v['st']='mixed'
    verdict[key]=v
clv_out={'g':{g:clvst(L) for g,L in CG.items()},'early_late':clvst(EL),'late_close':clvst(LC),'recent':CR[:30],
         'since':min((r['at'] for x in T['matches'].values() for r in x['mkts'] if r.get('at')),default=None)}
D['track']={'aiscore':aiscore_out,'el':el_out,'clv':clv_out,'arena':arena_out,'dogl':dogl,'pkai':pkai,'pkday':pkday,'verdict':verdict,'health_wk':health_wk,'since':T['since'],'matches':{k:{kk:x[kk] for kk in('sp','utc','lg','home','away','res','snap')} for k,x in T['matches'].items()},
            'picks':picks,'parlays':[dict(p,k=pk) for pk,p in T['parlays'].items()]}
open('data.json','w').write(json.dumps(D,ensure_ascii=False).replace('NaN','null'))
st=sum(1 for x in T['matches'].values() if x['res']);print('track matches',len(T['matches']),'settled',st,'picks',len(picks),'parlays',len(T['parlays']))
