import sqlite3,os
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
db.commit()
app=FastAPI();app.add_middleware(CORSMiddleware,allow_origins=["*"],allow_methods=["*"],allow_headers=["*"])
class Bet(BaseModel):
    date:str;sport:str='足球';match:str='';pick:str='';stake:float;odds:float;status:str='待定';kind:str='single';legs:str='';prob:Optional[float]=None
class St(BaseModel):
    status:Optional[str]=None
    legs:Optional[str]=None
    odds:Optional[float]=None
    stake:Optional[float]=None
COLS="id,date,sport,match,pick,stake,odds,status,kind,legs,prob"
def row(r):return dict(zip(COLS.split(','),r))
V=lambda v:v or 'anon'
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
if __name__=='__main__':
    import uvicorn;uvicorn.run(app,host='0.0.0.0',port=8000)
