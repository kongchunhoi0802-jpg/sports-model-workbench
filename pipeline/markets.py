exec(open('build_data.py').read())
import requests,zoneinfo
from scipy.stats import norm as snorm
from sklearn.linear_model import Ridge,LinearRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from concurrent.futures import ThreadPoolExecutor
TH=[0,.03,.05,.10]
lg_=lambda p:np.log(np.clip(p,1e-4,1-1e-4)/(1-np.clip(p,1e-4,1-1e-4)))
def dec(a):
    if a is None: return None
    s=str(a).strip().upper()
    if s in('EVEN','EV'): return 2.0
    try: v=float(s)
    except: return None
    if abs(v)<100 and v!=0 and v>1 and s.find('+')<0 and s.find('-')<0: return v
    return 1+v/100 if v>0 else 1+100/-v
def sim(pw,pp,pl,oA,oB,profA,profB):
    evA=pw*(oA-1)-pl;evB=pl*(oB-1)-pw;useA=evA>=evB;ev=np.where(useA,evA,evB);prof=np.where(useA,profA,profB);rows=[]
    for th in TH:
        s=ev>th;n=int(s.sum())
        if n==0: continue
        p=prof[s];nz=(p!=0).sum()
        rows.append(dict(th=th,bets=n,hit=float((p>0).sum()/max(nz,1)),roi=float(p.mean()),profit=float(p.sum())))
    return rows
def sim3(p,O,Y3):
    ev=p*O-1;rows=[]
    for th in TH:
        sel=ev>th;n=int(sel.sum())
        if n==0: continue
        oh=np.eye(3)[Y3];pnl=((oh*sel)*(O-1)).sum()-(sel&(oh==0)).sum()
        rows.append(dict(th=th,bets=n,hit=float((oh*sel).sum()/n),roi=float(pnl/n),profit=float(pnl)))
    return rows
# ================= FOOTBALL: goal grids =================
def grids(xh,xa,G=11):
    g=np.arange(G);PH=poisson.pmf(g[None,:],xh[:,None]);PA=poisson.pmf(g[None,:],xa[:,None]);n=len(xh)
    pdiff=np.zeros((n,2*G-1));ptot=np.zeros((n,2*G-1))
    for i in range(G):
        for j in range(G):
            w=PH[:,i]*PA[:,j];pdiff[:,i-j+G-1]+=w;ptot[:,i+j]+=w
    return pdiff/pdiff.sum(1,keepdims=True),ptot/ptot.sum(1,keepdims=True)
def ah_probs(pdiff,line):
    G=pdiff.shape[1]//2+1;ks=np.arange(-(G-1),G);line=np.asarray(line,float);q=np.round(line*4)%2==1
    out=np.zeros((3,len(line)))
    for h in (np.where(q,line-.25,line),np.where(q,line+.25,line)):
        d=ks[None,:]+h[:,None];out[0]+=(pdiff*(d>1e-9)).sum(1)/2;out[1]+=(pdiff*(np.abs(d)<1e-9)).sum(1)/2;out[2]+=(pdiff*(d<-1e-9)).sum(1)/2
    return out
def ah_profit(diff,line,o):
    line=np.asarray(line,float);q=np.round(line*4)%2==1;t=0
    for h in (np.where(q,line-.25,line),np.where(q,line+.25,line)):
        d=diff+h;t=t+np.where(d>1e-9,o-1,np.where(d<-1e-9,-1.,0.))/2
    return t
def over_probs(ptot,L):
    L=np.asarray(L,float);ks=np.arange(ptot.shape[1]);pw=np.array([ptot[i][ks>L[i]+1e-9].sum() for i in range(len(L))]);pp=np.array([ptot[i][np.abs(ks-L[i])<1e-9].sum() for i in range(len(L))])
    return pw,pp,1-pw-pp
def num(c): return pd.to_numeric(D[c],errors='coerce') if c in D else pd.Series(np.nan,index=D.index)
def first(*cs):
    v=pd.Series(np.nan,index=D.index)
    for c in cs: v=v.fillna(num(c))
    return v.values
