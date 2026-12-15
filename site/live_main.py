"""GitHub Actions 走地後台：馬會走地（有模型聯賽）＋ 球探走地大球（測試）。每班行約 5 小時 45 分鐘。"""
import os, time
import hkjc_live as H
import titan_live as T

H.restore(); end = time.time() + int(os.environ.get('LIVE_MAX_S', '20700')); nxt = 0
while time.time() < end:
    now = time.time()
    if now >= nxt:
        try: busy = H.step()
        except Exception as e: busy = False; H.S['err'] = '走地計算出錯：%s' % str(e)[:80]
        H.S['loop'] = time.time(); nxt = time.time() + (40 if busy else 600)
    try: P = H.fb_live().get('model')
    except Exception: P = None
    try: T.step(P)
    except Exception as e: T.S['err'] = '球探走地計算出錯：%s' % str(e)[:80]
    H.publish()
    print(time.strftime('%H:%M:%S'), 'hk', H.S['ok'], H.S['hk_n'], '| tt', T.S['ok'], T.S['live'], len(T.S['now']), T.S['err'], flush=True)
    time.sleep(max(1, min(40, nxt - time.time(), end - time.time())))
