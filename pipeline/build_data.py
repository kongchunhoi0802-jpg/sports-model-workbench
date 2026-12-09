import pandas as pd,numpy as np,glob,re,json,io,os
from scipy.stats import poisson
from sklearn.linear_model import LogisticRegression
import xgboost as xgb
import lightgbm as lgb
import warnings;warnings.filterwarnings('ignore')
from season import TODAY,FBS,NBS,FBL,fxfile
LGN={c:z for c,z,*_ in FBL}
# ---------------- FOOTBALL ----------------
def pick(D,cols):
    out=pd.DataFrame(index=D.index)
    for k in 'HDA':
        v=pd.Series(np.nan,index=D.index)
        for c in cols:
            if c+k in D: v=v.fillna(pd.to_numeric(D[c+k],errors='coerce'))
        out[k]=v
    return out
dfs=[]
for f in sorted(glob.glob('fb/*.csv')):
    lg,s=re.match(r'fb/(\w+)_(\d+)',f).groups()
    try: d=pd.read_csv(f,encoding='latin1')
    except: continue
    d=d.dropna(subset=['HomeTeam','FTR']);d=d.copy();d['lg']=lg;d['season']=s;dfs.append(d)
D=pd.concat(dfs,ignore_index=True)
D['date']=pd.to_datetime(D['Date'],dayfirst=True,format='mixed')
D=D.sort_values(['date','lg']).reset_index(drop=True)
M=pick(D,['AvgC','Avg','B365C','B365']);B=pick(D,['B365'])
ok=M.notna().all(axis=1)&B.notna().all(axis=1)
D=D[ok].reset_index(drop=True);M=M[ok].reset_index(drop=True);B=B[ok].reset_index(drop=True)
imp=1/M.values;mk=imp/imp.sum(1,keepdims=True)
y=D['FTR'].map({'H':0,'D':1,'A':2}).values
class FB:
    mu_h,mu_a=1.5,1.2
    S0=np.array([12.,12.,4.2,4.2,5.,5.])
    def __init__(s): s.elo={};s.att={};s.dfn={};s.last={};s.form={};s.prev={};s.sh={}
    def touch(s,k,season):
        s.elo.setdefault(k,1500.);s.att.setdefault(k,1.);s.dfn.setdefault(k,1.);s.form.setdefault(k,[])
        if s.prev.get(k)!=season:
            if k in s.prev: s.elo[k]=1500+.7*(s.elo[k]-1500);s.att[k]=1+.7*(s.att[k]-1);s.dfn[k]=1+.7*(s.dfn[k]-1);s.sh[k]=.7*s.sh.get(k,s.S0)+.3*s.S0
            s.prev[k]=season
    def feat(s,lg,h,a,date,season):
        kh,ka=(lg,h),(lg,a);s.touch(kh,season);s.touch(ka,season)
        ed=s.elo[kh]-s.elo[ka];xh=s.mu_h*s.att[kh]*s.dfn[ka];xa=s.mu_a*s.att[ka]*s.dfn[kh]
        g=np.arange(0,9);P=np.outer(poisson.pmf(g,xh),poisson.pmf(g,xa))
        p=np.array([np.tril(P,-1).sum(),np.trace(P),np.triu(P,1).sum()]);p/=p.sum()
        f5=lambda k:(np.mean([x[0] for x in s.form[k][-5:]]) if s.form[k] else 1.3,np.mean([x[1] for x in s.form[k][-5:]]) if s.form[k] else 0.)
        fh,gh=f5(kh);fa,ga=f5(ka)
        rs=lambda k:min((date-s.last[k]).days,14) if k in s.last else 7
        s.lx=(xh,xa)
        a=s.sh.get(kh,s.S0);b=s.sh.get(ka,s.S0)
        # 射門數據（EWMA）：射門、射正、角球的進攻與失守差，及射正推算的雙方進攻強度
        sx=[a[0]-b[0],a[1]-b[1],a[2]-b[2],a[3]-b[3],a[4]-b[4],a[5]-b[5],np.log(a[2]*b[3]),np.log(b[2]*a[3])]
        return [ed,np.log(xh/xa),fh-fa,gh-ga,rs(kh)-rs(ka)]+sx,p
    def update(s,lg,h,a,date,hg,ag,ftr,ed,sh=None):
        kh,ka=(lg,h),(lg,a);res={'H':1,'D':.5,'A':0}[ftr]
        if sh is not None and np.all(np.isfinite(sh[:4])):
            hs,as_,hst,ast,hc,ac_=[float(x) if np.isfinite(x) else 5. for x in sh];A_=s.sh.get(kh,s.S0);B_=s.sh.get(ka,s.S0)
            s.sh[kh]=.92*A_+.08*np.array([hs,as_,hst,ast,hc,ac_]);s.sh[ka]=.92*B_+.08*np.array([as_,hs,ast,hst,ac_,hc])
        e=1/(1+10**(-(ed+60)/400));k=20*(1+np.log1p(abs(hg-ag)));s.elo[kh]+=k*(res-e);s.elo[ka]-=k*(res-e)
        al=.06;mh,ma=s.mu_h,s.mu_a
        s.att[kh]=(1-al)*s.att[kh]+al*(hg/mh)/max(s.dfn[ka],.3);s.att[ka]=(1-al)*s.att[ka]+al*(ag/ma)/max(s.dfn[kh],.3)
        s.dfn[kh]=(1-al)*s.dfn[kh]+al*(ag/ma)/max(s.att[ka],.3);s.dfn[ka]=(1-al)*s.dfn[ka]+al*(hg/mh)/max(s.att[kh],.3)
        s.form[kh].append((3 if hg>ag else 1 if hg==ag else 0,hg-ag));s.form[ka].append((3 if ag>hg else 1 if ag==hg else 0,ag-hg));s.last[kh]=s.last[ka]=date
