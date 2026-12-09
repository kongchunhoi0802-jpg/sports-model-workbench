# 賽事模型工作台（足球 + NBA）

每日自動更新的賽程、賠率、模型預測、回測和 AI 賽前分析。網站會直接讀取 `data/data.json`。

## 自動更新
GitHub Actions 每小時運行一次（每小時第 17 分鐘左右，GitHub 繁忙時可能延遲），亦可在 Actions 頁按「Run workflow」手動運行。公開儲存庫的 Actions 免費。

流程（`run.sh`）：
1. `pipeline/update_sources.py`：football-data.co.uk 17 個聯賽本季賽果和賠率（缺少的歷史季度自動補齊）、fixturedownload.com 五大聯賽賽程、ESPN 其餘 12 個聯賽賽程及賽果、ESPN NBA 本季賽果及收盤賠率。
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

## 賠率來源與新數據

- `nba_box.py`：收集 ESPN NBA 每場技術統計（2017-18 季起），按月份存於 `pipeline/nba_box/`。
- `nba_avail.py`：計算缺陣球員價值，加入 NBA 讓分及總分模型；未來比賽按 ESPN 傷病狀態加權。
- 足球特徵加入射門、射正、角球的近期平均（只用於特徵模型及 XGBoost，融合模型回測無改善所以不用）。
- 推薦卡「賠率比較」：ESPN（DraftKings）＋ football-data.co.uk 賽前多莊家賠率＋可選 The Odds API。
- 可選：在 Settings → Secrets and variables → Actions 加入 `ODDS_API_KEY`（[The Odds API](https://the-odds-api.com/) 免費版每月 500 credits）。預設 NBA 每 8 小時、五大聯賽每 48 小時取一次，約 434 credits/月；剩餘少於 30 自動停止。
- 馬會沒有可供境外伺服器讀取的公開接口，馬會賠率需在推薦卡自行輸入，網站即時計算期望值。

## DeepSeek AI 分析
- GitHub secret `DEEPSEEK_API_KEY`；模型由 repo variable `AI_MODEL` 決定（現為 `deepseek-v4-pro`，改回 `deepseek-flash` 可大幅省錢）。
- DeepSeek 不上網，只用系統數據；餘額低於 ¥1（`AI_MIN_BAL`）自動停；繁忙時段只分析 4 小時內開賽場次。

## 聯賽與優質賽事
- 聯賽清單在 `pipeline/season.py` 的 `FBL`（17 個）。
- `markets.py` 的 `_league_q()` 按聯賽滾動回測「融合勝率≥50% 且 EV>0」（Bet365 收盤價），收縮後評分 ≥0 且模型 logloss 不差於莊家 = 優質，< -2.5% = 避開；結果在 `markets.backtest.leagues`，每場賽事的 `q` 欄。
