#!/usr/bin/env bash
# 一鍵更新：下載最新數據 → 重跑模型與回測 → AI 分析（有 key 才運行）→ 實盤追蹤結算 → 輸出 data/
set -euo pipefail
cd "$(dirname "$0")/pipeline"
python update_sources.py
python markets.py > ../data/build.log 2>&1 || { tail -50 ../data/build.log; exit 1; }
python ai_analysis.py
python track.py
cp data.json bt_rows.json ../data/
echo "done: $(date -u +%FT%TZ)"