ovM,unM=first('AvgC>2.5','Avg>2.5','B365C>2.5','B365>2.5'),first('AvgC<2.5','Avg<2.5','B365C<2.5','B365<2.5')
ovB,unB=first('B365C>2.5','B365>2.5','AvgC>2.5','Avg>2.5'),first('B365C<2.5','B365<2.5','AvgC<2.5','Avg<2.5')
ahL=first('AHCh','AHh');ahHM,ahAM=first('AvgCAHH','AvgAHH','B365CAHH','B365AHH'),first('AvgCAHA','AvgAHA','B365CAHA','B365AHA')
ahHB,ahAB=first('B365CAHH','B365AHH','AvgCAHH','AvgAHH'),first('B365CAHA','B365AHA','AvgCAHA','AvgAHA')
HG,AG=D.FTHG.values.astype(float),D.FTAG.values.astype(float);TOT=HG+AG;DIFF=HG-AG
pdiffA,ptotA=grids(LX[:,0],LX[:,1])
okOU=~np.isnan(ovM+unM+ovB+unB);okAH=~np.isnan(ahL+ahHM+ahAM+ahHB+ahAB)
yOU=(TOT>2.5).astype(int);mOU=(1/ovM)/(1/ovM+1/unM)
PW,PP,PL=ah_probs(pdiffA,np.nan_to_num(ahL))
cPo=PW/np.clip(PW+PL,1e-9,None);mAH=(1/ahHM)/(1/ahHM+1/ahAM)
profH=ah_profit(DIFF,np.nan_to_num(ahL),np.nan_to_num(ahHB,nan=2.));profA=ah_profit(-DIFF,-np.nan_to_num(ahL),np.nan_to_num(ahAB,nan=2.))
poOver=1-ptotA[:,:3].sum(1)
LXl=np.log(LX)
FM={'ml':{},'ou':{},'ah':{}}   # model -> prob arrays (over all test rows)
sidx=D.season.values;ml_p={k:np.full((len(D),3),np.nan) for k in ['Market','Poisson','Elo-LR','Features-LR','XGBoost','Blend']}
ou_p={k:np.full(len(D),np.nan) for k in ['Market','Poisson','Goals-LR','Blend']}
ah_c={k:np.full(len(D),np.nan) for k in ['Market','Poisson','Blend']}
mkp=lambda:make_pipeline(StandardScaler(),LogisticRegression(max_iter=3000,C=.5))
XB=np.hstack([np.log(mk),X[:,:5]])  # 混合模型只用基本特徵（加入射門數據回測無改善）
for s in seasons:
    te=(sidx==s);tr=(sidx<s)
    ml_p['Market'][te]=mk[te];ml_p['Poisson'][te]=PO[te]
    ml_p['Elo-LR'][te]=LogisticRegression(max_iter=500).fit(X[tr][:,[0]],y[tr]).predict_proba(X[te][:,[0]])
    ml_p['Features-LR'][te]=LogisticRegression(max_iter=1000).fit(X[tr],y[tr]).predict_proba(X[te])
    ml_p['XGBoost'][te]=XG().fit(X[tr],y[tr]).predict_proba(X[te])
    ml_p['Blend'][te]=mkp().fit(XB[tr],y[tr]).predict_proba(XB[te])
    a=tr&okOU;b=te&okOU
    ou_p['Market'][b]=mOU[b];ou_p['Poisson'][b]=poOver[b]
    ou_p['Goals-LR'][b]=LogisticRegression(max_iter=1000).fit(LXl[a],yOU[a]).predict_proba(LXl[b])[:,1]
    Z=np.c_[lg_(mOU),lg_(poOver),LXl]
    ou_p['Blend'][b]=mkp().fit(Z[a],yOU[a]).predict_proba(Z[b])[:,1]
    a=tr&okAH;b=te&okAH;ya=np.where(profH>0,1,np.where(profH<0,0,-1));a2=a&(ya>=0)
    ah_c['Market'][b]=mAH[b];ah_c['Poisson'][b]=cPo[b]
    Z=np.c_[lg_(mAH),lg_(cPo)];ah_c['Blend'][b]=mkp().fit(Z[a2],ya[a2]).predict_proba(Z[b])[:,1]
exec(open('models_extra.py').read())   # 新模型 + 自動加權
te_all=np.isin(sidx,seasons)
FBT={'ml':[],'ou':[],'ah':[]}
Bo3=pick(D,['B365C','B365']).fillna(B).values
for k,v in ml_p.items():
    m=te_all
    r=dict(model=k,n=int(m.sum()),acc=float(ac(v[m],y[m])),logloss=float(ll(v[m],y[m])))
    r['bets']=sim3(v[m],Bo3[m],y[m]) if k!='Market' else []
    FBT['ml'].append(r)
for k,v in ou_p.items():
    m=te_all&okOU;pw=v[m];r=dict(model=k,n=int(m.sum()),acc=float(np.mean((pw>.5)==yOU[m])),logloss=float(lln(pw,yOU[m])))
    r['bets']=sim(pw,0*pw,1-pw,ovB[m],unB[m],np.where(yOU[m]==1,ovB[m]-1,-1.),np.where(yOU[m]==0,unB[m]-1,-1.)) if k!='Market' else []
    FBT['ou'].append(r)
for k,c in ah_c.items():
    m=te_all&okAH;cc=c[m];pp=PP[m];pw=cc*(1-pp);pl=(1-cc)*(1-pp);ya=profH[m]
    nz=ya!=0;r=dict(model=k,n=int(m.sum()),acc=float(np.mean((cc[nz]>.5)==(ya[nz]>0))),logloss=float(lln(cc[nz],(ya[nz]>0).astype(int))))
    r['bets']=sim(pw,pp,pl,ahHB[m],ahAB[m],profH[m],profA[m]) if k!='Market' else []
    FBT['ah'].append(r)
# ---- 賠率來源比較（line shopping）：同一批模型選注，用不同莊家價錢結算 ----
def _shop():
    ex=lambda o:1+(np.asarray(o,float)-1)*.95   # 交易所贏錢收 5% 佣金
    out=[];HK=1.13   # 馬會主客和抽水約 13%（估算：按共識去水機率加回抽水）
    def roi(sel,won,o,push=None):
        o=np.asarray(o,float);ok=sel&np.isfinite(o)&(o>1);n=int(ok.sum())
        if n==0: return None,0
        pnl=np.where(won[ok],o[ok]-1,-1.)
        if push is not None: pnl=np.where(push[ok],0.,pnl)
        return float(pnl.mean()),n
    # 主客和
    O={k:pick(D,[k]).values for k in ('B365C','AvgC','MaxC','BFEC','PSC')}
    fair=mk;hk=1/(fair*HK)
    p=ml_p[PRIM['ml']];m=te_all[:,None]&np.isfinite(p)&np.isfinite(O['B365C'])
    for tag,cond in (('EV>0（以 Bet365 價計）',m&(p*O['B365C']>1)),('EV>0 且勝率≥50%',m&(p*O['B365C']>1)&(p>=.5)),('勝率≥50% 全買',m&(p>=.5))):
        won=(np.eye(3)[y]==1);r=dict(mkt='主客和',rule=tag)
        for k,lab in (('B365C','Bet365'),('AvgC','平均價'),('MaxC','最高價'),('BFEC','Betfair 交易所'),('PSC','Pinnacle')):
            v,n=roi(cond,won,ex(O[k]) if k=='BFEC' else O[k]);r[lab]=v;r[lab+'_n']=n
        v,n=roi(cond,won,hk);r['馬會（估算）']=v;r['馬會（估算）_n']=n
        out.append(r)
    # 大小 2.5
    def col(c): return num(c).values
    pou=ou_p[PRIM['ou']];mm=te_all&okOU&np.isfinite(pou)
    Ob={'Bet365':(col('B365C>2.5'),col('B365C<2.5')),'平均價':(col('AvgC>2.5'),col('AvgC<2.5')),'最高價':(col('MaxC>2.5'),col('MaxC<2.5')),'Betfair 交易所':(col('BFEC>2.5'),col('BFEC<2.5')),'Pinnacle':(col('PC>2.5'),col('PC<2.5'))}
    b0o,b0u=Ob['Bet365'];selO=mm&(pou*b0o>1);selU=mm&((1-pou)*b0u>1)&~selO
    for tag,so,su in (('EV>0（以 Bet365 價計）',selO,selU),('EV>0 且勝率≥50%',selO&(pou>=.5),selU&(pou<=.5))):
        r=dict(mkt='大小 2.5',rule=tag)
        for lab,(oo,uu) in Ob.items():
            o=np.where(so,oo,uu);o=ex(o) if lab=='Betfair 交易所' else o;v,n=roi(so|su,np.where(so,yOU==1,yOU==0),o);r[lab]=v;r[lab+'_n']=n
        fo=mOU;o=np.where(so,1/(fo*HK),1/((1-fo)*HK));v,n=roi(so|su,np.where(so,yOU==1,yOU==0),o);r['馬會（估算）']=v;r['馬會（估算）_n']=n
        out.append(r)
    return out