SH=np.c_[[pd.to_numeric(D[c],errors='coerce').values if c in D else np.full(len(D),np.nan) for c in ('HS','AS','HST','AST','HC','AC')]].T
fb=FB();X=[];PO=[];LX=[]
for i,r in D.iterrows():
    f,p=fb.feat(r.lg,r.HomeTeam,r.AwayTeam,r.date,r.season);X.append(f);PO.append(p);LX.append(fb.lx)
    fb.update(r.lg,r.HomeTeam,r.AwayTeam,r.date,r.FTHG,r.FTAG,r.FTR,f[0],SH[i])
X=np.array(X);PO=np.array(PO);LX=np.array(LX)
ll=lambda p,y:-np.mean(np.log(np.clip(p[np.arange(len(y)),y],1e-9,1)))
br=lambda p,y:np.mean(((p-np.eye(3)[y])**2).sum(1));ac=lambda p,y:np.mean(p.argmax(1)==y)
XG=lambda:xgb.XGBClassifier(n_estimators=150,max_depth=3,learning_rate=.04,subsample=.8,colsample_bytree=.8,verbosity=0)
names=['Market','Poisson','Elo-LR','Features-LR','XGBoost']
seasons=[f'{(y)%100:02d}{(y+1)%100:02d}' for y in range(int('20'+FBS[:2])-5,int('20'+FBS[:2])+1)]
allp={k:[] for k in names};idx=[];bys=[]
for s in seasons:
    te=(D.season==s).values;tr=(D.season<s).values
    pr={'Market':mk[te],'Poisson':PO[te],'Elo-LR':LogisticRegression(max_iter=500).fit(X[tr][:,[0]],y[tr]).predict_proba(X[te][:,[0]]),
        'Features-LR':LogisticRegression(max_iter=1000).fit(X[tr],y[tr]).predict_proba(X[te]),'XGBoost':XG().fit(X[tr],y[tr]).predict_proba(X[te])}
    for k in names: allp[k].append(pr[k])
    idx.append(np.where(te)[0])
    for k in names: bys.append(dict(season=s[:2]+'-'+s[2:],model=k,n=int(te.sum()),acc=ac(pr[k],y[te]),logloss=ll(pr[k],y[te])))
I=np.concatenate(idx);Y=y[I];allp={k:np.vstack(v) for k,v in allp.items()}
Bo=B.values[I]
def betsim(p,th):
    ev=p*Bo-1;sel=ev>th;oh=np.eye(3)[Y];n=int(sel.sum())
    if n==0: return None
    pnl=((oh*sel)*(Bo-1)).sum()-(sel&(oh==0)).sum();return dict(bets=n,hit=float((oh*sel).sum()/n),profit=float(pnl),roi=float(pnl/n))
