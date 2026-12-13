#!/usr/bin/env bash
# 一鍵更新：下載最新數據 → 重跑模型與回測 → AI 分析（有 key 才運行）→ 實盤追蹤結算 → NBA 走地模型 → 輸出 data/
set -euo pipefail
cd "$(dirname "$0")/pipeline"
python update_sources.py
python nba_box.py || echo 'nba box update failed (kept previous)'
python odds_api.py || echo 'odds api skipped'
python markets.py > ../data/build.log 2>&1 || { tail -50 ../data/build.log; exit 1; }
python calib.py || echo 'calib skipped'
python ai_analysis.py
python track.py
python review.py || echo 'review skipped'
python lineup_log.py || echo 'lineup log skipped'
python fb_live.py || echo 'fb live skipped'
python learn.py || echo 'learn skipped'
python learner.py || echo 'learner skipped'
python ../tools/usage_log.py || echo 'usage log skipped'
python ../tools/cost_log.py || echo 'cost log skipped'
python live_bt.py || echo 'live model update failed (kept previous)'
python live_log.py || echo 'live log skipped'
python pk_drop.py || echo 'pk drop skipped'
cp data.json bt_rows.json ../data/
[ -f reviews.json ] && cp reviews.json ../data/
[ -f live_model.json ] && cp live_model.json ../data/
echo "done: $(date -u +%FT%TZ)"