SHOP=_shop()
# ---- 各聯賽回測（選「優質」聯賽用）：同一條規則 —— 融合模型勝率≥50% 且 EV>0 ----
def _league_q():
    out=[];Bc=pick(D,['B365C','B365']).values;Mx=pick(D,['MaxC','Max']).values;p=ml_p[PRIM['ml']];won=np.eye(3)[y]==1
    bo,bu=first('B365C>2.5','B365>2.5'),first('B365C<2.5','B365<2.5');mo,mu=first('MaxC>2.5','Max>2.5'),first('MaxC<2.5','Max<2.5');pou=ou_p[PRIM['ou']]
    for c,z in LGN.items():
        m=te_all&(D.lg.values==c)&np.isfinite(p).all(1)
        if m.sum()<200: continue
        r=dict(code=c,lg=z,n=int(m.sum()),seasons=int(len(set(sidx[m]))),ll_mkt=float(ll(mk[m],y[m])),ll_blend=float(ll(p[m],y[m])))
        r['edge']=r['ll_mkt']-r['ll_blend'];r['vig']=float(np.nanmean((1/Bc[m]).sum(1)-1))
        sel=m[:,None]&(p>=.5)&(p*Bc>1)&np.isfinite(Bc)
        n=int(sel.sum());r['bets']=n;r['hit']=float(won[sel].mean()) if n else None
        r['roi']=float(np.where(won[sel],Bc[sel]-1,-1).mean()) if n else None
        okm=sel&np.isfinite(Mx);r['roi_max']=float(np.where(won[okm],Mx[okm]-1,-1).mean()) if okm.sum() else None
        mm=m&okOU&np.isfinite(pou)&np.isfinite(bo+bu);so=mm&(pou>=.5)&(pou*bo>1);su=mm&(pou<=.5)&((1-pou)*bu>1)
        w=np.where(so,yOU==1,yOU==0);o=np.where(so,bo,bu);om=np.where(so,mo,mu);ss=so|su;r['ou_bets']=int(ss.sum())
        r['ou_roi']=float(np.where(w[ss],o[ss]-1,-1).mean()) if ss.sum() else None
        oo=ss&np.isfinite(om);r['ou_roi_max']=float(np.where(w[oo],om[oo]-1,-1).mean()) if oo.sum() else None
        # 合併主客和+大小（Bet365 實際可落注價），收縮估計：樣本少的聯賽向 -3% 拉近，避免偶然好運被當成優勢
        nb_=r['bets']+r['ou_bets'];pnl=(r['roi'] or 0)*r['bets']+(r['ou_roi'] or 0)*r['ou_bets']
        r['all_bets']=nb_;r['all_roi']=pnl/nb_ if nb_ else None;r['score']=(pnl-.03*300)/(nb_+300)
        out.append(r)
    # 驗證「揀聯賽」本身：每季只用之前季度評級，看下一季優質聯賽的實際回報
    rows=[]
    for c in LGN:
        m=te_all&(D.lg.values==c)&np.isfinite(p).all(1)
        sel=m[:,None]&(p>=.5)&(p*Bc>1)&np.isfinite(Bc);ii,jj=np.where(sel)
        rows+=[(c,sidx[i],Bc[i,j]-1 if won[i,j] else -1.) for i,j in zip(ii,jj)]
        mm=m&okOU&np.isfinite(pou)&np.isfinite(bo+bu);so=mm&(pou>=.5)&(pou*bo>1);su=mm&(pou<=.5)&((1-pou)*bu>1)
        rows+=[(c,sidx[i],(bo[i]-1 if yOU[i]==1 else -1.) if so[i] else (bu[i]-1 if yOU[i]==0 else -1.)) for i in np.where(so|su)[0]]
    R=pd.DataFrame(rows,columns=['lg','s','pnl']);wf=[]
    for s_ in seasons[2:]:
        past=R[R.s<s_].groupby('lg').pnl.agg(['sum','count']);sc=(past['sum']-.03*300)/(past['count']+300)
        good=set(sc[sc>=0].index);cur=R[R.s==s_]
        g=cur[cur.lg.isin(good)];o=cur[~cur.lg.isin(good)]
        wf.append(dict(season=s_[:2]+'-'+s_[2:],good=sorted(LGN[x] for x in good),n_good=len(g),roi_good=float(g.pnl.mean()) if len(g) else None,n_rest=len(o),roi_rest=float(o.pnl.mean()) if len(o) else None,roi_all=float(cur.pnl.mean())))
        print('wf',wf[-1])
    allg=[w for w in wf if w['n_good']];tg=sum(w['n_good'] for w in allg)
    print('wf total good',tg,sum(w['roi_good']*w['n_good'] for w in allg)/max(tg,1),'rest',sum(w['roi_rest']*w['n_rest'] for w in wf)/sum(w['n_rest'] for w in wf))
    global LQ_WF;LQ_WF=wf
    for r in out:
        r['tier']='優質' if (r['score']>=0 and r['edge']>=0) else ('避開' if (r['score']<-.025 or r['edge']<-.003) else '一般')
    return sorted(out,key=lambda r:-r['score'])
