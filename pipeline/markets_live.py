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
ESP={'eng.1':'E0','esp.1':'SP1','ita.1':'I1','ger.1':'D1','fra.1':'F1'}
def fetch_fb(a):
    lg,d=a;j=gj(f'https://site.api.espn.com/apis/site/v2/sports/soccer/{lg}/scoreboard?dates={d:%Y%m%d}')
    out=[]
    for e in (j or {}).get('events',[]):
        c=e['competitions'][0]
        if e['status']['type']['state']!='pre': continue
        h=[t for t in c['competitors'] if t['homeAway']=='home'][0]['team']['displayName'];a_=[t for t in c['competitors'] if t['homeAway']=='away'][0]['team']['displayName']
        out.append(dict(id=e['id'],code=ESP[lg],date=e['date'],home=h,away=a_,odds=parse_odds(c)))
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
FO={}
for x in fbo.values():
    h,a=fmap(x['code'],x['home']),fmap(x['code'],x['away'])
    if h and a: FO[(LGN[x['code']],h,a)]=x['odds']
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
inj={}
ij=gj('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries')
for t in (ij or {}).get('injuries',[]):
    nm=NMAP.get(t['displayName'],t['displayName']);L=[]
    for q in t.get('injuries',[]):
        st=q.get('status','');L.append(dict(n=q['athlete']['displayName'],st=st,d=(q.get('shortComment') or '')[:90],dt=(q.get('date') or '')[:10]))
    rank={'Out':0,'Doubtful':1,'Questionable':2,'Day-To-Day':3}
    L.sort(key=lambda z:rank.get(z['st'],4));inj[nm]=L[:8]
print('injury teams',len(inj))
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
# ---------- football fixtures ----------
codeOf={v:k for k,v in LGN.items()};recF=[]
for f in fxo:
    dt=pd.Timestamp(f['utc'][:19]);code=codeOf[f['lg']]
    fv,_=fb.feat(code,f['home'],f['away'],dt.normalize(),FBS);xh,xa=fb.lx;pdf,ptt=grids(np.array([xh]),np.array([xa]))
    o=FO.get((f['lg'],f['home'],f['away']));mkts=[]
    pr=dict(f['probs']);Hn,Dn,An=(o['h'],o['d'],o['a']) if o else (None,None,None)
    pmk=devig(Hn,Dn,An) if o and Hn and Dn and An else [None]*3
    if pmk[0] is not None:
        bl=fin_ml.predict_proba(np.array([np.r_[np.log(pmk),fv]]))[0];pr['Blend']=[float(v) for v in bl]
    for i,(s,on) in enumerate([('主勝',Hn),('和',Dn),('客勝',An)]):
        mkts.append(entry('勝負',s,None,on,pmk[i],{k:v[i] for k,v in pr.items()}))
    L=(o or {}).get('tl') or 2.5;pw,pp_,pl_=over_probs(ptt,[L]);md={'Poisson':float(pw[0])}
    pov=lambda a,b:(devig(a,b)[0] if a and b else None)
    if abs(L-2.5)<1e-9:
        md['Goals-LR']=float(fin_goal.predict_proba(np.log([[xh,xa]]))[0,1])
        mo=pov((o or {}).get('oo'),(o or {}).get('uo'))
        if mo is not None: md['Blend']=float(fin_ou.predict_proba(np.array([[lg_(mo),lg_(md['Poisson']),np.log(xh),np.log(xa)]]))[0,1])
    else: mo=pov((o or {}).get('oo'),(o or {}).get('uo'))
    oo,uo=(o or {}).get('oo'),(o or {}).get('uo');pp0=float(pp_[0])
    mkts.append(entry('大小','大',L,oo,mo,md,pp0));mkts.append(entry('大小','小',L,uo,None if mo is None else 1-mo,{k:1-v-pp0 for k,v in md.items()},pp0))
    if o and o.get('hl') is not None and o.get('ho') and o.get('ao'):
        h=o['hl'];awh,app,alh=ah_probs(pdf,[h]);cP=float(awh[0]/max(awh[0]+alh[0],1e-9));mH=pov(o['ho'],o['ao'])
        cB=float(fin_ah.predict_proba(np.array([[lg_(mH),lg_(cP)]]))[0,1]);ppu=float(app[0])
        mh={'Poisson':float(awh[0]),'Blend':cB*(1-ppu)};ma={'Poisson':float(alh[0]),'Blend':(1-cB)*(1-ppu)}
        mkts.append(entry('讓球','主',h,o['ho'],mH,mh,ppu));mkts.append(entry('讓球','客',-h,o['ao'],1-mH,ma,ppu))
    recF.append(dict(sport='football',utc=f['utc'],lg=f['lg'],home=f['home'],away=f['away'],xg=[round(float(xh),2),round(float(xa),2)],src=(o or {}).get('prov') or ('DraftKings' if o else None),mkts=mkts))
# ---------- NBA fixtures ----------
def etutc(date,time):
    m=re.match(r'(\d+):(\d+)\s*([ap])',str(time).lower())
    if not m: return None
    hh=int(m.group(1))%12+(12 if m.group(3)=='p' else 0)
    t=pd.Timestamp(f'{date} {hh:02d}:{m.group(2)}').tz_localize(ET).tz_convert('UTC');return t.strftime('%Y-%m-%dT%H:%M:00Z')
recN=[]
for f in nfx:
    fv=nb.feat(f['home'],f['away'],pd.Timestamp(f['date']),NBS);tv=ts.feat(f['home'],f['away'],NBS);g=np.array([fv+tv])
    mM=float((fA.predict(g)[0]+fB.predict(g)[0])/2);mT=float((fC.predict(g)[0]+fD.predict(g)[0])/2);mR=float(fA.predict(g)[0])
    x=NO.get((f['home'],f['away'],f['date']));o=x['odds'] if x else None;f['utc']=(x and x['date'][:16]+':00Z') or etutc(f['date'],f['time'])
    pr=dict(f['probs']);pr['Margin-Ridge']=float(snorm.cdf(mR/sd_fm));mkts=[]
    pmk=devig(o['h'],o['a'])[0] if o and o['h'] and o['a'] else None
    if pmk is not None: pr['Blend']=float(lpF.predict_proba(np.array([[lg_(pmk),lg_(np.clip(pr['Features-LR'],.01,.99))]]))[0,1])
    mkts.append(entry('勝負','主勝',None,o and o['h'],pmk,pr));mkts.append(entry('勝負','客勝',None,o and o['a'],None if pmk is None else 1-pmk,{k:1-v for k,v in pr.items()}))
    mus={'Ridge':mR,'XGBoost':float(fB.predict(g)[0]),'Avg':mM};sdd=sd_fm
    if o and o['hl'] is not None:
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
    recN.append(dict(sport='nba',utc=f['utc'],date=f['date'],home=f['home'],away=f['away'],pred=dict(margin=round(mM,1),total=round(mT,1)),src=(o or {}).get('prov') if o else None,inj=dict(home=inj.get(f['home'],[]),away=inj.get(f['away'],[])),mkts=mkts))
nba['fixtures']=nfx
OUT['markets']=dict(backtest=BT,football=recF,nba=recN,injuries_date=str(TODAY.date()))
open('data.json','w').write(json.dumps(OUT,ensure_ascii=False,default=float).replace('NaN','null'))
print('rec football',len(recF),'nba',len(recN),'with odds nba',sum(1 for r in recN if len(r['mkts'])>2))
print(json.dumps(recN[0],ensure_ascii=False)[:1800]);print(json.dumps(recF[0],ensure_ascii=False)[:1800])
