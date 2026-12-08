# 賽事模型工作台（足球 + NBA）

每日自動更新的賽程、賠率、模型預測、回測和 AI 賽前分析。網站會直接讀取 `data/data.json`。

## 自動更新
GitHub Actions 每小時運行一次（每小時第 17 分鐘左右，GitHub 繁忙時可能延遲），亦可在 Actions 頁按「Run workflow」手動運行。公開儲存庫的 Actions 免費。

流程（`run.sh`）：
1. `pipeline/update_sources.py`：football-data.co.uk 五大聯賽本季賽果和賠率、fixturedownload.com 賽程、ESPN NBA 本季賽果及收盤賠率。
2. `pipeline/markets.py`：重跑滾動回測、各模型與融合模型、ESPN 即時盤口和 NBA 傷兵。
3. `pipeline/ai_analysis.py`：有 API key 才運行，分析未來 36 小時內已開賠率的場次，每場只分析一次（緩存在 `pipeline/ai_auto.json`）。

## 啟用 AI 分析
到 Settings → Secrets and variables → Actions → New repository secret，加入以下任何一個：
- `PPLX_API_KEY`：Perplexity API（推薦，內建網上搜尋；預設模型 sonar-pro）
- `OPENAI_API_KEY`：OpenAI（預設 gpt-4o-search-preview）
- `GEMINI_API_KEY`：Google Gemini（預設 gemini-2.5-flash，沒有網上搜尋）

可在 Variables 加 `AI_MODEL` 改用其他模型。API 費用由該服務商另外收取。

## 注意
回測顯示模型沒有證明能長期贏過莊家；AI 分析無法回測，只作參考。
