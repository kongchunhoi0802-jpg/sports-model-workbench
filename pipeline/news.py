"""免費新聞來源：Google 新聞 + Bing 新聞 RSS（唔使 key、唔經中轉站搜尋）。
2026-12-31 起中轉站嘅 Google 搜尋變咗做垃圾結果（搜到字典、WhatsApp），所以改為自己搵新聞，再交畀 AI 讀。"""
import re,html,time,datetime as dt,urllib.parse as U,unicodedata
from email.utils import parsedate_to_datetime
import requests
UA={'User-Agent':'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126 Safari/537.36','Accept-Language':'en-GB,en;q=0.9'}
AL={'Ath Madrid':'Atletico Madrid','Ath Bilbao':'Athletic Bilbao','Sociedad':'Real Sociedad','Sociedad B':'Real Sociedad B','Betis':'Real Betis','Celta':'Celta Vigo','Vallecano':'Rayo Vallecano','Espanol':'Espanyol',
 'La Coruna':'Deportivo La Coruna','Santander':'Racing Santander','Sp Gijon':'Sporting Gijon','Oviedo':'Real Oviedo','Sp Lisbon':'Sporting CP','Sp Braga':'Braga','Guimaraes':'Vitoria Guimaraes','Estrela':'Estrela Amadora',
 "Nott'm Forest":'Nottingham Forest','Man United':'Manchester United','Man City':'Manchester City','Sheffield Weds':'Sheffield Wednesday','Peterboro':'Peterborough','Ein Frankfurt':'Eintracht Frankfurt',"M'gladbach":'Monchengladbach',
 'FC Koln':'Koln','Bielefeld':'Arminia Bielefeld','Milan':'AC Milan','Inter':'Inter Milan','Verona':'Hellas Verona','Paris SG':'PSG','St Etienne':'Saint-Etienne','Den Haag':'ADO Den Haag','For Sittard':'Fortuna Sittard','Nijmegen':'NEC Nijmegen',
 'Volos NFC':'Volos','Hearts':'Hearts','Hull':'Hull City','Nice':'OGC Nice','Lens':'RC Lens','Brest':'Stade Brestois','Nancy':'AS Nancy','Nacional':'CD Nacional','Andorra':'FC Andorra','Cambridge':'Cambridge United','Oxford':'Oxford United','Como':'Como 1907'}
STOP={'fc','afc','cf','ac','as','sc','cd','rc','real','united','city','county','athletic','sporting','racing','stade','club','town','b','de','la','le','los','new','san','golden','state','angeles'}
KW=re.compile(r'injur|ruled out|sidelin|suspend|doubt|miss(?:es|ing)?\b|unavailable|absen|return|fitness|knock|hamstring|line-?ups?|predicted|expected to|starting|\bXI\b|rotat|rest(?:ed|ing)|manager|sacked|appoint|form\b|unbeaten|winless|transfer|debut',re.I)
def _n(s): return unicodedata.normalize('NFKD',s or '').encode('ascii','ignore').decode().lower()
def _txt(s): return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',html.unescape(s or '')))).strip()
def _tok(t):
    W=[w for w in re.findall(r'[a-z0-9]+',_n(t)) if len(w)>2 or w.isdigit()];S=[w for w in W if w not in STOP];return S or W
def _hit(s,t):
    s=_n(s);return any(re.search(r'\b'+re.escape(w),s) for w in _tok(t))
def _rss(u):
    try: r=requests.get(u,headers=UA,timeout=15);r.raise_for_status()
    except Exception: return []
    o=[]
    for i in re.findall(r'<item>(.*?)</item>',r.text,re.S):
        f=lambda t:(re.findall(rf'<{t}(?:\s[^>]*)?>(.*?)</{t}>',i,re.S) or [''])[0].replace('<![CDATA[','').replace(']]>','')
        try: d=parsedate_to_datetime(_txt(f('pubDate')))
        except Exception: continue
        if d.tzinfo is None: d=d.replace(tzinfo=dt.timezone.utc)
        o.append(dict(t=_txt(f('title')),s=_txt(f('description')),u=html.unescape(f('link').strip()),d=d,src=_txt(f('source') or f('News:Source'))))
    return o
