import json,os,requests,concurrent.futures as cf
S=json.load(open('/tmp/evs.json'));s=requests.Session();s.headers['User-Agent']='Mozilla/5.0'
def one(x):
    sl,e=x;p=f'/tmp/fbs/{e}.json'
    if os.path.exists(p): return 1
    try:
        j=s.get(f'https://site.api.espn.com/apis/site/v2/sports/soccer/{sl}/summary?event={e}',timeout=20).json()
        c=j['header']['competitions'][0];T={t['homeAway']:t['team']['id'] for t in c['competitors']}
        sc={t['homeAway']:t.get('score') for t in c['competitors']}
        ev=[[(k.get('type') or {}).get('type'),(k.get('clock') or {}).get('value'),(k.get('clock') or {}).get('displayValue'),(k.get('team') or {}).get('id'),k.get('period'),k.get('scoringPlay')] for k in j.get('keyEvents',[])]
        pc=(j.get('pickcenter') or [{}])
        json.dump({'sl':sl,'T':T,'sc':sc,'done':c['status']['type'].get('completed'),'ev':ev,'pc':[{k:v for k,v in p.items() if k in('overUnder','overOdds','underOdds','drawOdds','spread')}|{'h':(p.get('homeTeamOdds') or {}).get('moneyLine'),'a':(p.get('awayTeamOdds') or {}).get('moneyLine'),'pv':(p.get('provider') or {}).get('name')} for p in pc]},open(p,'w'))
        return 1
    except Exception as ex: return 0
with cf.ThreadPoolExecutor(16) as X: r=list(X.map(one,S))
print(sum(r),len(r))