fb_sum=[dict(model=k,n=len(Y),acc=ac(v,Y),logloss=ll(v,Y),brier=br(v,Y)) for k,v in allp.items()]
fb_bet=[dict(model=k,th=th,**r) for k,v in allp.items() if k!='Market' for th in (0,.05,.10) for r in [betsim(v,th)] if r]
pm=allp['Market'];top=pm.max(1);cl=pm.argmax(1);cal=[]
for lo,hi in [(.4,.5),(.5,.6),(.6,.7),(.7,.8),(.8,1)]:
    s=(top>=lo)&(top<hi);cal.append(dict(bin=f'{int(lo*100)}-{int(hi*100)}%',n=int(s.sum()),stated=float(top[s].mean()),actual=float((cl[s]==Y[s]).mean())))
# review (current season, walk-forward)
rev=[]
cur=np.where(D.season.values[I]==FBS)[0]
for j in cur[-200:][::-1]:
    r=D.iloc[I[j]];rev.append(dict(date=r.date.strftime('%Y-%m-%d'),lg=LGN[r.lg],home=r.HomeTeam,away=r.AwayTeam,score=f'{int(r.FTHG)}-{int(r.FTAG)}',res=int(Y[j]),
        probs={k:[round(float(x),4) for x in allp[k][j]] for k in names},odds=[float(x) for x in Bo[j]]))
cs=np.array(cur);cur_sum=[dict(model=k,n=int(len(cs)),acc=float(ac(allp[k][cs],Y[cs])),logloss=float(ll(allp[k][cs],Y[cs]))) for k in names]
# final models on all data -> fixtures
mLR1=LogisticRegression(max_iter=500).fit(X[:,[0]],y);mLR=LogisticRegression(max_iter=1000).fit(X,y);mX=XG().fit(X,y)
import difflib,unicodedata
norm=lambda t:''.join(c for c in unicodedata.normalize('NFD',t) if unicodedata.category(c)!='Mn').lower()
OV={'Stoke City':'Stoke','Queens Park Rangers':'QPR','Wolverhampton Wanderers':'Wolves','Heart of Midlothian':'Hearts','Ajax Amsterdam':'Ajax','Sporting CP':'Sp Lisbon','Istanbul Basaksehir':'Buyuksehyr','AEK Athens':'AEK','AS Nancy Lorraine':'Nancy','Spurs':'Tottenham','Man Utd':'Man United','Athletic Club':'Ath Bilbao','R. Racing Club':'Santander','RC Deportivo':'La Coruna','RCD Espanyol de Barcelona':'Espanol','Rayo Vallecano':'Vallecano','Havre Athletic Club':'Le Havre','Olympique Lyonnais':'Lyon','Stade Brestois 29':'Brest','Stade Rennais FC':'Rennes','Atlético de Madrid':'Ath Madrid','Real Sociedad':'Sociedad','Paris Saint-Germain':'Paris SG','Internazionale':'Inter'}
FXF={c:c for c,*_ in FBL}
mLR1=LogisticRegression(max_iter=500).fit(X[:,[0]],y);mLR=LogisticRegression(max_iter=1000).fit(X,y);mX=XG().fit(X,y)
fxo=[]
for k,lg in FXF.items():
    teams=sorted({t for (l,t) in fb.elo if l==lg and fb.prev.get((l,t))==FBS})
    def mp(t):
        if t in OV: return OV[t]
        if t in teams: return t
        c=difflib.get_close_matches(norm(t),[norm(x) for x in teams],1,0.5)
        return [x for x in teams if norm(x)==c[0]][0] if c else None
    if not os.path.exists(fxfile(lg)): continue
    for x in json.load(open(fxfile(lg))):
        if x['HomeTeamScore'] is not None: continue
        dt=pd.Timestamp(x['DateUtc'][:19])
        if not (TODAY<=dt<=TODAY+pd.Timedelta(days=14)): continue
        h,a=mp(x['HomeTeam']),mp(x['AwayTeam'])
        if not h or not a or h==a: print('UNMAPPED',lg,x['HomeTeam'],x['AwayTeam']);continue
        f,p=fb.feat(lg,h,a,dt.normalize(),FBS);f=np.array([f])
        pr={'Poisson':p,'Elo-LR':mLR1.predict_proba(f[:,[0]])[0],'Features-LR':mLR.predict_proba(f)[0],'XGBoost':mX.predict_proba(f)[0]}
        fxo.append(dict(utc=x['DateUtc'][:16].replace(' ','T')+':00Z',lg=LGN[lg],home=h,away=a,probs={q:[round(float(z),4) for z in v] for q,v in pr.items()}))
