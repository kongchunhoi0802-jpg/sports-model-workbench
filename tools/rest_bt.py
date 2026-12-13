import os,sys,json,datetime,bisect,numpy as np
os.chdir('/home/user/workspace/repo/pipeline');sys.path.insert(0,'.')
src=open('build_data.py').read();cut=src.index('X=np.array(X);PO=np.array(PO);LX=np.array(LX)')
src=src[:cut]+'X=np.array(X);PO=np.array(PO);LX=np.array(LX)\n'
exec(src)
ll=lambda p,y:-np.mean(np.log(np.clip(p[np.arange(len(y)),y],1e-9,1)))
seasons=[f'{(y)%100:02d}{(y+1)%100:02d}' for y in range(int('20'+FBS[:2])-5,int('20'+FBS[:2])+1)]
E_=json.load(open('/tmp/rest_extra.json'))['extra']
EXd={k:sorted(datetime.date.fromisoformat(x) for x in v) for k,v in E_.items()}
# league dates per team from D
from collections import defaultdict
LD=defaultdict(list)
for r in D.itertuples(): LD[(r.lg,r.HomeTeam)].append(r.date.date());LD[(r.lg,r.AwayTeam)].append(r.date.date())
for k in LD: LD[k]=sorted(LD[k])
def feats(lg,t,d):
    L=LD[(lg,t)];i=bisect.bisect_left(L,d);lastL=L[i-1] if i else None
    X_=EXd.get(lg+'|'+t,[]);j=bisect.bisect_left(X_,d);lastX=X_[j-1] if j else None
    last=max([x for x in (lastL,lastX) if x],default=None)
    rest=min((d-last).days,14) if last else 7
    c14=sum(1 for x in L[max(0,i-8):i] if (d-x).days<=14)+sum(1 for x in X_[max(0,j-8):j] if (d-x).days<=14)
    has=lg+'|'+t in EXd
    return rest,c14,has
F2=np.array([[*feats(r.lg,r.HomeTeam,r.date.date()),*feats(r.lg,r.AwayTeam,r.date.date())] for r in D.itertuples()],float)
rh,ch,hh,ra,ca,ha=F2.T
cov=(hh>0)&(ha>0)&(D.date.dt.date.values>=datetime.date(2019,9,1))
print('rows',len(D),'covered',cov.mean().round(3),'test-season covered',cov[np.isin(D.season.values,seasons)].mean().round(3))
diff=(X[:,4]!=rh-ra)
print('rest changed share (test)',diff[np.isin(D.season.values,seasons)].mean().round(3))
# market & blends
exec(open('markets.py').read().split('FM={')[0].split("exec(open('build_data.py').read())")[1].split('def num(c)')[0])
src2=open('markets.py').read();a=src2.index('def num(c)');b=src2.index('LXl=np.log(LX)')
exec(src2[a:b])
LXl=np.log(LX)
lln=lambda p,y:-np.mean(y*np.log(np.clip(p,1e-9,1))+(1-y)*np.log(np.clip(1-p,1e-9,1)))
from sklearn.linear_model import LogisticRegression as LR
mkp=lambda:make_pipeline(StandardScaler(),LR(max_iter=3000,C=.5))
sidx=D.season.values
newX=X[:,:5].copy();newX[:,4]=rh-ra
cong=np.c_[ch-ca,(rh<=3).astype(float)-(ra<=3),]
V={'A 現行':np.hstack([np.log(mk),X[:,:5]]),'B 全賽程休息日':np.hstack([np.log(mk),newX]),'C B+密度':np.hstack([np.log(mk),newX,cong])}
res={}
for name,XB in V.items():
    P=np.full((len(D),3),np.nan)
    for s in seasons:
        te=(sidx==s);tr=(sidx<s);P[te]=mkp().fit(XB[tr],y[tr]).predict_proba(XB[te])
    m=np.isin(sidx,seasons);res[name]=ll(P[m],y[m]);mc=m&cov;print('1X2',name,round(ll(P[m],y[m]),5),'covered-only',round(ll(P[mc],y[mc]),5),'n',m.sum())
# OU
ext=np.c_[rh-ra,np.minimum(rh,ra),ch+ca]
for name,Z in {'A 現行':np.c_[lg_(mOU),lg_(poOver),LXl],'C 加休息+密度':np.c_[lg_(mOU),lg_(poOver),LXl,ext]}.items():
    p=np.full(len(D),np.nan)
    for s in seasons:
        a=(sidx<s)&okOU;b=(sidx==s)&okOU;p[b]=mkp().fit(Z[a],yOU[a]).predict_proba(Z[b])[:,1]
    m=np.isin(sidx,seasons)&okOU;print('OU',name,round(lln(p[m],yOU[m]),5),'n',m.sum())
for name,Z in {'A 現行':np.c_[lg_(mAH),lg_(cPo)],'C 加休息+密度':np.c_[lg_(mAH),lg_(cPo),cong,rh-ra]}.items():
    p=np.full(len(D),np.nan);ya=np.where(profH>0,1,np.where(profH<0,0,-1))
    for s in seasons:
        a=(sidx<s)&okAH&(ya>=0);b=(sidx==s)&okAH;p[b]=mkp().fit(Z[a],ya[a]).predict_proba(Z[b])[:,1]
    m=np.isin(sidx,seasons)&okAH&(ya>=0);print('AH',name,round(lln(p[m],ya[m]),5),'n',m.sum())
