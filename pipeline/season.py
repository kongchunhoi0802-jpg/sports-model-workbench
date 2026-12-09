import os,pandas as pd,datetime as dt
_t=os.environ.get('TODAY')
TODAY=pd.Timestamp(_t) if _t else pd.Timestamp(dt.datetime.utcnow().date())
# football season code e.g. '2627' (season starts July)
_y=TODAY.year if TODAY.month>=7 else TODAY.year-1
FBS=f'{_y%100:02d}{(_y+1)%100:02d}';FB_START=_y
# NBA season named by end year (Oct start; Aug cutover)
NBS=TODAY.year+1 if TODAY.month>=8 else TODAY.year
# 足球聯賽：(football-data 代號, 中文名, ESPN 代號, fixturedownload 名稱；None = 用 ESPN 賽程/賽果)
FBL=[('E0','英超','eng.1','epl'),('SP1','西甲','esp.1','la-liga'),('I1','意甲','ita.1','serie-a'),('D1','德甲','ger.1','bundesliga'),('F1','法甲','fra.1','ligue-1'),
     ('E1','英冠','eng.2',None),('E2','英甲','eng.3',None),('SC0','蘇超','sco.1',None),('N1','荷甲','ned.1',None),('B1','比甲','bel.1',None),
     ('P1','葡超','por.1',None),('T1','土超','tur.1',None),('G1','希超','gre.1',None),('D2','德乙','ger.2',None),('I2','意乙','ita.2',None),
     ('SP2','西乙','esp.2',None),('F2','法乙','fra.2',None)]
def fxfile(code):
    s=next(x[3] for x in FBL if x[0]==code);return f"fx/{s or 'espn-'+code}.json"
