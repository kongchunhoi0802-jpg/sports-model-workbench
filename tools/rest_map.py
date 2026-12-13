import json,glob,os,datetime,collections,re,sys
sys.path.insert(0,'/home/user/workspace/repo/pipeline');os.chdir('/home/user/workspace/repo/pipeline')
import pandas as pd
from season import FBL
# football-data league matches
dfs=[]
for f in sorted(glob.glob('fb/*.csv')):
    lg,s=re.match(r'fb/(\w+)_(\d+)',f).groups()
    try:d=pd.read_csv(f,encoding='latin1',usecols=lambda c:c in('Date','HomeTeam','AwayTeam'))
    except Exception:continue
    d=d.dropna();d['lg']=lg;dfs.append(d)
D=pd.concat(dfs);D['date']=pd.to_datetime(D['Date'],dayfirst=True,format='mixed').dt.date
D=D[D.date>=datetime.date(2019,7,1)]
fd=collections.defaultdict(set)
for r in D.itertuples(): fd[(r.lg,r.HomeTeam)].add(r.date);fd[(r.lg,r.AwayTeam)].add(r.date)
# espn
es=collections.defaultdict(set);ename={};slugs=collections.Counter()
EV=[]
for p in sorted(glob.glob('/tmp/all/*.json')):
    for dt,slug,cs,done in json.load(open(p)):
        if 'friendl' in slug:continue
        t=datetime.datetime.fromisoformat(dt.replace('Z','+00:00'))+datetime.timedelta(hours=1);d=t.date()
        for tid,nm,ha in cs: es[tid].add(d);ename[tid]=nm
        EV.append((d,slug,[c[0] for c in cs]))
def near(a,S): return a in S or a-datetime.timedelta(1) in S or a+datetime.timedelta(1) in S
byd=collections.defaultdict(set)
for tid,S in es.items():
    for d in S: byd[d].add(tid)
M={}
for k,ds in fd.items():
    if len(ds)<10:continue
    cnt=collections.Counter()
    for d in ds:
        ids=byd.get(d,set())|byd.get(d-datetime.timedelta(1),set())|byd.get(d+datetime.timedelta(1),set())
        cnt.update(ids)
    if not cnt:continue
    tid,ov=cnt.most_common(1)[0]
    if ov>=0.8*len(ds):M[k]=tid
print('mapped',len(M),'of',sum(1 for v in fd.values() if len(v)>=10))
# extra dates: espn dates for mapped team not near an fd league date of that team (any league code)
fdall=collections.defaultdict(set)
for (lg,t),ds in fd.items():
    if (lg,t) in M: fdall[M[(lg,t)]]|=ds
EX={}
for k,tid in M.items():
    ex=sorted(d for d in es[tid] if not near(d,fdall[tid]))
    EX['|'.join(k)]=[d.isoformat() for d in ex]
json.dump({'map':{'|'.join(k):v for k,v in M.items()},'name':{v:ename[v] for v in M.values()},'extra':EX},open('/tmp/rest_extra.json','w'))
import statistics
print('avg extra per team-season-ish',statistics.mean(len(v) for v in EX.values()))
for k in ['E0|Arsenal','E0|Man City','SP1|Real Madrid','E1|Leeds','N1|Feyenoord']:
    if k in EX:print(k,ename[M[tuple(k.split('|'))]],len(EX[k]),EX[k][-5:])