fxo.sort(key=lambda r:r['utc'])
# league team ratings
ratings=sorted([dict(lg=LGN[k[0]],team=k[1],elo=round(v)) for k,v in fb.elo.items() if fb.prev.get(k)==FBS],key=lambda x:-x['elo'])[:20]
football=dict(fixtures=fxo,review=rev,summary=fb_sum,by_season=bys,betting=fb_bet,calibration=cal,season_to_date=cur_sum,ratings=ratings,n_test=len(Y))
# ---------------- NBA ----------------
dfs=[]
for f in sorted(glob.glob('nba/*.csv')):
    d=pd.read_csv(f);d['season']=int(f.split('/')[-1][:4]);dfs.append(d)
N=pd.concat(dfs,ignore_index=True).rename(columns={'Visitor/Neutral':'away','Home/Neutral':'home','PTS':'apts','PTS.1':'hpts'})
N=N[N.Date!='Playoffs'];N['date']=pd.to_datetime(N.Date,format='mixed');N=N.sort_values('date',kind='stable').reset_index(drop=True)
N['apts']=pd.to_numeric(N.apts,errors='coerce');N['hpts']=pd.to_numeric(N.hpts,errors='coerce')
N['played']=N.apts.notna()
cnt={};keep=[]
for i,r in N.iterrows():
    a=(r.season,r.home);b=(r.season,r.away);cnt[a]=cnt.get(a,0)+1;cnt[b]=cnt.get(b,0)+1;keep.append(cnt[a]<=82 and cnt[b]<=82)
N=N[keep].reset_index(drop=True)
class NB:
    def __init__(s): s.elo={};s.last={};s.hist={};s.prev={}
    def touch(s,t,season):
        s.elo.setdefault(t,1500.);s.hist.setdefault(t,[])
        if s.prev.get(t)!=season:
            if t in s.prev: s.elo[t]=1500+.75*(s.elo[t]-1500);s.hist[t]=[]
            s.prev[t]=season
    def feat(s,h,a,date,season):
        s.touch(h,season);s.touch(a,season);ed=s.elo[h]-s.elo[a]
        rest=lambda t:min((date-s.last[t]).days,7) if t in s.last else 7
        l10=lambda t:(np.mean([x[0] for x in s.hist[t][-10:]]) if s.hist[t] else .5,np.mean([x[1] for x in s.hist[t][-10:]]) if s.hist[t] else 0)
        rh,ra=rest(h),rest(a);wh,mh=l10(h);wa,ma=l10(a)
        return [ed,rh-ra,int(rh==1),int(ra==1),wh-wa,mh-ma,min(len(s.hist[h]),30)]
    def update(s,h,a,date,hp,ap,ed):
        mov=hp-ap;win=1 if mov>0 else 0;e=1/(1+10**(-(ed+100)/400))
        mult=((abs(mov)+3)**.8)/(7.5+.006*(ed+100)*(1 if mov>0 else -1));d=20*mult*(win-e);s.elo[h]+=d;s.elo[a]-=d
        s.hist[h].append((win,mov));s.hist[a].append((1-win,-mov));s.last[h]=s.last[a]=date
nb=NB();NP=N[N.played].reset_index(drop=True);F=[]
for i,r in NP.iterrows():
    f=nb.feat(r.home,r.away,r.date,r.season);F.append(f);nb.update(r.home,r.away,r.date,r.hpts,r.apts,f[0])