LQ=_league_q()
# ---- 篩選方法比較：同一批滾動回測預測，不同落注條件的命中率與回報 ----
def _filters():
    global DAYK;DAYK=D['date'].dt.strftime('%Y-%m-%d').values
    won=np.eye(3)[y]==1;Bc=pick(D,['B365C','B365']).values;Bo_=pick(D,['B365']).values;Ao=pick(D,['Avg']).values
    pB=ml_p[PRIM['ml']];pX=ml_p['XGBoost'];pF=ml_p['Features-LR'];T=te_all[:,None]&np.isfinite(pB);out=[]
    def add(sel,o,name,note=''):
        ok=sel&np.isfinite(o)&(o>1);n=int(ok.sum())
        if not n: return
        pnl=np.where(won[ok],o[ok]-1,-1.);ss=np.broadcast_to(sidx[:,None],ok.shape)[ok]
        bys=[float(pnl[ss==q].mean()) for q in sorted(set(ss))]
        dd=np.broadcast_to(DAYK[:,None],ok.shape)[ok];dp=pd.Series(pnl).groupby(dd).sum()
        out.append(dict(dn=int(len(dp)),dwin=int((dp>1e-9).sum()),dlose=int((dp<-1e-9).sum()),davg=float(dp.mean()),name=name,note=note,n=n,hit=float(won[ok].mean()),odds=float(np.mean(o[ok])),roi=float(pnl.mean()),se=float(pnl.std()/np.sqrt(n)),pos=sum(v>0 for v in bys),ns=len(bys),by={q:[float(pnl[ss==q].sum()),int((ss==q).sum())] for q in sorted(set(ss))}))
    add(T&(pB>=.5)&(pB*Bc>1),Bc,'現行「優質賽事」：勝率≥50% 且 EV>0')
    add(T&(pB*Bc>1),Bc,'只要 EV>0（不限勝率）')
    add(T&(pB>=.5)&(pB*Bc>1.02),Bc,'勝率≥50% 且 EV>2%')
    for lo,hi in ((.5,.6),(.6,.7),(.7,1.01)): add(T&(pB>=lo)&(pB<hi)&(pB*Bc>1),Bc,f'勝率 {int(lo*100)}–{min(int(hi*100),100)}% 且 EV>0')
    for lo,hi in ((1.01,1.5),(1.5,2.0),(2.0,3.0)): add(T&(pB>=.5)&(pB*Bc>1)&(Bc>=lo)&(Bc<hi),Bc,f'勝率≥50%、EV>0、賠率 {lo:g}–{hi:g}')
    add(T&(pB>=.5)&(pB*Bc>1)&(pX*Bc>1)&(pF*Bc>1),Bc,'融合＋XGBoost＋特徵LR 三個都 EV>0')
    add(T&(pB>=.7),Bc,'勝率≥70% 全買（追求命中率）')
    add(T&(pB*Bc>1)&(Bc>=2.5),Bc,'冷門：賠率≥2.5 且 EV>0','模型認為被低估的冷門')
    add(T&(pB*Bc>1.05)&(Bc>=2.5),Bc,'冷門：賠率≥2.5 且 EV>5%','只揀模型認為被低估較多的冷門')
    add(T&(pB*Bc>1)&(Bc>=2.5)&(pX*Bc>1)&(pF*Bc>1),Bc,'冷門：賠率≥2.5，融合＋XGBoost＋特徵LR 都 EV>0')
    # 開盤價：用開盤平均價作市場輸入逐季重訓，以 Bet365 開盤價結算
    i=1/Ao;mko=i/i.sum(1,keepdims=True);okO=np.isfinite(mko).all(1);pO=np.full_like(pB,np.nan)
    XO=np.hstack([np.log(np.where(okO[:,None],mko,1/3)),X[:,:5]])
    for q in seasons:
        te=(sidx==q)&okO;tr=(sidx<q)&okO;pO[te]=mkp().fit(XO[tr],y[tr]).predict_proba(XO[te])
    TO=te_all[:,None]&np.isfinite(pO)
    add(TO&(pO>=.5)&(pO*Bo_>1),Bo_,'開盤價：勝率≥50% 且 EV>0','賽前兩三日賠率一開出就落注')
    add(TO&(pO*Bo_>1.03),Bo_,'開盤價：EV>3%（不限勝率）','賽前兩三日賠率一開出就落注')
    return out
FILT=_filters()
# ---- 規則自動揀：每季只用之前季度的成績（向 -3% 收縮）揀最好的一條，再看下一季實際表現 ----
def _rule_wf():
    rows=[]
    for t,q in enumerate(seasons[2:],2):
        prev=seasons[:t];best=None
        for r in FILT:
            S_=sum(r['by'].get(p,[0,0])[0] for p in prev);N_=sum(r['by'].get(p,[0,0])[1] for p in prev);sc=(S_-.03*300)/(N_+300)
            if N_>=100 and (best is None or sc>best[0]): best=(sc,r)
        if not best: continue
        cur=best[1]['by'].get(q,[0,0]);rows.append(dict(season='20'+q[:2]+'-'+q[2:],rule=best[1]['name'],score=round(best[0],4),n=cur[1],roi=cur[0]/cur[1] if cur[1] else None))
    tot=sum(r['n'] for r in rows);pnl=sum((r['roi'] or 0)*r['n'] for r in rows)
    S_={r['name']:(sum(v[0] for v in r['by'].values())-.03*300)/(sum(v[1] for v in r['by'].values())+300) for r in FILT if r['n']>=100}
    now=max(S_,key=S_.get) if S_ else None
    return dict(wf=rows,n=tot,roi=pnl/tot if tot else None,now=now,now_score=round(S_[now],4) if now else None)
