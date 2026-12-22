"""球探走地大細（測試）：讀球探即時比分、10 間莊家走地大細盤同角球，搵「入球大」。
兩種方法：
  模型  ─ 用賽前大細盤估入球，按分鐘、比分、紅牌、聯賽校正計（對比皇冠）
  差價  ─ 唔靠模型：幾間莊家同一個盤去水後取中位數做公平價，搵慢咗嘅莊家
另外：出提示 3 分鐘後再睇盤口點郁（CLV）、記角球、按聯賽自動校正。
只係分析同紙上記錄；唔放今日精選。數據來源唔穩定，停咗會通知同喺網站顯示。"""
import json, math, re, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hkjc_live as H

BASE = 'https://live.titan007.com/vbsxml/'
HD = {'User-Agent': 'Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36', 'Referer': 'https://live.titan007.com/oldIndexall.aspx'}
BOOKS = {3: '皇冠', 1: '澳門', 8: 'Bet365', 12: '易勝博', 14: '偉德', 22: '10BET', 31: '利記', 35: '盈禾', 42: '18BET', 17: '明陞'}   # 12/16 晚加明陞（球探冇平博走地盤；12BET 同明陞數一樣，唔重複計）
EV_MIN, P_MIN, P_MAX = 0.05, 0.08, 0.92
ARB_MIN, ARB_BOOKS = 0.03, 4   # 差價：最少 4 間同盤，最好嗰間要高過公平價 3%
T_MIN, T_MAX = 30, 82   # v8：頭 30 分鐘唔出（v1–v7 模型頭 30 分鐘 79 注蝕 25%）
GAP = 0.5         # 盤口要比而家總入球高最少 0.5 球，貼住比分＝盤口未跟上入波
COOL = 180        # 入波後 3 分鐘內唔計（球探比分快過莊家盤口）
CLV_AT = 180      # 出提示 3 分鐘後再睇盤
PUSH_CAP = 6
CAL_AT = (60, 70)
LG_MIN, LG_K = 40, 30   # 聯賽校正：夠 40 個樣本先用；向整體校正收縮
GLB_MIN, CB_MIN = 100, 50   # 整體校正夠 100 個樣本先用；角球分組夠 50 個先用
K_LO, K_HI = 0.8, 1.35
DUO_ME = 0.02   # v8：模型收縮之後，雙重確認嘅模型期望值門檻改為 2%
W_LO, W_MIN_N = 0.2, 40   # 模型收縮：最少保留 20% 模型意見；夠 40 注已結算先自動校正
W_EVERY, W_STEP = 50, 0.1   # 定死規則（12/22）：每多 50 注已結算模型提示先檢查一次，每次最多郁 0.1，每次改動出新比重版本（w1、w2…）並通知
DUO = 0.03   # 雙重確認：模型同市場公平價都要高過 3%
VER = 'v8'   # v8 12/18 23:xx 起：頭 30 分鐘唔出、模型向市場收縮（自動校正）、淨係模型嘅提示唔顯示、賠率變化用市場計時間影響、記近 10 分鐘危險進攻； v7 12/17 00:xx 起：主流聯賽白名單、三重確認先推送、夜晚靜音、同價莊家只計一次； 版本：v6 12/16 20:3x 起皇冠冇賽前盤就用其他莊家賽前盤中位數；v5 12/16 18:xx 起加「跟市場」方法、只推送雙重確認、每朝總結、樣本里程碑；v1 舊規則；v2 12/16 08:30 起射正／危險進攻（只揀大）；v3 16:00 起大細都揀；v4 18:00 起加明陞、6間以上標籤
PREV = (('v7', '12/17 00:xx–12/18 23:xx，白名單、三重確認先推送'), ('v6', '12/16 20:30–00:15，冇皇冠賽前盤用其他莊家補'), ('v5', '12/16 18:30–20:30，加咗跟市場、只推雙重確認'), ('v4', '12/16 18:00–18:30，加咗明陞同 6間以上標籤'), ('v3', '12/16 16:00–18:00，大細都揀'), ('v2', '12/16 08:30–16:00，只揀大，加咗射正同危險進攻'), ('v1', '舊規則'))
# 技術統計（射正、危險進攻）：用球探 3180 場已完場比賽嘅上半場統計 → 下半場入球訓練（12 月 16 日）
STC = dict(sot=(1.5869, 1.0182, 2.2029, 0.03148), da=(4.6801, 0.0719, 1.5799, 0.01572))   # (常數, ×賽前盤, 標準差, 系數)；危險進攻以 10 次為單位
SF_LO, SF_HI, ST_TTL = 0.88, 1.15, 110
# 整體校正嘅起點：同一批歷史比賽顯示模型半場後估得準（只係高咗約 3%），所以用 0.97 做起點，走地樣本要好多先拉得郁
KG0, KG_K = 0.97, 300
MV_MIN, MV_STILL, MV_N = 0.03, 0.01, 3   # 跟市場：其他最少 3 間莊家 30–120 秒內一齊郁 3% 以上，呢間郁唔夠 1%
MILES = (50, 100, 150, 200, 300)
LAG_MAX = 60      # 比分同賠率讀取時間相差超過 60 秒：訊號作廢
QUIET = (23, 8)   # 夜晚 11 點至朝早 8 點唔推送（照記錄）
# 主流聯賽同盃賽白名單（球探名）；新增聯賽要出新版本號
WL = ('英超 英冠 西甲 意甲 德甲 法甲 葡超 荷甲 比甲 蘇超 土超 希臘超 波蘭超 瑞士超 奧地甲 丹麥超 挪超 瑞典超 俄超 美職業 墨西聯 巴西甲 阿甲 日職聯 韓K聯 澳洲甲 中超 沙地聯 '
      '英足總盃 英聯盃 西盃 意盃 德國盃 法國盃 葡盃 荷蘭盃 歐冠 歐聯 歐霸 歐協聯 亞冠 亞冠精英 世俱杯 世俱洲際杯 南美解放者盃').split()
def lg_ok(lg, name):
    return lg in WL and not re.search(r'U\d\d|青年|後備|預備|B隊|女|友誼', lg + name)
def quiet(now):
    h = datetime.fromtimestamp(now, HKT).hour; return h >= QUIET[0] or h < QUIET[1]
OFF_N, OFF_CLV, OFF_ROI = 30, -0.01, -0.05   # 自動停用：某種方法夠 30 注有 3 分鐘後賠率同結果，市場平均唔跟（< -1%）又蝕（< -5%）
DELAY_EV = 0.15   # 期望值超過 15%：疑似盤口延遲，照記但唔計成績
HKT = timezone(timedelta(hours=8))
S = dict(hist={}, ok=None, err='', fails=0, last_ok=0, n=0, live=0, upd=0, now=[], pushes=[], sc={}, bs={}, books=0, lgf={})

db = H.db
db.execute("""CREATE TABLE IF NOT EXISTS tt_tips(k TEXT PRIMARY KEY, ts REAL, tid TEXT, match TEXT, lg TEXT, side TEXT, line REAL, odds REAL,
  p REAL, pl REAL, fair REAL, ev REAL, minute REAL, gh INT, ga INT, l0 REAL, fh INT, fa INT, res TEXT, pnl REAL)""")
