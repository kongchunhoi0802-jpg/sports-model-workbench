import sqlite3,os,hashlib,secrets,time,re
from fastapi import FastAPI,Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List,Optional
DB=os.path.join(os.path.dirname(os.path.abspath(__file__)),'bets.db')
db=sqlite3.connect(DB,check_same_thread=False)
db.execute("CREATE TABLE IF NOT EXISTS bets(id INTEGER PRIMARY KEY AUTOINCREMENT,visitor TEXT,date TEXT,sport TEXT,match TEXT,pick TEXT,stake REAL,odds REAL,status TEXT)")
for ddl in ("ALTER TABLE bets ADD COLUMN kind TEXT DEFAULT 'single'","ALTER TABLE bets ADD COLUMN legs TEXT DEFAULT ''","ALTER TABLE bets ADD COLUMN prob REAL"):
    try: db.execute(ddl)
    except sqlite3.OperationalError: pass
db.execute("CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY,salt TEXT,hash TEXT,created TEXT)")
db.execute("CREATE TABLE IF NOT EXISTS links(visitor TEXT PRIMARY KEY,owner TEXT)")  # 多部機共用同一份記錄：visitor 跟 owner 嘅記錄
for ddl in ("ALTER TABLE users ADD COLUMN trial_h REAL","ALTER TABLE users ADD COLUMN expires REAL"):  # 限時體驗帳戶：第一次登入開始計時
    try: db.execute(ddl)
    except sqlite3.OperationalError: pass
db.commit()
app=FastAPI();app.add_middleware(CORSMiddleware,allow_origins=["*"],allow_methods=["*"],allow_headers=["*"])
# 2026-12-15 起資料搬咗去 Supabase：舊網址（Perplexity）嘅 /api/* 全部轉發過去，兩邊用同一份記錄
SUPA='https://gcdlnuluzfrusxjdfybt.supabase.co/functions/v1/api'
from fastapi import Request
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool
@app.middleware('http')
async def _fwd(request:Request,call_next):
    if request.url.path.startswith('/api/') and os.environ.get('LOCAL_API')!='1':
        import urllib.request,urllib.error
        body=await request.body();h={'content-type':'application/json'}
        if request.headers.get('x-visitor-id'): h['x-visitor-id']=request.headers['x-visitor-id']
        def go():
            r=urllib.request.Request(SUPA+request.url.path+(('?'+request.url.query) if request.url.query else ''),data=body or None,headers=h,method=request.method)
            try:
                with urllib.request.urlopen(r,timeout=30) as f: return f.status,f.read()
            except urllib.error.HTTPError as e: return e.code,e.read()
            except Exception as e: return 502,b'{"err":"upstream"}'
        st,data=await run_in_threadpool(go)
        return Response(data,status_code=st,media_type='application/json',headers={'Access-Control-Allow-Origin':'*'})
    return await call_next(request)
class Bet(BaseModel):
    date:str;sport:str='足球';match:str='';pick:str='';stake:float;odds:float;status:str='待定';kind:str='single';legs:str='';prob:Optional[float]=None
class St(BaseModel):
    status:Optional[str]=None
    legs:Optional[str]=None
    odds:Optional[float]=None
    stake:Optional[float]=None
COLS="id,date,sport,match,pick,stake,odds,status,kind,legs,prob"
def row(r):return dict(zip(COLS.split(','),r))
def _purge():
    """限時帳戶到期：刪除帳戶、佢嘅注單同登入連結。"""
    for (n,) in db.execute("SELECT name FROM users WHERE expires IS NOT NULL AND expires<?",[time.time()]).fetchall():
        o='u:'+n;db.execute("DELETE FROM bets WHERE visitor=?",[o]);db.execute("DELETE FROM links WHERE owner=?",[o]);db.execute("DELETE FROM users WHERE name=?",[n])
        print('trial expired',n,flush=True)
    db.commit()
def V(v):
    _purge()
    v=v or 'anon';r=db.execute("SELECT owner FROM links WHERE visitor=?",[v]).fetchone()
    return r[0] if r else v
@app.get('/api/bets')
def lst(x_visitor_id:Optional[str]=Header(None)):
    return [row(r) for r in db.execute(f"SELECT {COLS} FROM bets WHERE visitor=? ORDER BY id",[V(x_visitor_id)]).fetchall()]
