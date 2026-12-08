import os,pandas as pd,datetime as dt
_t=os.environ.get('TODAY')
TODAY=pd.Timestamp(_t) if _t else pd.Timestamp(dt.datetime.utcnow().date())
# football season code e.g. '2627' (season starts July)
_y=TODAY.year if TODAY.month>=7 else TODAY.year-1
FBS=f'{_y%100:02d}{(_y+1)%100:02d}';FB_START=_y
# NBA season named by end year (Oct start; Aug cutover)
NBS=TODAY.year+1 if TODAY.month>=8 else TODAY.year
