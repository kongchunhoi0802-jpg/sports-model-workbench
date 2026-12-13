import json,math,numpy as np
from scipy.optimize import minimize
from scipy.stats import poisson
R=json.load(open('/tmp/R.json'))
TS=[0,10,20,30,40,45,55,65,75,80,85]
rows=[]  # (lam, t, own_red, opp_red, diff_team, goals_after)
for r in R:
    for t in TS:
        gh=sum(1 for m,s,_ in r['G'] if s=='h' and m<=t);ga=sum(1 for m,s,_ in r['G'] if s=='a' and m<=t)
        rh=sum(1 for m,s in r['Rd'] if s=='h' and m<=t);ra=sum(1 for m,s in r['Rd'] if s=='a' and m<=t)
        rows.append((r['lh'],t,rh,ra,gh-ga,r['sh']-gh));rows.append((r['la'],t,ra,rh,ga-gh,r['sa']-ga))
A=np.array(rows,float);lam,t,ro,rp,d,y=A.T
B=[0,15,30,45,60,75,90]
def W(t,w):  # remaining share
    w=np.exp(w);w=w/w.sum();out=np.zeros_like(t)
    for i in range(7):
        if i==6: out+=w[6]*(t<90);continue
        a,b=B[i],B[i+1];out+=w[i]*np.clip((b-np.maximum(t,a))/(b-a),0,1)
    return out
def mu(x,t,ro,rp,d,lam):
    w=x[:7];k=x[7:]
    st=np.where(d<=-2,k[0],np.where(d==-1,k[1],np.where(d==1,k[2],np.where(d>=2,k[3],0))))
    return lam*W(t,w)*np.exp(k[4]*ro+k[5]*rp+st+k[6])
def nll(x):
    m=np.maximum(mu(x,t,ro,rp,d,lam),1e-9);return -(y*np.log(m)-m).sum()
x0=np.zeros(14);res=minimize(nll,x0,method='L-BFGS-B');x=res.x
w=np.exp(x[:7]);print('bin share',np.round(w/w.sum(),3));print('trail2,trail1,lead1,lead2,ownred,oppred,scale',np.round(np.exp(x[7:]),3))
json.dump({'w':list(np.round(w/w.sum(),4)),'k':list(np.round(x[7:],4))},open('/tmp/fbm.json','w'))
# evaluate 1X2 at snapshots
def probs(lh,la,gh,ga):
    n=12;a=poisson.pmf(np.arange(n),lh);b=poisson.pmf(np.arange(n),la);M=np.outer(a,b);D=gh-ga
    i,j=np.meshgrid(np.arange(n),np.arange(n),indexing='ij');f=D+i-j
    return M[f>0].sum(),M[f==0].sum(),M[f<0].sum()
LL={};LL0={};cal=[];ou=[]
for r in R:
    res=0 if r['sh']>r['sa'] else 1 if r['sh']==r['sa'] else 2
    for tt in [15,30,45,60,75,85]:
        gh=sum(1 for m,s,_ in r['G'] if s=='h' and m<=tt);ga=sum(1 for m,s,_ in r['G'] if s=='a' and m<=tt)
        rh=sum(1 for m,s in r['Rd'] if s=='h' and m<=tt);ra=sum(1 for m,s in r['Rd'] if s=='a' and m<=tt)
        T1=np.array([tt],float);mh=mu(x,T1,np.array([rh]),np.array([ra]),np.array([gh-ga]),np.array([r['lh']]))[0];ma=mu(x,T1,np.array([ra]),np.array([rh]),np.array([ga-gh]),np.array([r['la']]))[0]
        P=probs(mh,ma,gh,ga);fr=(90-tt)/90;P0=probs(r['lh']*fr,r['la']*fr,gh,ga)
        LL.setdefault(tt,[]).append(-math.log(max(P[res],1e-6)));LL0.setdefault(tt,[]).append(-math.log(max(P0[res],1e-6)))
        for k in range(3): cal.append((P[k],int(k==res)))
        pm=1-math.exp(-(mh+ma));ou.append((pm,int(r['sh']+r['sa']>gh+ga)))
for tt in LL: print(tt,'LL model',round(np.mean(LL[tt]),4),'LL simple',round(np.mean(LL0[tt]),4))
def cb(L,name):
    L=np.array(L);print(name)
    for lo,hi in [(0,.1),(.1,.3),(.3,.5),(.5,.7),(.7,.9),(.9,1.01)]:
        s=L[(L[:,0]>=lo)&(L[:,0]<hi)]
        if len(s): print(f'  {lo:.0%}-{min(hi,1):.0%} n={len(s)} say={s[:,0].mean():.3f} act={s[:,1].mean():.3f}')
cb(cal,'1X2 calibration');cb(ou,'any more goal')