RULE_WF=_rule_wf();print('rule wf',RULE_WF)
for r in FILT: r.pop('by',None)
for r in FILT: print('filter',r['name'],r['n'],round(r['hit'],3),round(r['roi'],4),'±',round(r['se'],3),f"{r['pos']}/{r['ns']}")
for r in LQ: print('league',r['lg'],r['tier'],r['n'],'edge',round(r['edge'],4),'vig',round(r['vig'],3),'1x2',r['bets'],r['roi'] and round(r['roi'],3),r['roi_max'] and round(r['roi_max'],3),'ou',r['ou_bets'],r['ou_roi'] and round(r['ou_roi'],3),'all',r['all_bets'],round(r['all_roi'],3),'score',round(r['score'],4))
for r in SHOP: print('shop',r['mkt'],r['rule'],{k:(round(v,4) if isinstance(v,float) else v) for k,v in r.items() if k not in('mkt','rule')})
print('football ml');[print(r['model'],round(r['acc'],4),round(r['logloss'],4),[(b['th'],b['bets'],round(b['hit'],3),round(b['roi'],3)) for b in r['bets']]) for r in FBT['ml']]
print('ou');[print(r['model'],r['n'],round(r['acc'],4),round(r['logloss'],4),[(b['th'],b['bets'],round(b['hit'],3),round(b['roi'],3)) for b in r['bets']]) for r in FBT['ou']]
print('ah');[print(r['model'],r['n'],round(r['acc'],4),round(r['logloss'],4),[(b['th'],b['bets'],round(b['hit'],3),round(b['roi'],3)) for b in r['bets']]) for r in FBT['ah']]
# final football market models (all data)
fin_ml=mkp().fit(XB,y);Zou=np.c_[lg_(mOU),lg_(poOver),LXl];fin_ou=mkp().fit(Zou[okOU],yOU[okOU]);fin_goal=LogisticRegression(max_iter=1000).fit(LXl[okOU],yOU[okOU])
ya_=np.where(profH>0,1,np.where(profH<0,0,-1));a2=okAH&(ya_>=0);fin_ah=mkp().fit(np.c_[lg_(mAH),lg_(cPo)][a2],ya_[a2])
# ================= NBA =================
class TS:
    def __init__(s): s.pf={};s.pa={};s.prev={};s.lg=112.
    def touch(s,t,season):
        if t not in s.pf: s.pf[t]=s.lg;s.pa[t]=s.lg
        if s.prev.get(t)!=season:
            if t in s.prev: s.pf[t]=.6*s.pf[t]+.4*s.lg;s.pa[t]=.6*s.pa[t]+.4*s.lg
            s.prev[t]=season
    def feat(s,h,a,season):
        s.touch(h,season);s.touch(a,season);ph,qh,pa,qa=s.pf[h],s.pa[h],s.pf[a],s.pa[a];eh=(ph+qa)/2;ea=(pa+qh)/2
        return [ph,qh,pa,qa,s.lg,eh,ea,eh+ea,eh-ea]
    def update(s,h,a,hp,ap):
        al=.1;s.pf[h]+=al*(hp-s.pf[h]);s.pa[h]+=al*(ap-s.pa[h]);s.pf[a]+=al*(ap-s.pf[a]);s.pa[a]+=al*(hp-s.pa[a]);s.lg+=.004*((hp+ap)/2-s.lg)
ts=TS();T=[]
for i,r in NP.iterrows():
    T.append(ts.feat(r.home,r.away,r.season));ts.update(r.home,r.away,r.hpts,r.apts)
G=np.hstack([F,np.array(T)]);MAR=(NP.hpts-NP.apts).values;TTL=(NP.hpts+NP.apts).values
NMAP={'LA Clippers':'Los Angeles Clippers'}
ET=zoneinfo.ZoneInfo('America/New_York')
def etd(s): return pd.Timestamp(s).tz_convert(ET).tz_localize(None).normalize()
import nba_avail
AVS,AVX,AVhit=nba_avail.build(NP,etd,NMAP)
print('NBA 缺陣數據配對',int(AVhit.sum()),'/',len(NP))
G=np.hstack([G,AVX])  # 加入缺陣球員價值（主減客）及前三主力缺陣數
import nba_eff
EFS,EFX,EFhit=nba_eff.build(NP,etd,NMAP);print('NBA 效率節奏配對',int(EFhit.sum()),'/',len(NP))
G=np.hstack([G,EFX])  # 加入進攻／防守效率同節奏（預期分差、預期總分、預期回合數、雙方淨效率）
import nba_extra
EXS,_EXX=nba_extra.build(NP,etd,NMAP)  # 交手、背靠背、正選上陣負荷：12/17 回測（2024–2027 季）加入模型後分差、總分平均誤差都冇改善，所以只顯示唔入模型
OD={}
for l in open('nba_odds.jsonl'):
    j=json.loads(l)
    if j['odds'] and j['odds']['hline'] is not None and j['odds']['total']: OD[(etd(j['date']),NMAP.get(j['home'],j['home']),NMAP.get(j['away'],j['away']))]=j['odds']
cols=['hline','total','over','under','hml','aml','hsp','asp'];AR={c:np.full(len(NP),np.nan) for c in cols}
for i,r in NP.iterrows():
    o=OD.get((r.date.normalize(),r.home,r.away))
    if o:
        for c in cols:
            v=o.get(c)
            if c in('hml','aml'): v=dec(v)
            elif c in('over','under','hsp','asp'): v=dec(v) if v is not None else 1.909
            AR[c][i]=np.nan if v is None else v
