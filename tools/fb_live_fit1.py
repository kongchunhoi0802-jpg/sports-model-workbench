import json,glob,math,numpy as np
from scipy.optimize import minimize
from scipy.stats import poisson
def dec(a): return None if a is None else (1+a/100 if a>0 else 1+100/-a)
R=[]
for f in glob.glob('/tmp/fbs/*.json'):
    try: j=json.load(open(f))
    except: continue
    if not j.get('done') or not j['pc']: continue
    p=j['pc'][0];oh,oa,od=dec(p.get('h')),dec(p.get('a')),dec((p.get('drawOdds') or {}).get('moneyLine'))
    oo,ou,L=dec(p.get('overOdds')),dec(p.get('underOdds')),p.get('overUnder')
    if not all([oh,oa,od,oo,ou,L]): continue
    T=j['T'];G=[];Rd=[]
    for e in j['ev']:
        if e[1] is None: continue
        per=(e[4] or {}).get('number',1);mn=e[1]/60
        mn=min(mn,45) if per==1 else max(45,min(mn,90))
        side='h' if e[3]==T['home'] else 'a' if e[3]==T['away'] else None
        if not side: continue
        if e[5]: G.append((mn,side,e[0]))
        if e[0]=='red-card': Rd.append((mn,side))
    try: sh,sa=int(j['sc']['home']),int(j['sc']['away'])
    except: continue
    gh=sum(1 for g in G if g[1]=='h');ga=len(G)-gh
    if (gh,ga)!=(sh,sa):
        # 試吓烏龍球隊伍反轉
        G2=[(m,('a' if s=='h' else 'h') if t=='own-goal' else s,t) for m,s,t in G];gh2=sum(1 for g in G2 if g[1]=='h')
        if (gh2,len(G2)-gh2)==(sh,sa): G=G2
        else: continue
    ih,ia,idr=1/oh,1/oa,1/od;s=ih+ia+idr;io,iu=1/oo,1/ou;s2=io+iu
    R.append(dict(pH=ih/s,pA=ia/s,pD=idr/s,pO=io/s2,L=L,G=G,Rd=Rd,sh=sh,sa=sa))
print('matches',len(R))
own=sum(1 for r in R for g in r['G'] if g[2]=='own-goal');print('own goals',own)
def pmat(lh,la,n=11):
    a=poisson.pmf(np.arange(n),lh);b=poisson.pmf(np.arange(n),la);return np.outer(a,b)
def fitlam(r):
    def err(x):
        lh,la=np.exp(x);M=pmat(lh,la);H=np.tril(M,-1).sum();A=np.triu(M,1).sum()
        i=np.add.outer(np.arange(11),np.arange(11));O=M[i>r['L']].sum()
        return (H-r['pH'])**2+(A-r['pA'])**2+(O-r['pO'])**2
    x=minimize(err,[0.3,0.1],method='Nelder-Mead').x;return np.exp(x)
for r in R: r['lh'],r['la']=fitlam(r)
json.dump([{k:(v if not isinstance(v,np.floating) else float(v)) for k,v in r.items()} for r in R],open('/tmp/R.json','w'))
