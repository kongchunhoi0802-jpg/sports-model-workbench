"""由實盤結果同賽後檢討學習：
1. 按類別（項目＋盤口，足球再分聯賽）統計模型推介嘅實盤結果同「模型估錯」比例；
   樣本夠大而又長期蝕，就自動收緊（要更高期望值先推介）或者暫停推介嗰類注。
2. 將最近嘅 AI 檢討教訓存低，下次 AI 賽前分析會一齊參考。
輸出 learn.json，並寫入 data.json 嘅 track.learn。"""
import json, os, math, datetime as dt
MIN_N, BLOCK_N = 50, 100
now = dt.datetime.now(dt.timezone.utc)
T = json.load(open('track.json')) if os.path.exists('track.json') else {'matches': {}}
R = json.load(open('review.json')) if os.path.exists('review.json') else {}
# 學習員 AI 有判斷就用佢嘅（睇埋技術統計），冇先用規則判斷
LJ = (json.load(open('learner.json')) if os.path.exists('learner.json') else {}).get('judge', {})
def rec(r):
    return (r.get('ps') or 0) >= .5 and max(r.get('ev') or -1, r.get('evb') or -1) > (-.01 if 'evb' in r else -.03)
C = {}
def add(k, pnl, tag):
    c = C.setdefault(k, {'n': 0, 'w': 0, 'pnl': 0., 'ss': 0., 'loss': 0, 'miss': 0})
    c['n'] += 1; c['w'] += pnl > 0; c['pnl'] += pnl; c['ss'] += pnl * pnl
    if pnl < 0:
        c['loss'] += 1; c['miss'] += tag == '模型估錯'
for k, x in T['matches'].items():
    if not x.get('res'): continue
    rv = {(p['m'], p['s'], p.get('line')): (LJ.get(f"{k}|{p['m']}|{p['s']}") or {}).get('v') or p.get('tag') for p in (R.get(k) or {}).get('picks', [])}
    for r in x['mkts']:
        if r.get('pnl') is None or not r.get('o') or not rec(r): continue
        tag = rv.get((r['m'], r['s'], r.get('line')))
        add(f"{x['sp']}|{r['m']}", r['pnl'], tag)
        if x['sp'] == 'football': add(f"football|{r['m']}|{x.get('lg', '')}", r['pnl'], tag)
out = {}
for k, c in C.items():
    roi = c['pnl'] / c['n']; sd = math.sqrt(max(c['ss'] / c['n'] - roi * roi, 0)); se = sd / math.sqrt(c['n'])
    ms = c['miss'] / c['loss'] if c['loss'] else 0
    if c['n'] >= BLOCK_N and roi < -.08 and roi + se < 0: rule = 'block'
    elif c['n'] >= MIN_N and roi < -.05 and ms >= .4: rule = 'raise'
    elif c['n'] >= MIN_N: rule = 'ok'
    else: rule = 'wait'
    out[k] = {'n': c['n'], 'hit': round(c['w'] / c['n'], 3), 'roi': round(roi, 4), 'se': round(se, 4), 'miss': round(ms, 3), 'rule': rule}
# AI 教訓：最近 14 日 AI 檢討入面嘅「下次留意」
les = []
for k, v in sorted(R.items(), key=lambda kv: kv[1]['utc'], reverse=True):
    l = (v.get('ai') or {}).get('lesson') or ''
    if l and '唔使改' not in l and any((p.get('pnl') or 0) < 0 for p in v['picks'] if p.get('rec', 1)):
        les.append({'sp': v['sp'], 'lg': v.get('lg', ''), 'm': sorted({p['m'] for p in v['picks'] if p.get('rec', 1)}), 'txt': l[:160], 'utc': v['utc']})
L = {'asof': now.strftime('%Y-%m-%dT%H:%MZ'), 'min_n': MIN_N, 'block_n': BLOCK_N, 'cats': out, 'lessons': les[:20]}
json.dump(L, open('learn.json', 'w'), ensure_ascii=False, indent=1)
D = json.load(open('data.json'))
D.setdefault('track', {})['learn'] = L
open('data.json', 'w').write(json.dumps(D, ensure_ascii=False).replace('NaN', 'null'))
print('learn cats', {k: (v['n'], v['rule']) for k, v in out.items() if '|' in k and k.count('|') == 1}, 'lessons', len(les))