for col, ty in (('src', 'TEXT'), ('book', 'TEXT'), ('pc', 'REAL'), ('nb', 'INT'), ('ch', 'INT'), ('ca', 'INT'), ('l3', 'REAL'), ('o3', 'REAL'), ('g3', 'INT'), ('clv', 'REAL'),
                 ('ver', 'TEXT'), ('tags', 'TEXT'), ('cnt', 'INT'), ('ex3', 'REAL'), ('kf', 'REAL'), ('sot', 'TEXT'), ('da', 'TEXT'), ('sf', 'REAL'), ('me', 'REAL'), ('ae', 'REAL'), ('mv', 'REAL'), ('nm', 'INT'), ('da10', 'TEXT'), ('praw', 'REAL'), ('wsh', 'REAL'), ('wv', 'TEXT')):
    try: db.execute('ALTER TABLE tt_tips ADD COLUMN %s %s' % (col, ty))
    except Exception: pass
db.execute("CREATE TABLE IF NOT EXISTS tt_cal(k TEXT PRIMARY KEY, ts REAL, tid TEXT, minute INT, p REAL, g0 INT)")
for col in ('lg TEXT', 'cb TEXT'):
    try: db.execute('ALTER TABLE tt_cal ADD COLUMN ' + col)
    except Exception: pass
db.execute("CREATE TABLE IF NOT EXISTS tt_agg(minute INT PRIMARY KEY, n INT, sp REAL, sh INT, ll REAL)")
db.execute("CREATE TABLE IF NOT EXISTS tt_lg(lg TEXT PRIMARY KEY, n INT, sp REAL, sh INT)")
db.execute("CREATE TABLE IF NOT EXISTS tt_cb(cb TEXT PRIMARY KEY, n INT, sp REAL, sh INT)")
db.execute("CREATE TABLE IF NOT EXISTS tt_meta(k TEXT PRIMARY KEY, v TEXT)")   # 已推送記錄（雙重確認、每朝總結、里程碑），重開都唔會重複
db.commit()

def get(name):
    r = urllib.request.Request(BASE + name + '?r=007%d' % int(time.time() * 1000), headers=HD)
    with urllib.request.urlopen(r, timeout=20) as f: return f.read().decode('utf-8-sig', 'ignore')

def fl(x):
    try: return float(x)
    except Exception: return None

def lam_from_line(L):
    lo, hi = 0.3, 7.0
    for _ in range(40):
        m = (lo + hi) / 2; w, l = H.ou(dict(enumerate(H.pois(m, 15))), L, True)
        if w > l: hi = m
        else: lo = m
    return (lo + hi) / 2

def minute(a, now):
    try: y, mo, d, hh, mi, ss = [int(x) for x in a[12].split(',')]
    except Exception: return None
    el = (now - datetime(y, mo + 1, d, hh, mi, ss, tzinfo=HKT).timestamp()) / 60
    if a[13] == '1': return max(0.0, min(45.0, el))
    if a[13] == '2': return 45.0
    if a[13] == '3': return min(95.0, 45 + max(0.0, el))
    return None

def clean(x): return (x or '').split('<')[0].strip()

def ou_of(g):
    """莊家走地大細：(盤, 大 歐洲賠率, 細 歐洲賠率)；唔合理就 None"""
    if not g or len(g) < 13: return None
    L, oO, oU = fl(g[10]), fl(g[11]), fl(g[12])
    if L is None or not oO or not oU: return None
    dO, dU = 1 + oO, 1 + oU
    if 1 / dO + 1 / dU < 1.0: return None
    return L, dO, dU

def corners(s):
    """sCornerData[id]="...^...^角球主,角球客,..." → {id: (主, 客)}"""
    out = {}
    for tid, body in re.findall(r'sCornerData\[(\d+)\]="(.*?)"', s):
        p = body.split('^')
        if len(p) > 2:
            c = p[2].split(',')
            try: out[tid] = (int(c[0]), int(c[1]))
            except Exception: pass
    return out

def cbucket(c, t):
    if not c or t < 20: return None
    r = (c[0] + c[1]) / t; d = abs(c[0] - c[1])
    return ('角球多' if r >= 0.13 else '角球少' if r < 0.08 else '角球中') + ('、一面倒' if d >= 4 else '')

def kfit(n, sp, sh, k0=1.0, K=LG_K):
    """由「模型估再入球」同實際，反推剩餘入球要乘幾多（向 k0 收縮）"""
    if not n: return k0
    pm = min(.97, max(.03, sp / n)); prior = 1 - (1 - pm) ** k0
    pa = min(.97, max(.03, (sh + K * prior) / (n + K)))
    return max(K_LO, min(K_HI, math.log(1 - pa) / math.log(1 - pm)))

def kglob():   # 校正參數每多 100 個樣本先更新一次，唔會逐場改
    r = db.execute('SELECT SUM(n),SUM(sp),SUM(sh) FROM tt_agg').fetchone(); bk = (r[0] or 0) // 100 if r else 0
    if S.get('calb') == bk and 'kg_f' in S: return S['kg_f']
    S['calb'] = bk; S['fc'] = {}; S['kg_f'] = kfit(*r, k0=KG0, K=KG_K) if r and r[0] and r[0] >= GLB_MIN else KG0; S['kg'] = S['kg_f']
    return S['kg_f']

def wlog():
    try: return json.loads(meta('w|log') or '[]')
    except Exception: return []

def wfit():
    """模型收縮比例 w：p = 市場 + w ×（模型 − 市場）。規則定死：每多 W_EVERY 注已結算模型提示先檢查，揀 log loss 最細嘅 w，每次最多郁 W_STEP；有改就出新版本、記日期、通知"""
    rows = db.execute("SELECT COALESCE(praw,p),pc,side,res FROM tt_tips WHERE src='模型' AND pc IS NOT NULL AND res IN ('贏','贏半','輸','輸半')").fetchall()
    n = len(rows); L = wlog(); now = time.time()
    if not L:   # 開始版本化：沿用最近一次用緊嘅比重
        r = db.execute('SELECT wsh FROM tt_tips WHERE wsh IS NOT NULL ORDER BY ts DESC LIMIT 1').fetchone()
        L = [dict(v='w1', w=r[0] if r else 0.5, ts=now, n=n)]; meta('w|log', json.dumps(L)); meta('w|chk', n)
    cur = L[-1]; chk = int(float(meta('w|chk') or cur['n']))
    if n >= W_MIN_N and n >= chk + W_EVERY:
        def ll(w):
            t = 0.0
            for p, pc, sd, res in rows:
                q = min(.98, max(.02, pc + w * (p - pc))); t -= math.log(q if res in ('贏', '贏半') else 1 - q)
            return t
        best = min((ll(w / 10), w / 10) for w in range(int(W_LO * 10), 11))[1]
        new = round(max(cur['w'] - W_STEP, min(cur['w'] + W_STEP, best)), 2); meta('w|chk', n)
        if abs(new - cur['w']) > 1e-9:
            old = cur; cur = dict(v='w%d' % (len(L) + 1), w=new, ts=now, n=n); L.append(cur); meta('w|log', json.dumps(L))
            H.ntfy('球探走地：模型比重已調整（%s）' % cur['v'], f"模型佔比 {old['w']*100:.0f}% → {new*100:.0f}%，根據 {n} 注已結算模型提示。\n之後嘅提示記入 {cur['v']}，同之前分開計。", 3, 'gear')
    S['wsh'] = cur['w']; S['wv'] = cur['v']
    return cur['w']