hasO=~np.isnan(AR['hline']+AR['total']+AR['hml']+AR['aml'])
print('NBA odds matched',hasO.sum(),'of',len(NP),'by season',pd.Series(hasO).groupby(NP.season.values).sum().to_dict())
for c in('over','under','hsp','asp'): AR[c]=np.where(np.isnan(AR[c]),1.909,AR[c])
mkH=(1/AR['hml'])/(1/AR['hml']+1/AR['aml']);mkMar=-AR['hline'];mkTot=AR['total']
rg=lambda:make_pipeline(StandardScaler(),Ridge(alpha=30))
xr=lambda:xgb.XGBRegressor(n_estimators=250,max_depth=3,learning_rate=.03,subsample=.8,colsample_bytree=.8,verbosity=0)
Pf={k:np.full(len(NP),np.nan) for k in P};
for k in P: Pf[k][II]=P[k]
NM_=['Ridge','XGBoost','Avg'];muM={k:np.full(len(NP),np.nan) for k in NM_};muT={k:np.full(len(NP),np.nan) for k in NM_};sdM={};sdT={}
bM=np.full(len(NP),np.nan);bT=np.full(len(NP),np.nan);bP=np.full(len(NP),np.nan);sdBM={};sdBT={}
sn=NP.season.values;ev_s=list(range(NBS-3,NBS+1))
def fitreg(tr):
    a=rg().fit(G[tr],MAR[tr]);b=xr().fit(G[tr],MAR[tr]);c=rg().fit(G[tr],TTL[tr]);d=xr().fit(G[tr],TTL[tr]);return a,b,c,d
for s in [2023]+ev_s:
    te=sn==s;tr=sn<s;a,b,c,d=fitreg(tr)
    muM['Ridge'][te]=a.predict(G[te]);muM['XGBoost'][te]=b.predict(G[te]);muM['Avg'][te]=(muM['Ridge'][te]+muM['XGBoost'][te])/2
    muT['Ridge'][te]=c.predict(G[te]);muT['XGBoost'][te]=d.predict(G[te]);muT['Avg'][te]=(muT['Ridge'][te]+muT['XGBoost'][te])/2
    sdM[s]=float(np.std(MAR[tr]-(a.predict(G[tr])+b.predict(G[tr]))/2));sdT[s]=float(np.std(TTL[tr]-(c.predict(G[tr])+d.predict(G[tr]))/2))
    tro=tr&hasO&(sn>=2023)
    if s>=2024 and tro.sum()>500:
        # blend: regress actual on market line + model
        Zm=np.c_[mkMar,muM['Avg']];Zt=np.c_[mkTot,muT['Avg']]
        lm=LinearRegression().fit(Zm[tro],MAR[tro]);lt=LinearRegression().fit(Zt[tro],TTL[tro])
        tb=te&hasO;bM[tb]=lm.predict(Zm[tb]);bT[tb]=lt.predict(Zt[tb]);sdBM[s]=float(np.std(MAR[tro]-lm.predict(Zm[tro])));sdBT[s]=float(np.std(TTL[tro]-lt.predict(Zt[tro])))
        Zp=np.c_[lg_(mkH),lg_(np.clip(Pf['Features-LR'],.01,.99))];bP[tb]=LogisticRegression(max_iter=1000).fit(Zp[tro],(MAR[tro]>0).astype(int)).predict_proba(Zp[tb])[:,1]
        if s==2024: print('blend coefs',lm.coef_,lm.intercept_,lt.coef_,lt.intercept_)
print('sd',sdM,sdT)
def C(k,mu,sd): return snorm.cdf((k+.5-mu)/sd)
def cover(mu,sd,x):
    """P(V>x) win,push,loss for integer-valued V~N(mu,sd)"""
    x=np.asarray(x,float);pw=1-C(np.floor(x),mu,sd);isint=np.abs(x-np.round(x))<1e-9;pp=np.where(isint,C(x,mu,sd)-C(x-1,mu,sd),0.);return pw,pp,1-pw-pp
sdv=lambda dct:np.array([dct.get(s,np.nan) for s in sn])
m_ev=hasO&np.isin(sn,ev_s)
def prof(win_mask_gt,win_mask_lt,o_a,o_b):
    return np.where(win_mask_gt,o_a-1,np.where(win_mask_lt,-1.,0.)),np.where(win_mask_lt,o_b-1,np.where(win_mask_gt,-1.,0.))
NBT={'ml':[],'spread':[],'total':[]}
# ML
oneG=lambda p:(p>.5)
Yml=(MAR>0).astype(int);sel_=m_ev
cand={'Market':mkH,'Elo (raw)':Pf['Elo (raw)'],'Elo-LR':Pf['Elo-LR'],'Features-LR':Pf['Features-LR'],'XGBoost':Pf['XGBoost'],'Margin-Ridge':snorm.cdf((muM['Avg']+.5)/sdv(sdM)) if False else snorm.cdf(muM['Ridge']/sdv(sdM)),'Blend':bP}
cand['LightGBM']=Pf['LightGBM']
# NBA 勝負自動加權（逐季 walk-forward）
CN=['Market','Elo-LR','Features-LR','XGBoost','LightGBM','Margin-Ridge','Blend'];okN=sel_.copy()
for k in CN: okN&=np.isfinite(cand[k])
ptN=lambda m:np.c_[[np.where(Yml[m]==1,cand[k][m],1-cand[k][m]) for k in CN]].T
autoN=np.full(len(NP),np.nan);WH_n=[]
for t,s_ in enumerate(ev_s):
    te=okN&(sn==s_);prv=okN&np.isin(sn,ev_s[:t])
    w=fitw(ptN(prv)) if prv.sum()>500 else np.ones(len(CN))/len(CN)
    WH_n.append(dict(season=f'{s_-1}-{str(s_)[2:]}',w={k:round(float(v),3) for k,v in zip(CN,w)}));autoN[te]=sum(wk*cand[k][te] for k,wk in zip(CN,w))
