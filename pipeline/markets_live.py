import zlib
import time
import os
# ---------- live odds + recommendations ----------
H_={'User-Agent':'Mozilla/5.0'};SS=requests.Session();SS.headers.update(H_)
def gj(u):
    for _ in range(3):
        try:
            r=SS.get(u,timeout=25)
            if r.status_code==200: return r.json()
        except Exception: pass
    return None
def amer(x):
    try: return dec(x['close']['odds'])
    except Exception:
        for k in('open','current'):
            try: return dec(x[k]['odds'])
            except Exception: pass
    return None
def lnum(x):
    for k in('close','open','current'):
        try: return float(str(x[k]['line']).replace('o','').replace('u','').replace('+',''))
        except Exception: pass
    return None
def parse_odds(c):
    o=(c.get('odds') or [None])[0]
    if not o: return None
    ml=o.get('moneyline') or {};ps=o.get('pointSpread') or {};to=o.get('total') or {}
    return dict(prov=(o.get('provider') or {}).get('name'),h=amer(ml.get('home',{})),d=amer(ml.get('draw',{})),a=amer(ml.get('away',{})),
        hl=lnum(ps.get('home',{})),ho=amer(ps.get('home',{})),ao=amer(ps.get('away',{})),tl=lnum(to.get('over',{})) or o.get('overUnder'),oo=amer(to.get('over',{})),uo=amer(to.get('under',{})))
ESP={e:c for c,z,e,_ in FBL}
def fetch_fb(a):
    lg,d=a;j=gj(f'https://site.api.espn.com/apis/site/v2/sports/soccer/{lg}/scoreboard?dates={d:%Y%m%d}')
    out=[]
    for e in (j or {}).get('events',[]):
        c=e['competitions'][0]
        if e['status']['type']['state']!='pre': continue
        h=[t for t in c['competitors'] if t['homeAway']=='home'][0]['team']['displayName'];a_=[t for t in c['competitors'] if t['homeAway']=='away'][0]['team']['displayName']
        out.append(dict(id=e['id'],slug=lg,code=ESP[lg],date=e['date'],home=h,away=a_,odds=parse_odds(c)))
    return out
days=[(TODAY+pd.Timedelta(days=i)).date() for i in range(-1,17)]
with ThreadPoolExecutor(8) as ex: fres=[x for l in ex.map(fetch_fb,[(lg,d) for lg in ESP for d in days]) for x in l]
fbo={}
for x in fres: fbo[x['id']]=x
def fmap(code,t):
    teams=sorted({tt for (l,tt) in fb.elo if l==code and fb.prev.get((l,tt))==FBS})
    if t in OV: return OV[t]
    if t in teams: return t
    c=difflib.get_close_matches(norm(t),[norm(x) for x in teams],1,0.5)
    return [x for x in teams if norm(x)==c[0]][0] if c else None
FO={};FID={}
for x in fbo.values():
    h,a=fmap(x['code'],x['home']),fmap(x['code'],x['away'])
    if h and a: FO[(LGN[x['code']],h,a)]=x['odds'];FID[(LGN[x['code']],h,a)]=[x['slug'],x['id']]
