"""實盤追蹤：每次運行時，為未開賽且已有賠率的場次保存最新賽前快照（開賽後即凍結），
並用賽果自動結算。輸出 track.json（完整記錄）並把摘要寫入 data.json。"""
import json,os,glob,difflib,datetime as dt,unicodedata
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
        T['matches'][key(sp,m)]={'sp':sp,'utc':m['utc'],'lg':m.get('lg','NBA'),'home':m['home'],'away':m['away'],'snap':now.strftime('%Y-%m-%dT%H:%MZ'),
            'mkts':[{k:r.get(k) for k in('m','s','line','o','pm','ps','ev','ag','n')} for r in m['mkts'] if r.get('o')],
            'ai':({k:m['ai'].get(k) for k in('lean','p3','ml','ou','by')} if m.get('ai') else None),'res':None}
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
def result(x):
    if x['sp']=='football':
        L=[e for e in fx.get(x['lg'],[]) if e['DateUtc'][:16].replace(' ','T')==x['utc'][:16] and e.get('HomeTeamScore') is not None]
        if not L: return None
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
        for r in x['mkts']: r['pnl']=settle(r['m'],r['s'],r['line'],r['o'],*x['res'])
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
    if x.get('ai'):
        for l in x['ai'].get('lean') or []:
            r=next((r for r in x['mkts'] if r['m']==l['m'] and r['s']==l['s']),None)
            if r: picks.append([k,'AI 傾向',r['m'],r['s'],r['line'],r['o'],None,r.get('pnl'),l.get('conf')])
D['track']={'since':T['since'],'matches':{k:{kk:x[kk] for kk in('sp','utc','lg','home','away','res','snap')} for k,x in T['matches'].items()},
            'picks':picks,'parlays':[dict(p,k=pk) for pk,p in T['parlays'].items()]}
open('data.json','w').write(json.dumps(D,ensure_ascii=False).replace('NaN','null'))
st=sum(1 for x in T['matches'].values() if x['res']);print('track matches',len(T['matches']),'settled',st,'picks',len(picks),'parlays',len(T['parlays']))