@app.post('/api/bets/bulk')
def bulk(items:List[Bet],x_visitor_id:Optional[str]=Header(None)):
    for b in items: db.execute("INSERT INTO bets(visitor,date,sport,match,pick,stake,odds,status,kind,legs,prob) VALUES(?,?,?,?,?,?,?,?,?,?,?)",[V(x_visitor_id),b.date,b.sport,b.match,b.pick,b.stake,b.odds,b.status,b.kind,b.legs,b.prob])
    db.commit();return {'added':len(items)}
@app.post('/api/bets',status_code=201)
def add(b:Bet,x_visitor_id:Optional[str]=Header(None)):
    c=db.execute("INSERT INTO bets(visitor,date,sport,match,pick,stake,odds,status,kind,legs,prob) VALUES(?,?,?,?,?,?,?,?,?,?,?)",[V(x_visitor_id),b.date,b.sport,b.match,b.pick,b.stake,b.odds,b.status,b.kind,b.legs,b.prob]);db.commit();return {'id':c.lastrowid}
@app.patch('/api/bets/{i}')
def upd(i:int,s:St,x_visitor_id:Optional[str]=Header(None)):
    f=[(k,v) for k,v in (('status',s.status),('legs',s.legs),('odds',s.odds),('stake',s.stake)) if v is not None]
    if f: db.execute("UPDATE bets SET "+",".join(k+"=?" for k,_ in f)+" WHERE id=? AND visitor=?",[v for _,v in f]+[i,V(x_visitor_id)]);db.commit()
    return {'ok':True}
@app.delete('/api/bets/{i}')
def dele(i:int,x_visitor_id:Optional[str]=Header(None)):
    db.execute("DELETE FROM bets WHERE id=? AND visitor=?",[i,V(x_visitor_id)]);db.commit();return {'ok':True}
class Cl(BaseModel):
    code:str
class Rq(BaseModel):
    k:str
_RQ={}
@app.post('/api/ai_req')
def ai_req(q:Rq,x_visitor_id:Optional[str]=Header(None)):
    """賽程撳「要 AI 分析」：轉發去 ntfy，GitHub 下次更新（約 15 分鐘）會讀到。每日最多 10 場。"""
    import urllib.request,json as _j
    v=V(x_visitor_id)
    if not v.startswith('u:'): return {'ok':False,'msg':'請先登入'}
    d=time.strftime('%Y-%m-%d',time.gmtime(time.time()+8*3600));L=_RQ.setdefault(d,set())
    if q.k in L: return {'ok':True,'msg':'已經要求咗'}
    if len(L)>=10: return {'ok':False,'msg':'今日已經要求咗 10 場，聽日再試'}
    try:
        tp=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'.ntfy_topic')).read().strip()
        urllib.request.urlopen(urllib.request.Request('https://ntfy.sh/'+tp,data=_j.dumps({'k':q.k}).encode(),method='POST'),timeout=10).read()
    except Exception as e: return {'ok':False,'msg':'傳送失敗，遲啲再試'}
    L.add(q.k);return {'ok':True,'msg':'已收到'}
@app.get('/api/me')
def me(x_visitor_id:Optional[str]=Header(None)):
    v=V(x_visitor_id);n=db.execute("SELECT COUNT(*) FROM bets WHERE visitor=?",[v]).fetchone()[0];print('me',v,n,flush=True)
    ex=db.execute("SELECT expires FROM users WHERE name=?",[v[2:]]).fetchone() if v.startswith('u:') else None
    return {'code':v,'n':n,'user':v[2:] if v.startswith('u:') else None,'expires':ex[0] if ex and ex[0] else None}
@app.post('/api/claim')
def claim(c:Cl,x_visitor_id:Optional[str]=Header(None)):
    me_=x_visitor_id or 'anon';cur_=V(me_);code=c.code.strip()
    if len(code)<8 or code=='anon' or me_=='anon': return {'moved':0,'linked':False}
    tgt=V(code)
    if tgt==cur_: return {'moved':0,'linked':True,'same':True}
    n=db.execute("SELECT COUNT(*) FROM bets WHERE visitor=?",[tgt]).fetchone()[0]
    if not n and not db.execute("SELECT 1 FROM links WHERE owner=?",[tgt]).fetchone(): return {'moved':0,'linked':False}
    m=db.execute("UPDATE bets SET visitor=? WHERE visitor=?",[tgt,cur_]).rowcount  # 呢部機原有嘅注單併入共用記錄
    db.execute("UPDATE links SET owner=? WHERE owner=?",[tgt,cur_])
    db.execute("INSERT OR REPLACE INTO links(visitor,owner) VALUES(?,?)",[me_,tgt])
    if cur_!=me_: db.execute("INSERT OR REPLACE INTO links(visitor,owner) VALUES(?,?)",[cur_,tgt])
    db.commit();return {'moved':m,'linked':True,'n':n+m}
