"""每日更新原始數據：足球賽果/賠率、賽程、NBA 本季賽果、NBA 歷史收盤賠率（增量）。"""
import requests,json,os,datetime as dt,pandas as pd,time
from concurrent.futures import ThreadPoolExecutor
from season import TODAY,FBS,FB_START,NBS,FBL,fxfile
S=requests.Session();S.headers.update({'User-Agent':'Mozilla/5.0'})
def get(u,js=False,n=4):
    for i in range(n):
        try:
            r=S.get(u,timeout=30)
            if r.status_code==200: return r.json() if js else r.content
            if r.status_code==404: return None
        except Exception: pass
        time.sleep(2*(i+1))
    return None
os.makedirs('fb',exist_ok=True);os.makedirs('fx',exist_ok=True);os.makedirs('nba',exist_ok=True)
# 1) football-data.co.uk current season (+ 缺少的歷史季度一次性補齊，用作模型訓練)
for lg,*_ in FBL:
    b=get(f'https://www.football-data.co.uk/mmz4281/{FBS}/{lg}.csv')
    if b and len(b)>500: open(f'fb/{lg}_{FBS}.csv','wb').write(b);print('fb',lg,len(b))
    else: print('fb FAIL',lg)
    for y in range(FB_START-7,FB_START):
        s_=f'{y%100:02d}{(y+1)%100:02d}';fn=f'fb/{lg}_{s_}.csv'
        if os.path.exists(fn): continue
        b=get(f'https://www.football-data.co.uk/mmz4281/{s_}/{lg}.csv')
        if b and len(b)>500: open(fn,'wb').write(b);print('fb history',lg,s_)
b=get('https://www.football-data.co.uk/fixtures.csv')
if b: open('fixtures.csv','wb').write(b)
# 2) fixture lists：五大聯賽用 fixturedownload；其他聯賽用 ESPN（上月、本月、下月），轉成相同格式
def espn_month(a):
    esp,ym=a;j=get(f'https://site.api.espn.com/apis/site/v2/sports/soccer/{esp}/scoreboard?dates={ym}',js=True);out=[]
    for e in (j or {}).get('events',[]):
        c=e['competitions'][0];t={x['homeAway']:x for x in c['competitors']}
        if 'home' not in t or 'away' not in t: continue
        st=e['status']['type'];done=st.get('completed') and st.get('state')=='post'
        if st.get('state')=='post' and not done: continue  # 腰斬/取消
        out.append({'DateUtc':e['date'][:16].replace('T',' ')+':00Z','HomeTeam':t['home']['team']['displayName'],'AwayTeam':t['away']['team']['displayName'],
                    'HomeTeamScore':int(t['home']['score']) if done else None,'AwayTeamScore':int(t['away']['score']) if done else None,'id':e['id']})
    return out
mons=sorted({(TODAY+pd.Timedelta(days=d)).strftime('%Y%m') for d in (-35,-20,0,16,30)})
for lg,zh,esp,slug in FBL:
    fn=fxfile(lg)
    if slug:
        j=get(f'https://fixturedownload.com/feed/json/{slug}-{FB_START}',js=True)
    else:
        with ThreadPoolExecutor(4) as ex: L=[x for l in ex.map(espn_month,[(esp,m) for m in mons]) for x in l]
        j={x['id']:x for x in L};j=sorted(j.values(),key=lambda x:x['DateUtc']) if j else None
        if j and os.path.exists(fn):  # 保留較早已完場的賽果（供實盤結算）
            old=[x for x in json.load(open(fn)) if x.get('id') not in {y['id'] for y in j}];j=sorted(old+j,key=lambda x:x['DateUtc'])[-600:]
    if j: json.dump(j,open(fn,'w'));print('fx',lg,len(j))
    else: print('fx FAIL',lg)
# 3) NBA current season from ESPN (basketball-reference format)
NM={'LA Clippers':'Los Angeles Clippers'}
def day(d):
    j=get(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={d:%Y%m%d}&limit=50',js=True);out=[]
    for e in (j or {}).get('events',[]):
        if (e.get('season') or {}).get('type') not in (2,6,None): continue  # regular season (+NBA Cup) only
        c=e['competitions'][0];h=[t for t in c['competitors'] if t['homeAway']=='home'][0];a=[t for t in c['competitors'] if t['homeAway']=='away'][0]
        done=e['status']['type'].get('completed')
        ts=pd.Timestamp(e['date']).tz_convert('US/Eastern')
        out.append({'Date':ts.strftime('%a, %b %d, %Y'),'Start (ET)':ts.strftime('%I:%M%p').lstrip('0').lower()[:-1],
            'Visitor/Neutral':NM.get(a['team']['displayName'],a['team']['displayName']),'PTS':float(a['score']) if done else None,
            'Home/Neutral':NM.get(h['team']['displayName'],h['team']['displayName']),'PTS.1':float(h['score']) if done else None,'id':e['id'],'stype':e['season']['type']})
    return out
d0=dt.date(NBS-1,10,1);d1=min(dt.date(NBS,4,30),(TODAY+pd.Timedelta(days=12)).date())
days=[d0+dt.timedelta(n) for n in range((d1-d0).days+1)]
with ThreadPoolExecutor(10) as ex: rows=[r for l in ex.map(day,days) for r in l]
if len(rows)>50:
    df=pd.DataFrame(rows).drop_duplicates('id');df=df[(df['Home/Neutral']!='TBD')&(df['Visitor/Neutral']!='TBD')]
    df.to_csv(f'nba/{NBS}.csv',index=False);print('nba',NBS,len(df),'played',df['PTS'].notna().sum())
else: print('nba FAIL',len(rows))
# 4) NBA closing odds, incremental (last 6 days)
done=set()
if os.path.exists('nba_odds.jsonl'):
    for l in open('nba_odds.jsonl'): done.add(json.loads(l)['id'])
def odds(e):
    j=get(f"https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{e['id']}/competitions/{e['id']}/odds",js=True)
    it=next((x for x in (j or {}).get('items',[]) if x.get('overUnder') is not None and x.get('homeTeamOdds')),None)
    if not it: return dict(e,odds=None)
    ho,ao=it['homeTeamOdds'],it['awayTeamOdds']
    def line(t):
        for k in('close','current'):
            try: return float(t[k]['pointSpread']['american'])
            except Exception: pass
    return dict(e,odds=dict(prov=it['provider']['name'],hline=line(ho),total=it.get('overUnder'),over=it.get('overOdds'),under=it.get('underOdds'),hml=ho.get('moneyLine'),aml=ao.get('moneyLine'),hsp=ho.get('spreadOdds'),asp=ao.get('spreadOdds')))
def recent(d):
    j=get(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={d:%Y%m%d}&limit=50',js=True);ev=[]
    for e in (j or {}).get('events',[]):
        if not e['status']['type'].get('completed') or e['id'] in done: continue
        c=e['competitions'][0];h=[t for t in c['competitors'] if t['homeAway']=='home'][0];a=[t for t in c['competitors'] if t['homeAway']=='away'][0]
        ev.append(dict(id=e['id'],date=e['date'],home=h['team']['displayName'],away=a['team']['displayName'],hs=h.get('score'),as_=a.get('score'),type=e.get('season',{}).get('type')))
    return ev
with ThreadPoolExecutor(6) as ex:
    evs=[e for l in ex.map(recent,[(TODAY-pd.Timedelta(days=i)).date() for i in range(1,7)]) for e in l]
    new=[r for r in ex.map(odds,evs) if r]
with open('nba_odds.jsonl','a') as f:
    for r in new: f.write(json.dumps(r)+'\n')
print('nba odds new',len(new))