print('espn football events',len(fbo),'mapped',len(FO),'fixtures',len(fxo),'with odds',sum(1 for f in fxo if FO.get((f['lg'],f['home'],f['away']))))
def fetch_nba(d):
    j=gj(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={d:%Y%m%d}&limit=50');out=[]
    for e in (j or {}).get('events',[]):
        c=e['competitions'][0]
        if e['status']['type']['state']!='pre': continue
        h=[t for t in c['competitors'] if t['homeAway']=='home'][0]['team']['displayName'];a_=[t for t in c['competitors'] if t['homeAway']=='away'][0]['team']['displayName']
        out.append(dict(id=e['id'],date=e['date'],home=NMAP.get(h,h),away=NMAP.get(a_,a_),odds=parse_odds(c)))
    return out
with ThreadPoolExecutor(8) as ex: nres=[x for l in ex.map(fetch_nba,[(TODAY+pd.Timedelta(days=i)).date() for i in range(-1,12)]) for x in l]
NO={}
for x in nres: NO[(x['home'],x['away'],etd(x['date']).strftime('%Y-%m-%d'))]=x
print('espn nba events',len(nres),'with odds',sum(1 for x in nres if x['odds'] and x['odds']['h']))
# injuries
inj={};injraw={}
ij=gj('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries')
for t in (ij or {}).get('injuries',[]):
    nm=NMAP.get(t['displayName'],t['displayName']);L=[]
    for q in t.get('injuries',[]):
        st=q.get('status','');L.append(dict(n=q['athlete']['displayName'],st=st,d=(q.get('shortComment') or '')[:90],dt=(q.get('date') or '')[:10]))
    rank={'Out':0,'Doubtful':1,'Questionable':2,'Day-To-Day':3}
    L.sort(key=lambda z:rank.get(z['st'],4));inj[nm]=L[:8]
    injraw[nm]=t.get('injuries',[])
print('injury teams',len(inj))
# ---------- 多莊家賠率 ----------
def _f(x):
    try:
        v=float(x);return v if v>1 else None
    except Exception: return None
FXB={}
try:
    _fx=pd.read_csv('fixtures.csv',encoding='utf-8-sig')
    for _,r in _fx[_fx.Div.isin(list(LGN))].iterrows():
        g=lambda c:_f(r.get(c+'C') if pd.notna(r.get(c+'C')) else r.get(c)) if (c in r or c+'C' in r) else None
        rows=[]
        for c,nm in (('B365','Bet365'),('BW','Bet&Win'),('BV','BetVictor'),('BFD','Betfred'),('PP','Paddy Power'),('SKB','Sky Bet'),('PS','Pinnacle'),('BFE','Betfair 交易所'),('Max','最高價'),('Avg','平均價')):
            ml=[g(c+'H'),g(c+'D'),g(c+'A')];row={'b':nm}
            if all(ml): row['ml']=ml
            ov,un=g(c+'>2.5'),g(c+'<2.5')
            if ov and un: row['tot']=[2.5,ov,un]
            ah=r.get('AHCh') if pd.notna(r.get('AHCh')) else r.get('AHh');hh,aa=g(c+'AHH'),g(c+'AHA')
            if pd.notna(ah) and hh and aa: row['sp']=[float(ah),hh,aa]
            if len(row)>1: rows.append(row)
        if rows: FXB[(LGN[r.Div],r.HomeTeam,r.AwayTeam)]=rows
except Exception as e: print('fixtures books error',e)
print('football-data books for',len(FXB),'matches')
OAPI={}
try:
    _oa=json.load(open('odds_api.json')) if os.path.exists('odds_api.json') else {'sports':{}}
    from odds_api import CODE as _sk
    for sk,v in _oa.get('sports',{}).items():
        if time.time()-v.get('t',0)>30*3600: continue   # 太舊嘅賠率唔用
        for e in v.get('events',[]):
            if sk=='basketball_nba': key=('nba',NMAP.get(e['home'],e['home']),NMAP.get(e['away'],e['away']),etd(e['t']).strftime('%Y-%m-%d'))
            else:
                c=_sk.get(sk);h,a=(fmap(c,e['home']),fmap(c,e['away'])) if c else (None,None)
                if not(h and a): continue
                key=(LGN[c],h,a)
            bks=[]
            for b in e['books']:
                b=dict(b)
                if sk=='basketball_nba' and b.get('ml'): b['ml']=[b['ml'][0],b['ml'][2]]
                if b.get('ml') and not all(b['ml']): b.pop('ml')
                bks.append(b)
            OAPI[key]=bks
    OAPI_T={k:v.get('t') for k,v in _oa.get('sports',{}).items()};OAPI_REM=_oa.get('remaining')
except Exception as e: print('odds api load error',e);OAPI_T={};OAPI_REM=None
print('odds api events',len(OAPI))
def espn_row(o,prov,nba=False):
    if not o: return None
    row={'b':prov or 'DraftKings'}
    if nba and o.get('h') and o.get('a'): row['ml']=[o['h'],o['a']]
    elif o.get('h') and o.get('d') and o.get('a'): row['ml']=[o['h'],o['d'],o['a']]
    if o.get('hl') is not None and o.get('ho') and o.get('ao'): row['sp']=[o['hl'],o['ho'],o['ao']]
    if o.get('tl') and o.get('oo') and o.get('uo'): row['tot']=[float(o['tl']),o['oo'],o['uo']]
    return row if len(row)>1 else None
AGG=('最高價','平均價')
EXC={'Betfair 交易所':.05,'Betfair':.05,'Matchbook':.02,'Smarkets':.02}
def net(b,o): return 1+(o-1)*(1-EXC[b]) if b in EXC else o   # 交易所要扣佣金（Betfair 5%、Matchbook 2%）
def sel_price(row,m,s,line,nba):
    if m=='勝負' and row.get('ml'):
        i={'主勝':0,'和':1,'客勝':2}[s]
        if nba: i={0:0,2:1}.get(i)
        return None if i is None or i>=len(row['ml']) else row['ml'][i]
    if m=='大小' and row.get('tot') and line is not None and abs(row['tot'][0]-line)<1e-9: return row['tot'][1 if s=='大' else 2]
    if m=='讓球' and row.get('sp') and line is not None:
        hl=line if s=='主' else -line
        if abs(row['sp'][0]-hl)<1e-9: return row['sp'][1 if s=='主' else 2]
    return None
def fair_odds(row,x,nba):
    """用 Pinnacle（或交易所／平均價）扣水後嘅勝率計「公平賠率」：馬會要高過呢個先抵買"""
    m,s,line=x['m'],x['s'],x.get('line')
    try:
        if m=='勝負' and row.get('ml'):
            P=devig(*row['ml']);i={'主勝':0,'和':1,'客勝':2}[s]
            if nba: i={0:0,2:1}.get(i)
            p=None if i is None or i>=len(P) else P[i]
        elif m=='大小' and row.get('tot') and line is not None and abs(row['tot'][0]-line)<1e-9:
            p=devig(row['tot'][1],row['tot'][2])[0 if s=='大' else 1]
        elif m=='讓球' and row.get('sp') and line is not None and abs(row['sp'][0]-(line if s=='主' else -line))<1e-9:
            p=devig(row['sp'][1],row['sp'][2])[0 if s=='主' else 1]
        else: p=None
        return round(1/p,3) if p else None
    except Exception: return None
def attach_books(rec,rows,nba=False):
    rows=[r for r in rows if r];rec['books']=rows
    fair_src=next((b for b in ('Pinnacle','Betfair 交易所','平均價') if any(r['b']==b for r in rows)),None);rec['fair_src']=fair_src
    FR=next((r for r in rows if r['b']==fair_src),None)
    for x in rec['mkts']:
        if FR:
            fo=fair_odds(FR,x,nba)
            if fo: x['fo']=fo
        best=None
        for row in rows:
            if row['b'] in AGG: continue
            p=sel_price(row,x['m'],x['s'],x.get('line'),nba)
            if p and (best is None or net(row['b'],p)>best[0]): best=(net(row['b'],p),row['b'],p)
        if best and (x.get('o') is None or best[0]>x['o']+.005):
            x['ob']=round(best[2],3);x['bb']=best[1];pl=1-x['ps']-x['pp'];x['evb']=round(float(x['ps']*(best[0]-1)-pl),4)
# ---------- entries ----------
def entry(mkt,side,line,o,pm,models,pp=0.,primary='Blend'):
    ps=models.get(primary)
    if ps is None: ps=float(np.mean(list(models.values())))
    r=dict(m=mkt,s=side,line=line,o=None if o is None else round(float(o),3),pm=None if pm is None else round(float(pm),4),p={k:round(float(v),4) for k,v in models.items()},pp=round(float(pp),4),ps=round(float(ps),4),pb=primary if primary in models else '平均')
    if o:
        pl=1-ps-pp;r['ev']=round(float(ps*(o-1)-pl),4)
        r['ag']=int(sum(1 for v in models.values() if v*(o-1)-(1-v-pp)>0));r['n']=len(models)
    return r
def devig(*o):
    if any(x is None for x in o): return [None]*len(o)
    s=sum(1/x for x in o);return [(1/x)/s for x in o]
def ah_bad(h,ho,ao,p3,f=None):
    # 盤口自相矛盾就唔用：兩邊賠率反推概率加埋 <100%（冇莊家會咁開）；或者 ±0.5 讓球同勝負盤對唔上
    why=None
    if 1/ho+1/ao<1.0: why=f'兩邊賠率反推合共 {100/ho+100/ao:.0f}%'
    elif p3 and p3[0] is not None and abs(abs(h)-0.5)<1e-9:
        pa=1/ho/(1/ho+1/ao);pr=p3[0] if h<0 else p3[0]+p3[1]
        if abs(pa-pr)>0.12: why=f'讓球反推主隊 {pa:.0%}，勝負盤推 {pr:.0%}'
    if why: print('盤口矛盾，剔走讓球',(f or {}).get('home'),(f or {}).get('away'),h,ho,ao,why)
    return bool(why)
# ---------- football fixtures ----------
codeOf={v:k for k,v in LGN.items()};recF=[]
for f in fxo:
    dt=pd.Timestamp(f['utc'][:19]);code=codeOf[f['lg']]
    fv,_=fb.feat(code,f['home'],f['away'],dt.normalize(),FBS);xh,xa=fb.lx;pdf,ptt=grids(np.array([xh]),np.array([xa]))
    o=FO.get((f['lg'],f['home'],f['away']));mkts=[]
    pr=dict(f['probs']);Hn,Dn,An=(o['h'],o['d'],o['a']) if o else (None,None,None)
    pmk=devig(Hn,Dn,An) if o and Hn and Dn and An else [None]*3
    BK=FXB.get((f['lg'],f['home'],f['away']),[]);AVG=next((r for r in BK if r['b']=='平均價'),None)
    pin=AVG['ml'] if AVG and AVG.get('ml') else None   # 融合模型以多莊家平均價作市場輸入（與訓練一致）
    pbl=devig(*pin) if pin else pmk
    if pbl[0] is not None:
        bl=fin_ml.predict_proba(np.array([np.r_[np.log(pbl),fv[:5]]]))[0];pr['Blend']=[float(v) for v in bl]
    L=(o or {}).get('tl') or 2.5;OO,UO=(o or {}).get('oo'),(o or {}).get('uo');OUS=None
    if abs(L-2.5)>1e-9 or not (OO and UO):   # 主要莊家轉咗球數線：其他莊家仲開 2.5 球就保留 2.5（模型以 2.5 訓練）
        c25=[r for r in BK+OAPI.get((f['lg'],f['home'],f['away']),[]) if r and r['b'] not in AGG and r.get('tot') and abs(r['tot'][0]-2.5)<1e-9 and r['tot'][1] and r['tot'][2]]
        if c25:
            nx=[r for r in c25 if r['b'] not in EXC] or c25
            r25=next((r for r in nx if r['b']=='Bet365'),None) or min(nx,key=lambda r:1/r['tot'][1]+1/r['tot'][2])
            L,OO,UO,OUS=2.5,r25['tot'][1],r25['tot'][2],r25['b']
    hlx=o.get('hl') if o and o.get('ho') and o.get('ao') else None
    EX=extra_live(code,f['home'],f['away'],fv,xh,xa,L,hlx);pr.update(EX['ml'])
    if pbl[0] is not None: pr['Blend-Plus']=plus_ml(pbl,fv,EX)
    au=pool(dict(pr,Market=pbl if pbl[0] is not None else None),WF_ml)
    if au is not None: pr['Auto']=[float(v) for v in au]
    for i,(s,on) in enumerate([('主勝',Hn),('和',Dn),('客勝',An)]):
        mkts.append(entry('勝負',s,None,on,pmk[i],{k:v[i] for k,v in pr.items()},primary=PRIM['ml']))
    pw,pp_,pl_=over_probs(ptt,[L]);md={'Poisson':float(pw[0])}
    for k,(v,_) in EX['ou'].items(): md[k]=v
    pov=lambda a,b:(devig(a,b)[0] if a and b else None)
    if abs(L-2.5)<1e-9:
        md['Goals-LR']=float(fin_goal.predict_proba(np.log([[xh,xa]]))[0,1])
        mo=pov(OO,UO)
        mavg=pov(*(AVG['tot'][1:])) if AVG and AVG.get('tot') and abs(AVG['tot'][0]-L)<1e-9 else mo
        if mavg is not None: md['Blend']=float(fin_ou.predict_proba(np.array([[lg_(mavg),lg_(md['Poisson']),np.log(xh),np.log(xa)]]))[0,1])
        if mavg is not None: md['Blend-Plus']=plus_ou(mavg,md['Poisson'],xh,xa,EX)
        au=pool(dict(md,Market=mavg),WF_ou)
        if au is not None and mavg is not None: md['Auto']=float(au)
    else: mo=pov(OO,UO)
    oo,uo=OO,UO;pp0=float(pp_[0])
    mkts.append(entry('大小','大',L,oo,mo,md,pp0,primary=PRIM['ou']));mkts.append(entry('大小','小',L,uo,None if mo is None else 1-mo,{k:1-v-pp0 for k,v in md.items()},pp0,primary=PRIM['ou']))
    if OUS:
        for x in mkts[-2:]: x['sb']=OUS
    if o and o.get('hl') is not None and o.get('ho') and o.get('ao') and not ah_bad(o['hl'],o['ho'],o['ao'],pmk,f):
        h=o['hl'];awh,app,alh=ah_probs(pdf,[h]);cP=float(awh[0]/max(awh[0]+alh[0],1e-9));mH=pov(o['ho'],o['ao'])
        cB=float(fin_ah.predict_proba(np.array([[lg_(mH),lg_(cP)]]))[0,1]);ppu=float(app[0])
        mh={'Poisson':float(awh[0]),'Blend':cB*(1-ppu)};ma={'Poisson':float(alh[0]),'Blend':(1-cB)*(1-ppu)}
        cv={'Market':mH,'Blend':cB,'Poisson':cP}
        if mH is not None: cv['Blend-Plus']=c2=plus_ah(mH,cP,EX);mh['Blend-Plus']=c2*(1-ppu);ma['Blend-Plus']=(1-c2)*(1-ppu)
        for k,(w_,p_,l_) in EX['ah'].items(): mh[k]=w_;ma[k]=l_;cv[k]=w_/max(w_+l_,1e-9)
        au=pool(cv,WF_ah)
        if au is not None and mH is not None: mh['Auto']=float(au)*(1-ppu);ma['Auto']=(1-float(au))*(1-ppu)
        mkts.append(entry('讓球','主',h,o['ho'],mH,mh,ppu,primary=PRIM['ah']));mkts.append(entry('讓球','客',-h,o['ao'],1-mH,ma,ppu,primary=PRIM['ah']))
    J=EX['dc'];top=sorted(((float(J[i,j]),i,j) for i in range(6) for j in range(6)),reverse=True)[:4];p3p=float(sum(J[i,j] for i in range(GX) for j in range(GX) if i+j>=3))
    recF.append(dict(sport='football',utc=f['utc'],lg=f['lg'],home=f['home'],away=f['away'],xg=[round(float(xh),2),round(float(xa),2)],sc=dict(top=[[i,j,round(p,4)] for p,i,j in top],o3=round(p3p,4)),src=(o or {}).get('prov') or ('DraftKings' if o else None),espn=FID.get((f['lg'],f['home'],f['away'])),mkts=mkts))
    attach_books(recF[-1],[espn_row(o,(o or {}).get('prov'))]+BK+OAPI.get((f['lg'],f['home'],f['away']),[]))
    if FID.get((f['lg'],f['home'],f['away'])): recF[-1]['eid']=FID[(f['lg'],f['home'],f['away'])]
# ---------- 優質賽事：聯賽回測評級 + 本場有「融合勝率≥50% 且 EV>0」的選項 ----------
LQd={r['lg']:r for r in LQ}
for rec in recF:
    q=LQd.get(rec['lg']);c=[x for x in rec['mkts'] if x['m'] in('勝負','大小') and x.get('o') and x.get('pb') in ('Blend','Auto','Blend-Plus') and x['ps']>=.5 and x.get('ev',-1)>0]
    b=max(c,key=lambda x:x['ev']) if c else None
    rec['q']=dict(tier=q['tier'] if q else '一般',pick=dict(m=b['m'],s=b['s'],line=b.get('line'),ps=b['ps'],ev=b['ev'],o=b['o']) if b else None)
    rec['q']['good']=bool(b);rec['q']['strict']=bool(b) and rec['q']['tier']=='優質'
    d=[x for x in rec['mkts'] if x['m']=='勝負' and x.get('o') and x['o']>=2.5 and x.get('pb') in ('Blend','Auto','Blend-Plus') and x.get('ev',-1)>0]
    d=max(d,key=lambda x:x['ev']) if d else None
    rec['q']['dog']=dict(m=d['m'],s=d['s'],line=d.get('line'),ps=d['ps'],ev=d['ev'],o=d['o']) if d else None
print('優質賽事',sum(r['q']['good'] for r in recF),'其中優質聯賽',sum(r['q']['strict'] for r in recF),'冷門值博',sum(bool(r['q']['dog']) for r in recF))
# ---------- NBA fixtures ----------
def etutc(date,time):
    m=re.match(r'(\d+):(\d+)\s*([ap])',str(time).lower())
    if not m: return None
    hh=int(m.group(1))%12+(12 if m.group(3)=='p' else 0)
    t=pd.Timestamp(f'{date} {hh:02d}:{m.group(2)}').tz_localize(ET).tz_convert('UTC');return t.strftime('%Y-%m-%dT%H:%M:00Z')
recN=[]
for f in nfx:
    fv=nb.feat(f['home'],f['away'],pd.Timestamp(f['date']),NBS);tv=ts.feat(f['home'],f['away'],NBS)
    mh_,m3h,dh=nba_avail.upcoming(AVS,f['home'],injraw.get(f['home'],[]));ma_,m3a,da=nba_avail.upcoming(AVS,f['away'],injraw.get(f['away'],[]))
    efv=EFS.feat(f['home'],f['away'],nba_eff.season_of(pd.Timestamp(f['date'])))
    g=np.array([fv+tv+[mh_-ma_,m3h-m3a]+efv]);g0=np.array([fv+tv+[0.,0.]+efv])
    adj=float((fA.predict(g)[0]+fB.predict(g)[0])/2-(fA.predict(g0)[0]+fB.predict(g0)[0])/2)
    mM=float((fA.predict(g)[0]+fB.predict(g)[0])/2);mT=float((fC.predict(g)[0]+fD.predict(g)[0])/2);mR=float(fA.predict(g)[0])
    x=NO.get((f['home'],f['away'],f['date']));o=x['odds'] if x else None;f['utc']=(x and x['date'][:16]+':00Z') or etutc(f['date'],f['time'])
    pr=dict(f['probs']);pr['Margin-Ridge']=float(snorm.cdf(mR/sd_fm));mkts=[]
    pmk=devig(o['h'],o['a'])[0] if o and o['h'] and o['a'] else None
    if pmk is not None: pr['Blend']=float(lpF.predict_proba(np.array([[lg_(pmk),lg_(np.clip(pr['Features-LR'],.01,.99))]]))[0,1])
    au=pool(dict(pr,Market=pmk),WF_n) if pmk is not None else None
    if au is not None: pr['Auto']=float(au)
    mkts.append(entry('勝負','主勝',None,o and o['h'],pmk,pr,primary=NPRIM));mkts.append(entry('勝負','客勝',None,o and o['a'],None if pmk is None else 1-pmk,{k:1-v for k,v in pr.items()},primary=NPRIM))
    mus={'Ridge':mR,'XGBoost':float(fB.predict(g)[0]),'Avg':mM};sdd=sd_fm
    if o and o['hl'] is not None and not(o['ho'] and o['ao'] and ah_bad(o['hl'],o['ho'],o['ao'],None,f)):
        hl=o['hl'];ms={k:float(cover(np.array([v]),sd_fm,-hl)[0][0]) for k,v in mus.items()};pp0=float(cover(np.array([mM]),sd_fm,-hl)[1][0])
        mB=float(lmF.predict(np.array([[-hl,mM]]))[0]);ms['Blend']=float(cover(np.array([mB]),sdBMf,-hl)[0][0])
        msa={k:1-v-pp0 for k,v in ms.items()}
        mh=devig(o['ho'],o['ao'])[0] if o['ho'] and o['ao'] else None
        mkts.append(entry('讓球','主',hl,o['ho'],mh,ms,pp0));mkts.append(entry('讓球','客',-hl,o['ao'],None if mh is None else 1-mh,msa,pp0))
    if o and o['tl']:
        L=float(o['tl']);tus={'Ridge':float(fC.predict(g)[0]),'XGBoost':float(fD.predict(g)[0]),'Avg':mT}
        mo={k:float(cover(np.array([v]),sd_ft,L)[0][0]) for k,v in tus.items()};pp0=float(cover(np.array([mT]),sd_ft,L)[1][0])
        mB=float(ltF.predict(np.array([[L,mT]]))[0]);mo['Blend']=float(cover(np.array([mB]),sdBTf,L)[0][0])
        mu_=devig(o['oo'],o['uo'])[0] if o['oo'] and o['uo'] else None
        mkts.append(entry('大小','大',L,o['oo'],mu_,mo,pp0));mkts.append(entry('大小','小',L,o['uo'],None if mu_ is None else 1-mu_,{k:1-v-pp0 for k,v in mo.items()},pp0))
    try:
        exi=EXS.info(f['home'],f['away'],pd.Timestamp(f['date']),NBS)
    except Exception: exi=None
    # 蒙地卡羅：模擬 10,000 場（分差、總分用模型平均值同歷史誤差；打和當加時各半）
    rng=np.random.default_rng(zlib.crc32((f['home']+f['away']+f['date']).encode()))
    sM=np.round(rng.normal(mM,sd_fm,10000));sT=np.round(rng.normal(mT,sd_ft,10000))
    q=lambda v,p:float(np.percentile(v,p))
    mc=dict(n=10000,win=round(float(np.mean(sM>0)+.5*np.mean(sM==0)),4),m=[round(q(sM,10)),round(q(sM,50)),round(q(sM,90))],t=[round(q(sT,10)),round(q(sT,50)),round(q(sT,90))],
            hp=round(float(np.mean((sT+sM)/2)),1),ap=round(float(np.mean((sT-sM)/2)),1),
            cov=(round(float(np.mean(sM+o['hl']>0)),4) if o and o.get('hl') is not None else None),ov=(round(float(np.mean(sT>float(o['tl']))),4) if o and o.get('tl') else None))
    recN.append(dict(sport='nba',utc=f['utc'],date=f['date'],home=f['home'],away=f['away'],pred=dict(margin=round(mM,1),total=round(mT,1)),ex=exi,mc=mc,src=(o or {}).get('prov') if o else None,inj=dict(home=inj.get(f['home'],[]),away=inj.get(f['away'],[])),avail=dict(adj=round(adj,1),home=dict(v=round(mh_,1),d=dh[:5]),away=dict(v=round(ma_,1),d=da[:5])),mkts=mkts))
    attach_books(recN[-1],[espn_row(o,(o or {}).get('prov'),True)]+OAPI.get(('nba',f['home'],f['away'],f['date']),[]),True)
nba['fixtures']=nfx
OUT['markets']=dict(backtest=BT,football=recF,nba=recN,injuries_date=str(TODAY.date()),odds_api=dict(on=bool(OAPI_T),t=OAPI_T,remaining=OAPI_REM))
open('data.json','w').write(json.dumps(OUT,ensure_ascii=False,default=float).replace('NaN','null'))
print('rec football',len(recF),'nba',len(recN),'with odds nba',sum(1 for r in recN if len(r['mkts'])>2))
print(json.dumps(recN[0],ensure_ascii=False)[:1800]);print(json.dumps(recF[0],ensure_ascii=False)[:1800])
