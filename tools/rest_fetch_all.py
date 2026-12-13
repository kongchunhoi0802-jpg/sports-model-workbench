import json,urllib.request,datetime,os,concurrent.futures as cf,gzip
d0=datetime.date(2019,7,1);d1=datetime.date(2026,12,14)
ds=[d0+datetime.timedelta(i) for i in range((d1-d0).days+1)]
def get(d):
    p=f'/tmp/all/{d:%Y%m%d}.json'
    if os.path.exists(p):return 0
    for _ in range(3):
        try:
            r=urllib.request.urlopen(urllib.request.Request(f'https://site.api.espn.com/apis/site/v2/sports/soccer/all/scoreboard?dates={d:%Y%m%d}&limit=1000',headers={'Accept-Encoding':'gzip'}),timeout=30).read()
            try:r=gzip.decompress(r)
            except:pass
            j=json.loads(r);out=[]
            for e in j.get('events',[]):
                c=e['competitions'][0];out.append([e['date'],(e.get('season') or {}).get('slug',''),[[x['team'].get('id'),x['team'].get('displayName'),x.get('homeAway')] for x in c['competitors']],e['status']['type'].get('completed')])
            json.dump(out,open(p,'w'));return len(out)
        except Exception as ex: err=ex
    return -1
with cf.ThreadPoolExecutor(16) as ex: r=list(ex.map(get,ds))
print(len(ds),sum(1 for x in r if x<0),'failed')