def mdecay(g, t, L, ov, q):
    """用市場公平價反推剩餘入球，估 3 分鐘後冇入波公平賠率會變幾多（唔用模型，避免模型自己影響自己）"""
    if q is None or not (0.02 < q < 0.98): return None
    rem = max(4.0, 95.0 - t); rem3 = max(1.0, rem - 3)
    def tot(lm):
        out = {}; p = math.exp(-lm); k = 0
        while k < 15: out[g + k] = p; k += 1; p *= lm / k
        return out
    def pw(lm):
        w, l_ = H.ou(tot(lm), L, ov); return w / (w + l_) if w + l_ > 0 else None
    lo, hi = 0.001, 8.0
    for _ in range(40):   # 二分法：搵令到「大」（或「細」）公平概率 = 市場嗰個剩餘入球
        mid = (lo + hi) / 2; v = pw(mid)
        if v is None: return None
        if (v < q) == ov: lo = mid
        else: hi = mid
    lm = (lo + hi) / 2; lm3 = lm * rem3 / rem
    w0, l0_ = H.ou(tot(lm), L, ov); w3, l3_ = H.ou(tot(lm3), L, ov)
    return (1 + l3_ / w3) / (1 + l0_ / w0) if w0 > 0 and w3 > 0 else None

def da10(tid, now, v):
    """近 10 分鐘危險進攻（主:客）；只作記錄同顯示，未計入模型"""
    h = S.setdefault('dah', {}).setdefault(tid, [])
    if v and (not h or now - h[-1][0] >= 60): h.append((now, v[2], v[3])); del h[:-20]
    if not v or not h: return None
    old = next((x for x in h if 480 <= now - x[0] <= 900), None)
    return '%d:%d' % (v[2] - old[1], v[3] - old[2]) if old else None

def tech(tid, now):
    """讀球探詳情頁嘅即時技術統計：(主射正, 客射正, 主危險進攻, 客危險進攻)；冇就 None"""
    c = S.setdefault('st', {}).get(tid)
    if c and now - c[0] < ST_TTL: return c[1]
    v = None
    try:
        # 比賽進行中：詳情頁嘅數據係空，要讀即時檔 detailin.js 嘅 tT_f
        r = urllib.request.Request('https://livestatic.titan007.com/vbsxml/detailin.js?r=007%d&id=%s' % (int(now * 1000), tid), headers=dict(HD, Referer='https://live.titan007.com/'))
        with urllib.request.urlopen(r, timeout=12) as f: b = f.read().decode('utf-8', 'ignore')
        m = re.search(r'tT_f\[%s\]=\[(.*?)\];' % tid, b)
        if m:
            d = {int(k): (x, y) for k, x, y in re.findall(r"\[(\d+),'(\d+)','(\d+)'", m.group(1))}
            if 5 in d and 7 in d: v = (int(d[5][0]), int(d[5][1]), int(d[7][0]), int(d[7][1]))
    except Exception: v = c[1] if c else None
    S['st'][tid] = (now, v); return v

def stat_factor(t, L0, v):
    """射正、危險進攻比賽前盤預期多定少 → 剩餘入球乘幾多"""
    if not v or L0 is None or t < 15 or sum(v) == 0: return 1.0
    sc = t / 45.0; z = 0.0
    for key, x in (('sot', v[0] + v[1]), ('da', (v[2] + v[3]) / 10)):
        a, b, sd, co = STC[key]; z += co * (x - (a + b * L0) * sc) / (sd * math.sqrt(sc))
    return max(SF_LO, min(SF_HI, math.exp(z)))

def factor(lg, cb, kg):
    """整體 × 聯賽 × 角球，全部用未校正嘅原始模型樣本計（每 100 個樣本先更新）"""
    fc = S.setdefault('fc', {})
    if (lg, cb) not in fc: fc[(lg, cb)] = factor0(lg, cb, kg)
    return fc[(lg, cb)]
def factor0(lg, cb, kg):
    f = kg
    r = db.execute('SELECT n,sp,sh FROM tt_lg WHERE lg=?', [lg]).fetchone()
    if r and r[0] >= LG_MIN: f = kfit(*r, k0=kg)
    if cb:
        r = db.execute('SELECT n,sp,sh FROM tt_cb WHERE cb=?', [cb]).fetchone()
        if r and r[0] >= CB_MIN: f *= kfit(*r, k0=kg) / kg
    return max(K_LO, min(K_HI, f))

# 分組（12/22 定死）：每組夠 100 注已結算，連 95% 誤差計回報都仲係負，先停；未夠樣本一律唔停
GRP_N = 100
BT, BE = ('30–44 分', '45–59 分', '60–74 分', '75 分後'), ('期望值 5% 以下', '期望值 5–8%', '期望值 8% 以上')
def band_t(m): return BT[0 if m < 45 else 1 if m < 60 else 2 if m < 75 else 3]
def band_ev(e): return BE[0 if e < .05 else 1 if e < .08 else 2]
def rec_ci(rows):
    """_rec 加 95% 誤差範圍 ci"""
    o = _rec(rows); q = [r['pnl'] for r in rows if r['res'] and r['res'] != '冇結果' and not r['res'].startswith('無效')]; n = len(q)
    if n > 1: m = sum(q) / n; o['ci'] = round(1.96 * math.sqrt(sum((x - m) ** 2 for x in q) / (n - 1) / n), 4)
    return o
def bands(V):
    return [(g, [r for r in V if f(r) == g]) for G_, f in ((BT, lambda r: band_t(r['minute'] or 0)), (BE, lambda r: band_ev(r['ev'] or 0))) for g in G_]
def grpchk(now):
    for g, rows in bands(groups()[1]['全部']):
        o = rec_ci(rows)
        if o['settled'] < GRP_N or meta('offg|' + g) or o['roi'] + o.get('ci', 9) >= 0: continue
        why = f"{o['settled']} 注已結算，回報 {o['roi']*100:+.1f}%（誤差 ±{o['ci']*100:.1f}%）"
        meta('offg|' + g, datetime.fromtimestamp(now, HKT).strftime('%m/%d %H:%M') + '｜' + why)
        H.ntfy('球探走地：「%s」已自動停用' % g, f"{why}\n連誤差計都仲係負，已停推送、唔放主畫面；照繼續紙上記錄。", 3, 'warning')

def tags_of(x):
    t = []
    if x['t'] < 20: t.append('早段')
    if x['t'] >= 75: t.append('尾段')
    if x['book'] == '利記': t.append('利記')
    if not x.get('sot'): t.append('冇技術統計')
    if x.get('me') is not None and x.get('ae') is not None and x['me'] >= DUO_ME and x['ae'] >= DUO:
        t.append('雙重確認')
        if x['src'] == '跟市場': t.insert(0, '三重確認')
    if x['src'] == '模型' and '雙重確認' not in t: t.append('只模型')
    if (x.get('nb') or 0) >= 6: t.append('6間以上')
    if meta('off|' + x['src']) or any(meta('offg|' + g) for g in (band_t(x['t']), band_ev(x['ev']))): t.append('已停用')
    if x.get('l0o'): t.append('賽前盤用其他莊家')
    if re.search(r'U1\d|U2\d|青年|後備|預備|B隊', x['lg'] + x['match']): t.append('青年後備')
    return t