def _body(u):
    """讀新聞頁入面同傷兵／首發有關嘅段落（最多 1100 字）"""
    try:
        r=requests.get(u,headers=UA,timeout=12)
        if r.status_code!=200 or 'html' not in r.headers.get('content-type',''): return ''
        h=re.sub(r'(?is)<(script|style|nav|footer|aside)\b.*?</\1>',' ',r.text[:900000])
    except Exception: return ''
    P=[_txt(p) for p in re.findall(r'(?is)<(?:p|li)\b[^>]*>(.*?)</(?:p|li)>',h)]
    P=[p for p in P if 50<len(p)<900 and KW.search(p) and not re.search(r'cookie|newsletter|subscribe|gambl|18\+|sign up',p,re.I)]
    P.sort(key=lambda p:-len(KW.findall(p)));o='';seen=set()
    for p in P:
        if p in seen or len(o)+len(p)>1100: continue
        seen.add(p);o+=p+' '
    return o.strip()
def fetch(home,away,now,nba=False,days=14):
    """回傳 (文字, [{'title','uri'}], 兩隊都有提嘅新聞數)；搵唔到就 ('',[],0)"""
    H,A=AL.get(home,home),AL.get(away,away);ex=' NBA injury report' if nba else ' team news'
    g=lambda q:_rss(f'https://news.google.com/rss/search?hl=en-GB&gl=GB&ceid=GB:en&q='+U.quote(f'{q} when:{days}d'))
    b=lambda q:_rss('https://www.bing.com/news/search?format=rss&q='+U.quote(q))
    R=b(f'{H} vs {A}{ex}')+b(f'{H} {A}')+b(f'{H} {A} preview')+g(f'{H} vs {A}{ex}')
    both=lambda x:_hit(x['t']+' '+x['s'],home) and _hit(x['t']+' '+x['s'],away)
    ok=lambda x:0<=(now-x['d']).total_seconds()+3600<=days*86400+3600 and not re.search(r'\bwomen|\bu-?(?:18|19|21|23)\b|youth|\bwsl\b',x['t'],re.I)
    M=[x for x in R if ok(x) and both(x)]
    if len(M)<4 or sum('news.google.com' not in x['u'] for x in M)<2:  # 細聯賽：分開兩隊再搵
        for t,n in((H,home),(A,away)):
            c=' NBA injury' if nba else ' football injury'
            M+=[x for x in b(t+c)+g(t+c) if ok(x) and _hit(x['t'],n)][:5]
    S=set();L=[]
    for x in sorted(M,key=lambda x:(both(x),bool(re.search(r'team news|line-?up|injur|preview',x['t'],re.I)),x['d']),reverse=True):
        k=' '.join(re.findall(r'\w+',_n(x['t']))[:8])
        if k in S: continue
        S.add(k);L.append(x)
    B=[x for x in L if 'news.google.com' not in x['u']][:6];L=B+[x for x in L if 'news.google.com' in x['u']][:11-len(B)];out=[]  # Bing 有內文可以讀，留位優先
    src=[];nb=0
    for x in L:
        u=x['u']
        if 'bing.com' in u: u=(U.parse_qs(U.urlparse(u).query).get('url') or [u])[0]
        site=x['src'] or re.sub(r'^www\.','',U.urlparse(u).netloc)
        bd=''
        if nb<4 and 'news.google.com' not in u and 'bing.com' not in u:
            bd=_body(u);nb+=bool(bd)
        sn='' if _n(x['s']).startswith(_n(x['t'])[:40]) else x['s'][:300]
        out.append((bool(bd),f"[{(x['d']+dt.timedelta(hours=8)):%Y-%m-%d}｜{site}] {x['t'][:140]}{'。'+sn if sn else ''}{' 內文：'+bd if bd else ''}"))
        src.append((bool(bd),{'title':f"{site}：{x['t']}",'uri':u}))
    out.sort(key=lambda z:-z[0]);src.sort(key=lambda z:-z[0])
    return '\n'.join(z[1] for z in out)[:6500],[z[1] for z in src],sum(both(x) for x in L)