WF_n={k:round(float(v),4) for k,v in zip(CN,fitw(ptN(okN)))};cand['Auto']=autoN
l2n=okN&np.isin(sn,ev_s[-2:])&np.isfinite(autoN);CMPn={k:_ll_bin(cand[k][l2n],Yml[l2n]) for k in ('Market','Blend','Auto')}
NPRIM='Auto' if CMPn['Auto']<CMPn['Blend']-1e-4 else 'Blend';print('nba auto',CMPn,NPRIM,WF_n)
LEARN['nba']=dict(ml=dict(final=WF_n,hist=WH_n));LEARN['compare_nba']=CMPn;LEARN['primary_nba']=NPRIM
for k,p in cand.items():
    m=sel_&~np.isnan(p);pp=p[m];r=dict(model=k,n=int(m.sum()),acc=float(np.mean((pp>.5)==Yml[m])),logloss=float(lln(pp,Yml[m])))
    if k!='Market':
        pa=profH_=np.where(Yml[m]==1,AR['hml'][m]-1,-1.);pb=np.where(Yml[m]==0,AR['aml'][m]-1,-1.)
        r['bets']=sim(pp,0*pp,1-pp,AR['hml'][m],AR['aml'][m],pa,pb)
    else: r['bets']=[]
    NBT['ml'].append(r)
# spread
for k,mu,sdd in [('Market',mkMar,None),('Ridge',muM['Ridge'],sdM),('XGBoost',muM['XGBoost'],sdM),('Avg',muM['Avg'],sdM),('Blend',bM,sdBM)]:
    m=m_ev&~np.isnan(mu);h=AR['hline'][m];d=MAR[m]+h;nz=d!=0
    r=dict(model=k,n=int(m.sum()),mae=float(np.mean(np.abs(MAR[m]-mu[m]))))
    if sdd is None: r['acc']=float('nan');r['bets']=[]
    else:
        sd_=sdv(sdd)[m];pw,pp,pl=cover(mu[m],sd_,-h);r['acc']=float(np.mean(((pw>pl)[nz])==(d[nz]>0)))
        pa,pb=prof(d>0,d<0,AR['hsp'][m],AR['asp'][m]);r['bets']=sim(pw,pp,pl,AR['hsp'][m],AR['asp'][m],pa,pb)
    NBT['spread'].append(r)
for k,mu,sdd in [('Market',mkTot,None),('Ridge',muT['Ridge'],sdT),('XGBoost',muT['XGBoost'],sdT),('Avg',muT['Avg'],sdT),('Blend',bT,sdBT)]:
    m=m_ev&~np.isnan(mu);L=AR['total'][m];d=TTL[m]-L;nz=d!=0
    r=dict(model=k,n=int(m.sum()),mae=float(np.mean(np.abs(TTL[m]-mu[m]))))
    if sdd is None: r['acc']=float('nan');r['bets']=[]
    else:
        sd_=sdv(sdd)[m];pw,pp,pl=cover(mu[m],sd_,L);r['acc']=float(np.mean(((pw>pl)[nz])==(d[nz]>0)))
        pa,pb=prof(d>0,d<0,AR['over'][m],AR['under'][m]);r['bets']=sim(pw,pp,pl,AR['over'][m],AR['under'][m],pa,pb)
    NBT['total'].append(r)
for mk_,rows in NBT.items():
    print('NBA',mk_)
    for r in rows: print(r['model'],r['n'],{k:round(v,4) for k,v in r.items() if k in('acc','logloss','mae')},[(b['th'],b['bets'],round(b['hit'],3),round(b['roi'],3)) for b in r['bets']])
LEARN['rules']=RULE_WF
BT=dict(football=FBT,nba=NBT,shop=SHOP,leagues=LQ,leagues_wf=LQ_WF,filters=FILT,learn=LEARN)
import pickle
# ---- final NBA models
fA,fB,fC,fD=fitreg(np.ones(len(NP),bool))
sd_fm=float(np.std(MAR-(fA.predict(G)+fB.predict(G))/2));sd_ft=float(np.std(TTL-(fC.predict(G)+fD.predict(G))/2))
muMa=(fA.predict(G)+fB.predict(G))/2;muTa=(fC.predict(G)+fD.predict(G))/2
ho=hasO&(sn>=2023)
lmF=LinearRegression().fit(np.c_[mkMar,muMa][ho],MAR[ho]);ltF=LinearRegression().fit(np.c_[mkTot,muTa][ho],TTL[ho])
sdBMf=float(np.std(MAR[ho]-lmF.predict(np.c_[mkMar,muMa][ho])));sdBTf=float(np.std(TTL[ho]-ltF.predict(np.c_[mkTot,muTa][ho])))
Zp=np.c_[lg_(mkH),lg_(np.clip(Pf['Features-LR'],.01,.99))]
# Features-LR in-sample for training blend uses OOS preds only where available
okp=ho&~np.isnan(Pf['Features-LR']);lpF=LogisticRegression(max_iter=1000).fit(Zp[okp],Yml[okp])
print('final sd',sd_fm,sd_ft,sdBMf,sdBTf)