def step(P):
    now = time.time()
    try:
        t0 = time.time()
        def g_(n):
            try: return get(n)
            except Exception: return None
        names = ['bfdata_ut.js', 'sbCorner.js'] + ['goal%d.xml' % b if b != 3 else 'goalBf3.xml' for b in BOOKS]
        with ThreadPoolExecutor(6) as ex: R_ = dict(zip(names, ex.map(g_, names)))   # 同時讀（請求數目不變），比分同賠率時間差細好多
        s = R_['bfdata_ut.js']
        if s is None: raise ValueError('比分讀唔到')
        A = [x.split('^') for x in re.findall(r'A\[\d+\]="(.*?)"\.split', s)]
        if not A: raise ValueError('冇比賽資料（網站可能改咗格式）')
        G = {}
        for b in BOOKS:
            x_ = R_['goal%d.xml' % b if b != 3 else 'goalBf3.xml']
            G[b] = {m.split(',')[0]: m.split(',') for m in re.findall(r'<m>(.*?)</m>', x_)} if x_ else {}
        if not G[3]: raise ValueError('皇冠盤口讀唔到')
        S['lag'] = round(time.time() - t0, 1)
        try: CN = corners(R_['sbCorner.js'] or '')
        except Exception: CN = {}
        if S['ok'] is False: H.ntfy('球探走地數據恢復', '已經重新讀到球探數據，球探走地大球恢復。', 3, 'white_check_mark')
        S.update(ok=True, fails=0, last_ok=now, err='', books=sum(1 for b in G if G[b]))
    except Exception as e:
        S['fails'] += 1
        if S['fails'] >= 3:
            if S['ok'] is not False: H.ntfy('球探走地數據停咗', '連續 3 次讀唔到球探數據，球探走地大球暫停。恢復會再通知你。', 3, 'warning')
            S['ok'] = False; S['err'] = '球探數據停咗（連續 %d 次讀唔到：%s）' % (S['fails'], str(e)[:60])
        return
    S['n'] = len(A); hot = []; live = 0; fin = {}; cur = {}; kg = kglob(); S['kg'] = round(kg, 3); wsh = wfit()
    for a in A:
        if len(a) < 47: continue
        tid, st = a[0], a[13]
        if st in ('1', '2', '3', '-1'):   # 我買咗嘅場：記低比分同分鐘
            try:
                mt = minute(a, now) if st != '-1' else None
                S['bs'][clean(a[6]) + ' vs ' + clean(a[9])] = [int(a[14]), int(a[15]), '完場' if st == '-1' else '半場' if st == '2' else "%d'" % round(mt or 0), now]
            except Exception: pass
        if st == '-1':
            try: fin[tid] = (int(a[14]), int(a[15]))
            except Exception: pass
            continue
        if st not in ('1', '2', '3') or not P: continue
        live += 1
        t = minute(a, now); L0 = fl(a[46]); hc = fl(a[29]) or 0.0; l0o = False
        if t is None: continue
        if L0 is None:   # 皇冠冇開賽前盤：用其他莊家自己嘅賽前盤（每行最尾兩欄：讓球、大細）取中位數，最少 2 間
            rw = [G[b].get(tid) for b in BOOKS if b != 3]; rw = [r for r in rw if r and len(r) >= 40]
            ls = sorted(x for x in (fl(r[-1]) for r in rw) if x and 0.5 <= x <= 8)
            if len(ls) >= 2:
                L0 = ls[len(ls) // 2]; l0o = True
                hs = sorted(x for x in (fl(r[-2]) for r in rw) if x is not None and abs(x) <= 6); hc = hs[len(hs) // 2] if hs else 0.0
        try: gh, ga, rh, ra = int(a[14] or 0), int(a[15] or 0), int(a[18] or 0), int(a[19] or 0)
        except Exception: continue
        name = clean(a[6]) + ' vs ' + clean(a[9]); lg = clean(a[3]); cn = CN.get(tid)
        pv = S['sc'].get(tid)
        if not pv or pv[0] != gh + ga: S['sc'][tid] = pv = (gh + ga, now)
        bk = {b: ou_of(G[b].get(tid)) for b in BOOKS}; bk = {b: v for b, v in bk.items() if v}
        cur[tid] = (gh + ga, bk)
        cb = cbucket(cn, t); f = factor(lg, cb, kg)
        tv = tech(tid, now) if (st != '2' and T_MIN <= t <= T_MAX and bk and L0 is not None) else None
        sf = stat_factor(t, L0, tv); f *= sf; d10 = da10(tid, now, tv)
        lam = lam_from_line(L0 if L0 is not None else 2.5); lh, la = max(.15, (lam + hc) / 2), max(.15, (lam - hc) / 2)
        rmh, rma = H.mu(lh, t, rh, ra, gh - ga, P), H.mu(la, t, ra, rh, ga - gh, P)
        stt = dict(gh=gh, ga=ga, mh=f * rmh, ma=f * rma)
        _, _, _, tot = H.dist(stt)
        def fair3(L, ov=True):   # 3 分鐘後冇入波，模型估公平價會變幾多（大會升、細會跌；扣時間影響用）
            t3 = min(95.0, t + 3); s3 = dict(gh=gh, ga=ga, mh=f * H.mu(lh, t3, rh, ra, gh - ga, P), ma=f * H.mu(la, t3, ra, rh, ga - gh, P))
            w0, l0_ = H.ou(tot, L, ov); w3, l3_ = H.ou(H.dist(s3)[3], L, ov)
            return (1 + l3_ / w3) / (1 + l0_ / w0) if w0 > 0 and w3 > 0 else None
        if st != '2' and L0 is not None:
            pg = 1 - math.exp(-(rmh + rma))   # 記原始（未校正）概率，校正先唔會自己影響自己
            for cm in CAL_AT:
                if cm <= t < cm + 4:
                    db.execute('INSERT OR IGNORE INTO tt_cal(k,ts,tid,minute,p,g0,lg,cb) VALUES(?,?,?,?,?,?,?,?)', ['%s|%d' % (tid, cm), now, tid, cm, pg, gh + ga, lg, cb])
        if st == '2' or not (T_MIN <= t <= T_MAX) or now - pv[1] < COOL or not bk or not lg_ok(lg, name): continue
        base = dict(tid=tid, match=name, lg=lg, t=round(t), sc=[gh, ga], l0=L0, ch=cn and cn[0], ca=cn and cn[1],
                    sot=tv and '%d:%d' % tv[:2], da=tv and '%d:%d' % tv[2:], sf=round(sf, 3), l0o=l0o, da10=d10)
        # 大多數莊家開緊嘅盤（有皇冠就跟皇冠）
        cnt = {}
        for v in bk.values(): cnt[v[0]] = cnt.get(v[0], 0) + 1
        cr = bk.get(3); Lm = cr[0] if cr else max(cnt, key=lambda x: (cnt[x], -x))
        same = {b: v for b, v in bk.items() if abs(v[0] - Lm) < 1e-6}
        dv = {b: (1 / v[1]) / (1 / v[1] + 1 / v[2]) for b, v in same.items()}
        def uq(b):   # 同價莊家（同源）只計一次；唔計目標莊家同同佢一樣價嘅
            seen = {tuple(same[b][1:3])} if b in same else set(); out = []
            for k2 in sorted(same):
                tp = tuple(same[k2][1:3])
                if k2 == b or tp in seen: continue
                seen.add(tp); out.append(dv[k2])
            return out
        nbu = len(uq(None)); _u = sorted(uq(None)); pc = _u[len(_u) // 2] if _u else None
        def shr(w_, l_, ov, ref=None):   # 模型向市場收縮：唔計走盤部分，條件勝率 = 市場 + w ×（模型 − 市場）
            m_ = ref if ref is not None else (pc if pc is not None else dv.get(3))
            if m_ is None or w_ + l_ <= 0: return w_, l_
            m_ = m_ if ov else 1 - m_; pp = w_ + l_; qq = m_ + wsh * (w_ / pp - m_)
            return qq * pp, (1 - qq) * pp
        def dr3(L, ov):   # 3 分鐘後公平賠率變化：用市場公平價反推（v8）
            q_ = pc if pc is not None else dv.get(3)
            return mdecay(gh + ga, t, L, ov, None if q_ is None else (q_ if ov else 1 - q_))
        def duo(b, L, o, ov=True):   # 同一個價，模型計同其他莊家公平價計，各自期望值
            me = None
            if L0 is not None:
                w, l_ = shr(*H.ou(tot, L, ov), ov); me = round(w * (o - 1) - l_, 4)
            oth = sorted((x if ov else 1 - x) for x in uq(b)) if abs(L - Lm) < 1e-6 else []
            ae = round(oth[len(oth) // 2] * o - 1, 4) if len(oth) >= 3 else None
            return dict(me=me, ae=ae)
        # 方法一：模型（對比皇冠）
        if cr and cr[0] - (gh + ga) >= GAP:
            L = cr[0]
            for ov, sd in ((True, '大'), (False, '細')):
                dO = cr[1] if ov else cr[2]
                wR, _lR = H.ou(tot, L, ov); wO, lO = shr(wR, _lR, ov); ev = wO * (dO - 1) - lO; mk = dv[3] if ov else 1 - dv[3]
                if L0 is not None and ev >= EV_MIN and P_MIN <= wO <= P_MAX and abs(wO - mk) <= 0.25:
                    hot.append(dict(base, side=sd, src='模型', book='皇冠', line=L, odds=round(dO, 3), p=round(wO, 4), pl=round(lO, 4), fair=round(1 + lO / wO, 2) if wO else None,
                                    ev=round(ev, 4), mk=round(mk, 4), pc=pc and round(pc if ov else 1 - pc, 4), nb=nbu, dr=dr3(L, ov), kf=round(f, 3), praw=round(wR, 4), wsh=wsh, **duo(3, L, dO, ov)))
        # 方法三：跟市場（幾間莊家啱啱一齊郁，有一間未跟）
        hs = S['hist'].setdefault(tid, []); ref = next((h for h in reversed(hs) if 30 <= now - h[0] <= 120 and h[1] == gh + ga), None)
        hs.append((now, gh + ga, dict(bk))); del hs[:-4]
        if ref and len(same) >= MV_N + 1 and Lm - (gh + ga) >= GAP:
            dp = {b: dv[b] - (1 / ref[2][b][1]) / (1 / ref[2][b][1] + 1 / ref[2][b][2]) for b in same if b in ref[2] and abs(ref[2][b][0] - Lm) < 1e-6}
            for b, v in same.items():
                if b not in dp or abs(dp[b]) > MV_STILL: continue
                om = sorted(x for k2, x in dp.items() if k2 != b)
                if len(om) < MV_N: continue
                md = om[len(om) // 2]; ov = md > 0
                nm = sum(1 for x in om if (x if ov else -x) >= MV_MIN * 0.67)
                if abs(md) < MV_MIN or nm < MV_N: continue
                o = sorted((x if ov else 1 - x) for x in uq(b))
                if not o: continue
                q = o[len(o) // 2]
                od = v[1] if ov else v[2]; ev = q * od - 1
                if ev >= ARB_MIN and P_MIN <= q <= P_MAX:
                    mk = dv.get(3); mk = (mk if ov else 1 - mk) if mk is not None else q
                    hot.append(dict(base, side='大' if ov else '細', src='跟市場', book=BOOKS[b], line=Lm, odds=round(od, 3), p=round(q, 4), pl=round(1 - q, 4), fair=round(1 / q, 2),
                                    ev=round(ev, 4), mk=round(mk, 4), pc=round(q, 4), nb=nbu, dr=dr3(Lm, ov), kf=round(f, 3), mv=round(abs(md), 4), nm=nm, **duo(b, Lm, od, ov)))
        # 方法二：差價（唔靠模型）
        if nbu >= ARB_BOOKS and Lm - (gh + ga) >= GAP:
            for ov, sd in ((True, '大'), (False, '細')):
                best = None
                for b, v in same.items():
                    o = sorted((x if ov else 1 - x) for x in uq(b))   # 唔計自己（同同價莊家）嘅中位數
                    if not o: continue
                    q = o[len(o) // 2]
                    od = v[1] if ov else v[2]; ev = q * od - 1
                    if best is None or ev > best[1]: best = (b, ev, q, od)
                if best and best[1] >= ARB_MIN and P_MIN <= best[2] <= P_MAX:
                    mk = dv.get(3); mk = (mk if ov else 1 - mk) if mk is not None else best[2]
                    hot.append(dict(base, side=sd, src='差價', book=BOOKS[best[0]], line=Lm, odds=round(best[3], 3), p=round(best[2], 4), pl=round(1 - best[2], 4), fair=round(1 / best[2], 2),
                                    ev=round(best[1], 4), mk=round(mk, 4), pc=round(best[2], 4), nb=nbu, dr=dr3(Lm, ov), kf=round(f, 3), **duo(best[0], Lm, best[3], ov)))
    S['hist'] = {k: v for k, v in S['hist'].items() if k in cur}
    for k in [k for k, v in S['bs'].items() if now - v[3] > 6 * 3600]: S['bs'].pop(k, None)
    S['live'] = live; S['now'] = sorted(hot, key=lambda x: -x['ev']); S['upd'] = now
    S['st'] = {k: v for k, v in S.get('st', {}).items() if now - v[0] < 10800}
    S['pushes'] = [x for x in S['pushes'] if now - x < 3600]
    order = sorted(S['now'], key=lambda x: (-('三重確認' in tags_of(x)), -('雙重確認' in tags_of(x)), -x['ev']))   # 同一場先記最好嗰個
    for x in order:   # 鎖死：每場每種方法只記第一次；同一場只計先出嗰個
        k = {'模型': 't', '差價': 'a', '跟市場': 's'}[x['src']] + ('|' if x['side'] == '大' else 'u|') + x['tid']   # 大同細分開鎖
        tg = tags_of(x)
        if db.execute('SELECT 1 FROM tt_tips WHERE k=?', [k]).fetchone():   # 已記錄：之後先變成雙重確認，照推送一次（唔改記錄）
            if '三重確認' in tg and x['ev'] <= DELAY_EV and (x.get('ae') or 0) <= DELAY_EV: push(x, tg, now, later=True)
            continue
        cnt = 1
        if db.execute("SELECT 1 FROM tt_tips WHERE tid=? AND cnt=1 AND ver=?", [x['tid'], VER]).fetchone(): tg.append('同場重複'); cnt = 0
        if x['ev'] > DELAY_EV or (x.get('ae') or 0) > DELAY_EV: tg.append('疑似延遲'); cnt = 0
        if (S.get('lag') or 0) > LAG_MAX: tg.append('時間差作廢'); cnt = 0
        x['tags'] = tg; x['cnt'] = cnt
        ex3 = round(x['odds'] * x['dr'], 3) if x.get('dr') else None
        db.execute('INSERT INTO tt_tips(k,ts,tid,match,lg,side,line,odds,p,pl,fair,ev,minute,gh,ga,l0,src,book,pc,nb,ch,ca,ver,tags,cnt,ex3,kf,sot,da,sf,me,ae,mv,nm,da10,praw,wsh,wv) VALUES(%s)' % ','.join('?' * 38),
                   [k, now, x['tid'], x['match'], x['lg'], x['side'], x['line'], x['odds'], x['p'], x['pl'], x['fair'], x['ev'], x['t'], x['sc'][0], x['sc'][1], x['l0'],
                    x['src'], x['book'], x['pc'], x['nb'], x['ch'], x['ca'], VER, ','.join(tg), cnt, ex3, x['kf'], x['sot'], x['da'], x['sf'], x['me'], x['ae'], x.get('mv'), x.get('nm'), x.get('da10'), x.get('praw'), S.get('wsh'), S.get('wv')])
        if cnt and '三重確認' in tg and '已停用' not in tg: push(x, tg, now)
    clv(cur, now); settle(fin, now); daily(now); miles(); offchk(now); grpchk(now); db.commit()

OFF_SRC = ('模型', '差價', '跟市場')
def off_now():
    return {s_: meta('off|' + s_) for s_ in OFF_SRC if meta('off|' + s_)}

def offchk(now):
    """自動停用：v8 某種方法夠 30 注，3 分鐘後市場平均唔跟又蝕 → 停推送、唔再放主畫面（照紙上記錄），通知你；最近 30 注轉好就自動恢復"""
    _, G = groups()
    for s_ in OFF_SRC:
        rows = sorted(G.get(s_, []), key=lambda r: r['ts']); o = _rec(rows); was = meta('off|' + s_)
        if not was and o['settled'] >= OFF_N and o['clv_n'] >= OFF_N and o['clv'] < OFF_CLV and (o['roi'] or 0) < OFF_ROI:
            why = f"{o['settled']} 注已結算，回報 {(o['roi'] or 0)*100:+.1f}%，3 分鐘後市場平均 {o['clv']*100:+.1f}%"
            meta('off|' + s_, datetime.fromtimestamp(now, HKT).strftime('%m/%d %H:%M') + '｜' + why)
            H.ntfy('球探走地：「%s」已自動停用' % s_, f"{why}\n市場唔跟又蝕錢，已停推送、唔放主畫面；照繼續紙上記錄，最近 30 注轉好會自動恢復並通知你。", 3, 'warning')
        elif was:
            r30 = _rec(rows[-OFF_N:])
            if r30['clv_n'] >= 20 and (r30['clv'] or 0) > 0.01 and (r30['roi'] or 0) > 0:
                db.execute('DELETE FROM tt_meta WHERE k=?', ['off|' + s_])
                H.ntfy('球探走地：「%s」已自動恢復' % s_, f"最近 30 注：{one(r30)}", 3, 'white_check_mark')

def meta(k, v=None):
    if v is None: r = db.execute('SELECT v FROM tt_meta WHERE k=?', [k]).fetchone(); return r and r[0]
    db.execute('INSERT OR REPLACE INTO tt_meta VALUES(?,?)', [k, str(v)])

def push(x, tg, now, later=False):
    """只推送三重確認；每場每邊（大／細）只推一次；夜晚 11 點至朝早 8 點唔推"""
    pk = 'p|%s|%s' % (x['tid'], x['side'])
    if quiet(now) or meta(pk) or len(S['pushes']) >= PUSH_CAP: return
    meta(pk, now); S['pushes'].append(now)
    if True:
            why = {'模型': f"模型 {x['p']*100:.0f}%，皇冠 {x['mk']*100:.0f}%", '差價': f"{x['nb']} 間莊家公平價 {x['fair']:.2f}（{x['p']*100:.0f}%），{x['book']} 偏高",
                   '跟市場': f"{x.get('nm')} 間莊家 1 分鐘內一齊郁 {(x.get('mv') or 0)*100:.0f}%，{x['book']} 未跟"}[x['src']]
            if later: tg = tg + ['之前已記錄，而家先變三重確認，成績照第一次計']
            tt = ('\n標籤：' + '、'.join(tg)) if tg else ''
            if x.get('me') is not None and x.get('ae') is not None: tt = f"\n模型期望值 {x['me']*100:+.1f}%，市場期望值 {x['ae']*100:+.1f}%" + tt
            H.ntfy('球探走地%s球（測試・%s）' % (x['side'], '三重確認' if '三重確認' in tg else x['src']), f"{x['lg']}｜{x['match']}  {x['t']}' {x['sc'][0]}:{x['sc'][1]}\n{x['side']} {x['line']} @ {x['odds']:.2f}（{x['book']}）\n{why}，期望值 +{x['ev']*100:.1f}%{tt}\n只係測試準唔準，賠率會變", 3, 'soccer')

def verdict(o):
    if not o['settled']: return '未有結果'
    c = o['clv']; r = o['roi'] or 0
    if c is not None and c > 0.01 and r > 0: return '初步睇係好（市場跟我哋方向，又有錢賺）'
    if (c is not None and c < -0.01) or r < -0.05: return '初步睇唔好'
    return '未分到好定唔好'

def one(o): return (f"市場跟咗 {o['clv_up']}/{o['clv_n']} 次（3 分鐘後平均 {o['clv']*100:+.1f}%）；" if o['clv_n'] else '') + f"{o['settled']} 注已結算，中 {o['win']}，回報 {(o['roi'] or 0)*100:+.1f}%"

FILT_ODDS = (1.75, 2.50)   # 篩選版賠率範圍（起始值，未經足夠樣本驗證，之後按結果調整）
FILT_BAD = ('已停用', '尾段', '利記', '青年後備', '冇技術統計', '賽前盤用其他莊家', '疑似延遲', '時間差作廢', '同場重複')
FILT_T0 = 1797762600   # 2026-12-20 18:30 HKT：篩選版只計呢個時間之後嘅新注（條件係睇舊注定嘅，舊注唔計，避免自己騙自己）
def half_line(l):
    try: x = float(l) * 2
    except (TypeError, ValueError): return False
    return abs(x - round(x)) < 1e-6 and round(x) % 2 == 1   # 2.5、3.5 呢類：冇走盤／輸半，全贏或全輸
def filt_ok(r):
    """篩選版（只係另一個統計組，唔影響記錄同推送）：只要雙重確認、賠率喺範圍、避開尾段同可疑／低質素訊號"""
    t = (r['tags'] or '').split(',')
    return ('雙重確認' in t and not any(b in t for b in FILT_BAD) and r.get('odds') is not None and FILT_ODDS[0] <= r['odds'] <= FILT_ODDS[1]
            and (r.get('minute') or 0) < 75 and not half_line(r.get('line')) and (r.get('ts') or 0) >= FILT_T0)

def groups():
    cols = ['ts', 'res', 'pnl', 'p', 'src', 'side', 'tags', 'clv', 'g3', 'cnt', 'ver', 'odds', 'minute', 'line', 'ev']
    T = [dict(zip(cols, r)) for r in db.execute('SELECT %s FROM tt_tips' % ','.join(cols)).fetchall()]
    V = [r for r in T if r['ver'] == VER and r['cnt']]
    G = {'全部': V}
    for s_ in ('模型', '差價', '跟市場'): G[s_] = [r for r in V if r['src'] == s_]
    for s_ in ('大', '細'): G[s_] = [r for r in V if (r['side'] or '大') == s_]
    for t in TAGS: G[t] = [r for r in V if t in (r['tags'] or '').split(',')]
    G['單方法'] = [r for r in V if '雙重確認' not in (r['tags'] or '').split(',')]
    G['篩選版'] = [r for r in V if filt_ok(r)]
    G['篩選版細'] = [r for r in G['篩選版'] if (r['side'] or '大') == '細']
    return T, G

def miles():
    """某個方法／標籤夠 50、100… 注已結算，推送一次結果（夜晚靜音時遲啲先推）"""
    if quiet(time.time()): return
    _, G = groups()
    for g, rows in G.items():
        o = _rec(rows)
        for m in MILES:
            if o['settled'] >= m and not meta('m|%s|%s|%d' % (VER, g, m)):
                meta('m|%s|%s|%d' % (VER, g, m), 1)
                if m == max(x for x in MILES if x <= o['settled']):
                    H.ntfy('球探走地：%s 夠 %d 注' % (g, m), f"{VER}「{g}」：{one(o)}\n結論：{verdict(o)}\n{m} 注仍然係細樣本，只係參考", 3, 'bar_chart')

def daily(now):
    """每朝 8 點推送琴日總結"""
    d = datetime.fromtimestamp(now, HKT)
    if d.hour != 8 or meta('d|' + d.strftime('%Y%m%d')): return
    meta('d|' + d.strftime('%Y%m%d'), 1)
    t1 = datetime(d.year, d.month, d.day, tzinfo=HKT).timestamp(); t0 = t1 - 86400
    T, G = groups(); Y = [r for r in T if t0 <= r['ts'] < t1 and r['cnt']]
    if not Y: H.ntfy('球探走地：琴日總結', '琴日冇計成績嘅提示。', 3, 'bar_chart'); return
    o = _rec(Y); sub = '；'.join(f"{s_} {_rec([r for r in Y if r['src'] == s_])['settled']} 注 {(_rec([r for r in Y if r['src'] == s_])['roi'] or 0)*100:+.0f}%" for s_ in ('模型', '差價', '跟市場') if any(r['src'] == s_ for r in Y))
    a = _rec(G['全部']); t3 = _rec(G['三重確認'])
    H.ntfy('球探走地：琴日總結', f"琴日 {o['n']} 個提示：{one(o)}\n{sub}\n{VER} 累計：{one(a)}\n三重確認累計：{one(t3)}\n結論（三重確認）：{verdict(t3)}", 3, 'bar_chart')

def clv(cur, now):
    """出提示 3 分鐘後：同一間莊家個盤點郁。賠率跌（或者盤口升）＝市場跟我哋方向。中間入咗波就唔計。"""
    inv = {v: k for k, v in BOOKS.items()}
    for k, tid, ts, line, o, g0, book, ex3, sd in db.execute('SELECT k,tid,ts,line,odds,gh+ga,book,ex3,side FROM tt_tips WHERE o3 IS NULL AND g3 IS NULL AND ts<?', [now - CLV_AT]).fetchall():
        if now - ts > 1200: db.execute('UPDATE tt_tips SET g3=-1 WHERE k=?', [k]); continue
        c = cur.get(tid)
        if not c: continue
        g, bk = c; v = bk.get(inv.get(book, 3))
        if g != g0: db.execute('UPDATE tt_tips SET g3=? WHERE k=?', [g, k]); continue
        if not v: continue
        ov = sd != '細'; L3, d3 = v[0], (v[1] if ov else v[2])
        # 扣返時間影響：冇入波，「大」個價本身會升；同模型估嘅「應該升到」比較
        exp = ex3 or o
        cl = (exp / d3 - 1) if abs(L3 - line) < 1e-6 else (0.08 if (L3 > line) == ov else -0.08)   # 盤口升／跌半球大約當 8%
        db.execute('UPDATE tt_tips SET l3=?,o3=?,g3=?,clv=? WHERE k=?', [L3, round(d3, 3), g, round(cl, 4), k])

def settle(fin, now):
    for k, tid, line, o, sd in db.execute('SELECT k,tid,line,odds,side FROM tt_tips WHERE res IS NULL').fetchall():
        if tid in fin:
            fh, fa = fin[tid]; r = H.settle_ou(line, sd != '細', fh + fa); pnl = r * (o - 1) if r > 0 else r
            db.execute('UPDATE tt_tips SET fh=?,fa=?,res=?,pnl=? WHERE k=?', [fh, fa, {1: '贏', .5: '贏半', 0: '走盤', -.5: '輸半', -1: '輸'}[r], round(pnl, 4), k])
    for k, tid, mi, p, g0, ts, lg, cb in db.execute('SELECT k,tid,minute,p,g0,ts,lg,cb FROM tt_cal').fetchall():
        if tid in fin:
            hit = int(sum(fin[tid]) > g0); ll = -math.log(max(1e-6, p if hit else 1 - p))
            db.execute('INSERT INTO tt_agg VALUES(?,1,?,?,?) ON CONFLICT(minute) DO UPDATE SET n=n+1, sp=sp+excluded.sp, sh=sh+excluded.sh, ll=ll+excluded.ll', [mi, p, hit, ll])
            if lg: db.execute('INSERT INTO tt_lg VALUES(?,1,?,?) ON CONFLICT(lg) DO UPDATE SET n=n+1, sp=sp+excluded.sp, sh=sh+excluded.sh', [lg, p, hit])
            if cb: db.execute('INSERT INTO tt_cb VALUES(?,1,?,?) ON CONFLICT(cb) DO UPDATE SET n=n+1, sp=sp+excluded.sp, sh=sh+excluded.sh', [cb, p, hit])
            db.execute('DELETE FROM tt_cal WHERE k=?', [k])
        elif now - ts > 2 * 86400: db.execute('DELETE FROM tt_cal WHERE k=?', [k])
    for k, ts in db.execute('SELECT k,ts FROM tt_tips WHERE res IS NULL').fetchall():
        if now - ts > 2 * 86400: db.execute("UPDATE tt_tips SET res='冇結果',pnl=0 WHERE k=?", [k])

TABLES = ('tt_tips', 'tt_cal', 'tt_agg', 'tt_lg', 'tt_cb', 'tt_meta')
def dump(c):
    out = {}
    for t in TABLES:
        cols = [r[1] for r in c.execute('PRAGMA table_info(%s)' % t)]
        out[t] = dict(cols=cols, rows=[list(r) for r in c.execute('SELECT * FROM %s' % t).fetchall()])
    return out

def restore(d):
    for t in TABLES:
        x = d.get(t)
        if not x: continue
        if isinstance(x, list): cols, rows = None, x   # 舊格式
        else: cols, rows = x.get('cols'), x.get('rows', [])
        have = [r[1] for r in db.execute('PRAGMA table_info(%s)' % t)]
        for r in rows:
            cs = (cols or have)[:len(r)]; keep = [(c, v) for c, v in zip(cs, r) if c in have]
            db.execute('INSERT OR IGNORE INTO %s(%s) VALUES(%s)' % (t, ','.join(c for c, _ in keep), ','.join('?' * len(keep))), [v for _, v in keep])
    db.execute("UPDATE tt_tips SET res='無效（盤口未跟上入波）',pnl=0 WHERE (res IS NULL OR res NOT LIKE '無效%') AND line-(gh+ga)<0.5")
    db.execute("UPDATE tt_tips SET src='模型',book='皇冠' WHERE src IS NULL")
    db.execute("UPDATE tt_tips SET ver='v1',cnt=1 WHERE ver IS NULL")
    if db.execute("SELECT 1 FROM tt_tips WHERE ver='v3b'").fetchone():   # 12/16 重新編號（只做一次）：v3→v2、v3b→v3、v3c→v4
        db.execute("UPDATE tt_tips SET ver='v2' WHERE ver='v3'"); db.execute("UPDATE tt_tips SET ver='v3' WHERE ver='v3b'")
    db.execute("UPDATE tt_tips SET ver='v4' WHERE ver='v3c'")
    db.commit()

def _rec(T):
    st = [r for r in T if r['res'] and r['res'] != '冇結果' and not r['res'].startswith('無效')]; n = len(st); pnl = sum(r['pnl'] for r in st)
    cv = [r['clv'] for r in T if r['clv'] is not None]
    return dict(n=len(T), settled=n, win=sum(1 for r in st if r['pnl'] > 0), pnl=round(pnl, 2), roi=round(pnl / n, 4) if n else None,
                avgp=round(sum(r['p'] for r in st) / n, 3) if n else None,
                clv_n=len(cv), clv=round(sum(cv) / len(cv), 4) if cv else None, clv_up=sum(1 for x in cv if x > 0), clv_goal=sum(1 for r in T if r['g3'] is not None and r['g3'] >= 0 and r['clv'] is None))

TAGS = ('三重確認', '雙重確認', '只模型', '6間以上', '賽前盤用其他莊家', '早段', '尾段', '利記', '青年後備', '冇技術統計')
def summary(c):
    cols = ['ts', 'match', 'lg', 'line', 'odds', 'p', 'ev', 'minute', 'gh', 'ga', 'l0', 'fh', 'fa', 'res', 'pnl', 'src', 'book', 'pc', 'nb', 'ch', 'ca', 'l3', 'o3', 'g3', 'clv', 'ver', 'tags', 'cnt', 'ex3', 'kf', 'sot', 'da', 'sf', 'me', 'ae', 'side', 'mv', 'nm', 'tid', 'da10', 'wv']
    T = [dict(zip(cols, r)) for r in c.execute('SELECT %s FROM tt_tips ORDER BY ts DESC' % ','.join(cols)).fetchall()]
    for r in T: r['tg'] = [x for x in (r['tags'] or '').split(',') if x]
    V2 = [r for r in T if r['ver'] == VER]; V2c = [r for r in V2 if r['cnt']]; V1 = [r for r in T if r['ver'] == 'v1']; Vo = [r for r in T if r['ver'] == 'v2' and r['cnt']]; V3 = [r for r in T if r['ver'] == 'v3' and r['cnt']]
    Ag = c.execute('SELECT minute,n,sp,sh,ll FROM tt_agg ORDER BY minute').fetchall(); N = sum(r[1] for r in Ag)
    CB = c.execute('SELECT cb,n,sp,sh FROM tt_cb ORDER BY n DESC').fetchall()
    LG = c.execute('SELECT lg,n,sp,sh FROM tt_lg ORDER BY n DESC LIMIT 12').fetchall()
    kg = kglob()
    return dict(ok=S['ok'], err=S['err'], last_ok=S['last_ok'], upd=S['upd'], n=S['n'], live=S['live'], books=S['books'], ev_min=EV_MIN, arb_min=ARB_MIN, delay_ev=DELAY_EV, now=S['now'][:10], bs={k: v[:3] for k, v in S['bs'].items() if k in {r['match'] for r in T if r['ts'] > time.time() - 86400}},
                ver=VER, rec=_rec(V2c), v1=_rec(V1), v2=_rec(Vo), v2_src={s: _rec([r for r in Vo if r['src'] == s]) for s in ('模型', '差價')}, by_src={s: _rec([r for r in V2c if r['src'] == s]) for s in ('模型', '差價', '跟市場')}, off=off_now(), offg={r[0][5:]: r[1] for r in c.execute("SELECT k,v FROM tt_meta WHERE k LIKE 'offg|%'")}, grp_n=GRP_N, grp=[[g, rec_ci(q)] for g, q in bands(V2c)],
                wver=[dict(x, rec=_rec([r for r in V2c if r['wv'] == x['v']])) for x in wlog()], w_every=W_EVERY, w_step=W_STEP, mv_min=MV_MIN,
                by_side={s: _rec([r for r in V2c if (r['side'] or '大') == s]) for s in ('大', '細')}, by_ss={'%s%s' % (a, b): _rec([r for r in V2c if r['src'] == a and (r['side'] or '大') == b]) for a in ('模型', '差價', '跟市場') for b in ('大', '細')},
                prev=[dict(ver=v, note=nt, rec=_rec([r for r in T if r['ver'] == v and (r['cnt'] or v == 'v1')]),
                           ss={'%s%s' % (a, b): _rec([r for r in T if r['ver'] == v and (r['cnt'] or v == 'v1') and r['src'] == a and (r['side'] or '大') == b]) for a in ('模型', '差價') for b in ('大', '細')}) for v, nt in PREV],
                v1_src={s: _rec([r for r in V1 if r['src'] == s]) for s in ('模型', '差價')},
                by_tag={t: [_rec([r for r in V2c if t in r['tg']]), _rec([r for r in V2c if t not in r['tg']])] for t in TAGS},
                skip={t: _rec([r for r in V2 if t in r['tg']]) for t in ('同場重複', '疑似延遲', '時間差作廢')},
                duo=[dict(ts=r['ts'], tid=r['tid'], match=r['match'], lg=r['lg'], line=r['line'], odds=r['odds'], minute=r['minute'], sc=[r['gh'], r['ga']], side=r['side'] or '大',
                          fin=[r['fh'], r['fa']] if r['fh'] is not None else None, res=r['res'], pnl=r['pnl'], src=r['src'], book=r['book'], me=r['me'], ae=r['ae'], tg=r['tg'], cnt=r['cnt'],
                          g3=r['g3'], clv=r['clv'], ver=r['ver'], da10=r['da10']) for r in T if '雙重確認' in r['tg'] and time.time() - r['ts'] < 4 * 3600][:12],
                wl=WL, wsh=S.get('wsh'), t_min=T_MIN, lag=S.get('lag'), lag_max=LAG_MAX, quiet=QUIET, single=_rec([r for r in V2c if '雙重確認' not in r['tg']]), filt_rec=_rec(groups()[1]['篩選版']), filt_sm=_rec(groups()[1]['篩選版細']), filt_odds=FILT_ODDS,
                tri_rec=_rec([r for r in V2c if '三重確認' in r['tg']]), duo2_rec=_rec([r for r in V2c if '雙重確認' in r['tg'] and '三重確認' not in r['tg']]),
                duo_rec=_rec([r for r in T if '雙重確認' in r['tg'] and r['cnt'] and r['ver'] == VER]),
                kg=round(kg, 3), glb_min=GLB_MIN, kg0=KG0, st_n=3180, st_live=sum(1 for v in S.get('st', {}).values() if v[1]), cb_min=CB_MIN,
                last=[dict(ts=r['ts'], match=r['match'], lg=r['lg'], line=r['line'], odds=r['odds'], p=r['p'], ev=r['ev'], minute=r['minute'], sc=[r['gh'], r['ga']],
                           fin=[r['fh'], r['fa']] if r['fh'] is not None else None, res=r['res'], pnl=r['pnl'], src=r['src'], book=r['book'], nb=r['nb'],
                           cn=[r['ch'], r['ca']] if r['ch'] is not None else None, o3=r['o3'], l3=r['l3'], clv=r['clv'], g3=r['g3'], ex3=r['ex3'],
                           ver=r['ver'], tg=r['tg'], cnt=r['cnt'], kf=r['kf'], sot=r['sot'], da=r['da'], sf=r['sf'], me=r['me'], ae=r['ae'], side=r['side'] or '大', mv=r['mv'], nm=r['nm'], da10=r['da10']) for r in T[:40]],
                cal=dict(n=N, ll=round(sum(r[4] for r in Ag) / N, 4) if N else None, by=[[r[0], r[1], round(r[2] / r[1], 3), round(r[3] / r[1], 3)] for r in Ag]),
                cb=[[r[0], r[1], round(r[2] / r[1], 3), round(r[3] / r[1], 3), round(kfit(r[1], r[2], r[3], k0=kg) / kg, 3) if r[1] >= CB_MIN else None] for r in CB],
                lg=[[r[0], r[1], round(r[2] / r[1], 3), round(r[3] / r[1], 3), round(kfit(r[1], r[2], r[3], k0=kg), 3) if r[1] >= LG_MIN else None] for r in LG], lg_min=LG_MIN)