F=np.array(F);yn=(NP.hpts>NP.apts).astype(int).values;elop=1/(1+10**(-(F[:,0]+100)/400))
lln=lambda p,y:-np.mean(y*np.log(np.clip(p,1e-9,1))+(1-y)*np.log(np.clip(1-p,1e-9,1)));brn=lambda p,y:np.mean((p-y)**2);acn=lambda p,y:np.mean((p>.5)==y)
XGN=lambda:xgb.XGBClassifier(n_estimators=150,max_depth=3,learning_rate=.04,subsample=.8,colsample_bytree=.8,verbosity=0)
LGN_=lambda:lgb.LGBMClassifier(n_estimators=200,learning_rate=.03,num_leaves=15,min_child_samples=60,subsample=.8,subsample_freq=1,colsample_bytree=.8,verbose=-1)
nn=['Elo (raw)','Elo-LR','Features-LR','XGBoost','LightGBM'];P={k:[] for k in nn};ii=[];nbys=[]
for s in list(range(NBS-5,NBS+1)):
    te=(NP.season==s).values;tr=(NP.season<s).values
    pr={'Elo (raw)':elop[te],'Elo-LR':LogisticRegression().fit(F[tr][:,[0]],yn[tr]).predict_proba(F[te][:,[0]])[:,1],
        'Features-LR':LogisticRegression(max_iter=1000).fit(F[tr],yn[tr]).predict_proba(F[te])[:,1],'XGBoost':XGN().fit(F[tr],yn[tr]).predict_proba(F[te])[:,1],'LightGBM':LGN_().fit(F[tr],yn[tr]).predict_proba(F[te])[:,1]}
    for k in nn: P[k].append(pr[k]);nbys.append(dict(season=f'{s-1}-{str(s)[2:]}',model=k,n=int(te.sum()),acc=float(acn(pr[k],yn[te])),logloss=float(lln(pr[k],yn[te]))))
    ii.append(np.where(te)[0])
II=np.concatenate(ii);YN=yn[II];P={k:np.concatenate(v) for k,v in P.items()}
n_sum=[dict(model=k,n=len(YN),acc=float(acn(v,YN)),logloss=float(lln(v,YN)),brier=float(brn(v,YN))) for k,v in P.items()]
p=P['Features-LR'];c=np.maximum(p,1-p);ncal=[]
for lo,hi in [(.5,.6),(.6,.7),(.7,.8),(.8,1)]:
    s=(c>=lo)&(c<hi);ncal.append(dict(bin=f'{int(lo*100)}-{int(hi*100)}%',n=int(s.sum()),stated=float(c[s].mean()),actual=float(((p[s]>.5)==YN[s]).mean())))
curn=np.where(NP.season.values[II]==NBS)[0];nrev=[]
for j in curn[-200:][::-1]:
    r=NP.iloc[II[j]];nrev.append(dict(date=r.date.strftime('%Y-%m-%d'),home=r.home,away=r.away,score=f'{int(r.hpts)}-{int(r.apts)}',res=int(YN[j]),probs={k:round(float(P[k][j]),4) for k in nn}))
nsum_cur=[dict(model=k,n=int(len(curn)),acc=float(acn(P[k][curn],YN[curn])),logloss=float(lln(P[k][curn],YN[curn]))) for k in nn]
m1=LogisticRegression().fit(F[:,[0]],yn);m2=LogisticRegression(max_iter=1000).fit(F,yn);m3=XGN().fit(F,yn);m4=LGN_().fit(F,yn)
fut=N[~N.played&(N.date>=TODAY)&(N.date<=TODAY+pd.Timedelta(days=9))].reset_index(drop=True);nfx=[]
for i,r in fut.iterrows():
    f=nb.feat(r.home,r.away,r.date,NBS);f=np.array([f]);ed=f[0][0]
    nfx.append(dict(date=r.date.strftime('%Y-%m-%d'),time=str(r['Start (ET)']),home=r.home,away=r.away,probs={'Elo (raw)':round(float(1/(1+10**(-(ed+100)/400))),4),'Elo-LR':round(float(m1.predict_proba(f[:,[0]])[0,1]),4),'Features-LR':round(float(m2.predict_proba(f)[0,1]),4),'XGBoost':round(float(m3.predict_proba(f)[0,1]),4),'LightGBM':round(float(m4.predict_proba(f)[0,1]),4)}))
nrat=sorted([dict(team=k,elo=round(v)) for k,v in nb.elo.items() if nb.prev.get(k)==NBS],key=lambda x:-x['elo'])
nba=dict(fixtures=nfx,review=nrev,summary=n_sum,by_season=nbys,calibration=ncal,season_to_date=nsum_cur,ratings=nrat,n_test=len(YN))
OUT=dict(generated=str(TODAY.date()),football=football,nba=nba)
print(len(fxo),'football fixtures;',len(nfx),'nba fixtures;',len(rev),len(nrev));print(pd.DataFrame(fb_sum).round(4));print(pd.DataFrame(n_sum).round(4));print(pd.DataFrame(cur_sum).round(3));print(pd.DataFrame(nsum_cur).round(3))