# ================= backtest rows for strategy tester / season review =================
def _bt_rows():
    out={}
    I=lambda a,k:np.round(np.asarray(a,float)*k).astype(int)
    # football
    te=np.where(te_all)[0];curS=FBS
    cur_ix=[i for i in te if D.season.values[i]==curS];mid={i:j for j,i in enumerate(cur_ix)}
    R={k:[] for k in ('m','s','se','lg','ps','pm','o','pnl','ln','mi')};LG=list(LGN);SE=list(seasons)
    def add(i,m,s_,ps,pm,o,pnl,ln=0):
        if not(np.isfinite(ps) and np.isfinite(pm) and np.isfinite(o) and o>1): return
        R['m'].append(m);R['s'].append(s_);R['se'].append(SE.index(D.season.values[i]));R['lg'].append(LG.index(D.lg.values[i]))
        R['ps'].append(ps);R['pm'].append(pm);R['o'].append(o);R['pnl'].append(pnl);R['ln'].append(ln);R['mi'].append(mid.get(i,-1))
    for i in te:
        for k in range(3): add(i,0,k,ml_p[PRIM['ml']][i,k],mk[i,k],Bo3[i,k],(Bo3[i,k]-1) if y[i]==k else -1.)
        if okOU[i]:
            p=ou_p[PRIM['ou']][i];add(i,2,0,p,mOU[i],ovB[i],(ovB[i]-1) if yOU[i]==1 else -1.,2.5);add(i,2,1,1-p,1-mOU[i],unB[i],(unB[i]-1) if yOU[i]==0 else -1.,2.5)
        if okAH[i]:
            c=ah_c[PRIM['ah']][i];add(i,1,0,c,mAH[i],ahHB[i],profH[i],ahL[i]);add(i,1,1,1-c,1-mAH[i],ahAB[i],profA[i],-ahL[i])
    def flags(R):
        n=len(R['m']);t=[0]*n;f=[0]*n;i=0
        while i<n:
            j=i
            while j+1<n and R['m'][j+1]==R['m'][i] and R['mi'][j+1]==R['mi'][i] and R['se'][j+1]==R['se'][i] and R['s'][j+1]>R['s'][j]: j+=1
            g=range(i,j+1);a=max(g,key=lambda q:R['ps'][q]);b=max(g,key=lambda q:R['pm'][q]);t[a]=1;f[b]=1;i=j+1
        R['t']=t;R['f']=f
    flags(R)
    fb={k:(I(v,1000).tolist() if k in('ps','pm','pnl') else I(v,100).tolist() if k=='o' else I(v,4).tolist() if k=='ln' else v) for k,v in R.items()}
    fb['seasons']=['20'+x[:2]+'-'+x[2:] for x in SE];fb['lgs']=[LGN[x] for x in LG]
    fb['matches']=[[str(D.date.values[i])[:10],LGN[D.lg.values[i]],D.HomeTeam.values[i],D.AwayTeam.values[i],int(HG[i]),int(AG[i])] for i in cur_ix]
    out['football']=fb
    # nba
    idx=np.where(m_ev)[0];cur_ix=[i for i in idx if sn[i]==NBS];mid={i:j for j,i in enumerate(cur_ix)};SE=sorted(set(sn[idx].tolist()))
    R={k:[] for k in ('m','s','se','ps','pm','o','pnl','ln','mi')}
    def addn(i,m,s_,ps,pm,o,pnl,ln=0):
        if not(np.isfinite(ps) and np.isfinite(pm) and np.isfinite(o) and o>1): return
        for k,v in zip(('m','s','se','ps','pm','o','pnl','ln','mi'),(m,s_,SE.index(sn[i]),ps,pm,o,pnl,ln,mid.get(i,-1))): R[k].append(v)
    h=AR['hline'];L=AR['total']
    pwS,ppS,plS=cover(bM,sdv(sdBM),-np.nan_to_num(h));pwT,ppT,plT=cover(bT,sdv(sdBT),np.nan_to_num(L))
    for i in idx:
        p=cand[NPRIM][i]
        if np.isfinite(p): addn(i,0,0,p,mkH[i],AR['hml'][i],(AR['hml'][i]-1) if Yml[i]==1 else -1.);addn(i,0,2,1-p,1-mkH[i],AR['aml'][i],(AR['aml'][i]-1) if Yml[i]==0 else -1.)
        if np.isfinite(bM[i]):
            d=MAR[i]+h[i];c=pwS[i]/max(pwS[i]+plS[i],1e-9);mm=(1/AR['hsp'][i])/(1/AR['hsp'][i]+1/AR['asp'][i])
            addn(i,1,0,c,mm,AR['hsp'][i],(AR['hsp'][i]-1) if d>0 else -1. if d<0 else 0.,h[i]);addn(i,1,1,1-c,1-mm,AR['asp'][i],(AR['asp'][i]-1) if d<0 else -1. if d>0 else 0.,-h[i])
        if np.isfinite(bT[i]):
            d=TTL[i]-L[i];c=pwT[i]/max(pwT[i]+plT[i],1e-9);mm=(1/AR['over'][i])/(1/AR['over'][i]+1/AR['under'][i])
            addn(i,2,0,c,mm,AR['over'][i],(AR['over'][i]-1) if d>0 else -1. if d<0 else 0.,L[i]);addn(i,2,1,1-c,1-mm,AR['under'][i],(AR['under'][i]-1) if d<0 else -1. if d>0 else 0.,L[i])
    flags(R)
    nb={k:(I(v,1000).tolist() if k in('ps','pm','pnl') else I(v,100).tolist() if k=='o' else I(v,4).tolist() if k=='ln' else v) for k,v in R.items()}
    nb['seasons']=[f'{s-1}-{str(s)[2:]}' for s in SE]
    nb['matches']=[[str(NP.date.values[i])[:10],'NBA',NP.home.values[i],NP.away.values[i],int(NP.hpts.values[i]),int(NP.apts.values[i])] for i in cur_ix]
    out['nba']=nb;out['generated']=str(TODAY.date())
    open('bt_rows.json','w').write(json.dumps(out,ensure_ascii=False,separators=(',',':')))
    print('bt_rows',len(fb['m']),len(nb['m']),'cur matches',len(fb['matches']),len(nb['matches']))
_bt_rows()
exec(open('markets_live.py').read())