# ---------- 帳戶登入：每個瀏覽器登入一次，之後跟住帳戶共用同一份記錄 ----------
class Acc(BaseModel):
    name:str;pw:str
FAIL={}
def _h(pw,salt): return hashlib.pbkdf2_hmac('sha256',pw.encode(),bytes.fromhex(salt),200000).hex()
def _attach(me_,owner):
    cur_=V(me_);m=0
    if cur_!=owner:
        m=db.execute("UPDATE bets SET visitor=? WHERE visitor=?",[owner,cur_]).rowcount
        if not cur_.startswith('u:'):
            db.execute("UPDATE links SET owner=? WHERE owner=?",[owner,cur_])
            if cur_!=me_ and cur_!='anon': db.execute("INSERT OR REPLACE INTO links(visitor,owner) VALUES(?,?)",[cur_,owner])
    db.execute("INSERT OR REPLACE INTO links(visitor,owner) VALUES(?,?)",[me_,owner]);db.commit()
    return m
def _ok_name(n): return bool(re.fullmatch(r'[A-Za-z0-9_.\-\u4e00-\u9fff]{2,20}',n))
@app.post('/api/register')
def register(a:Acc,x_visitor_id:Optional[str]=Header(None)):
    if os.environ.get('ALLOW_REGISTER')!='1': return {'ok':False,'err':'已關閉自行註冊，請向網站主人索取帳戶。'}
    n=a.name.strip()
    if not x_visitor_id: return {'ok':False,'err':'連線有問題，請重新整理再試。'}
    if not _ok_name(n): return {'ok':False,'err':'帳戶名要 2 至 20 個字，只可以用中英文、數字、底線或者點。'}
    if len(a.pw)<6: return {'ok':False,'err':'密碼最少要 6 個字。'}
    if db.execute("SELECT 1 FROM users WHERE lower(name)=lower(?)",[n]).fetchone(): return {'ok':False,'err':'呢個帳戶名已經有人用，請換一個，或者直接登入。'}
    salt=secrets.token_hex(16);db.execute("INSERT INTO users VALUES(?,?,?,?)",[n,salt,_h(a.pw,salt),time.strftime('%Y-%m-%d %H:%M')])
    m=_attach(x_visitor_id,'u:'+n);return {'ok':True,'user':n,'moved':m}
@app.post('/api/login')
def login(a:Acc,x_visitor_id:Optional[str]=Header(None)):
    n=a.name.strip();k=n.lower();f=[t for t in FAIL.get(k,[]) if time.time()-t<900]
    if not x_visitor_id: return {'ok':False,'err':'連線有問題，請重新整理再試。'}
    if len(f)>=5: return {'ok':False,'err':'錯咗太多次，請 15 分鐘後再試。'}
    _purge();r=db.execute("SELECT name,salt,hash,trial_h,expires FROM users WHERE lower(name)=lower(?)",[n]).fetchone()
    if not r or not secrets.compare_digest(_h(a.pw,r[1]),r[2]):
        FAIL[k]=f+[time.time()];return {'ok':False,'err':'帳戶名或者密碼唔啱（限時體驗帳戶到期後會自動刪除）。'}
    if r[3] and not r[4]: db.execute("UPDATE users SET expires=? WHERE name=?",[time.time()+r[3]*3600,r[0]]);db.commit()
    FAIL.pop(k,None);m=_attach(x_visitor_id,'u:'+r[0]);return {'ok':True,'user':r[0],'moved':m}
@app.post('/api/logout')
def logout(x_visitor_id:Optional[str]=Header(None)):
    if x_visitor_id: db.execute("DELETE FROM links WHERE visitor=?",[x_visitor_id]);db.commit()
    return {'ok':True}
import hkjc_live
@app.get('/api/live_value')
def live_value(): return hkjc_live.summary()
if os.environ.get('HKJC_LIVE','1')=='1': hkjc_live.start()
if __name__=='__main__':
    import uvicorn;uvicorn.run(app,host='0.0.0.0',port=8000)
