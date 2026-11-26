# TW Lynch Stock Picker

一個把 **Peter Lynch**（Fidelity Magellan 1977–1990 年化報酬 29%）選股原則，套用在**台股**的 Claude Skill。整合 FinMind API，對權值股、科技股、傳產龍頭跑一輪 100 分制 Lynch 評分，並分類為 Fast Grower / Stalwart / Slow Grower / Cyclical / Turnaround / Asset Play。

> 由 **李永全醫師（lee.youngchang@gmail.com）** 自用整理，作為業餘投資的紀律化工具。本 Skill 僅供研究，不構成投資建議。

## 為什麼要做這個

彼得·林區的核心主張：
- **投資你了解的生意**（Invest in what you know）
- **找成長中的小型公司**（Fast Grower，EPS CAGR > 20%）
- **用 PEG 判斷貴賤**（PEG < 1 偏便宜）
- **避開熱門股、冷門賺大錢**

但 Lynch 原著用的是 1980s 美股案例。想套用在台股需要：
1. 一個固定的候選池（避免每次挑股腦袋熱）
2. 一組量化評分（避免被故事說服）
3. 資料來源（FinMind 免費/低價即可覆蓋大部分指標）

本 Skill 把這三件事打包起來。

## 安裝

### 先決條件

- macOS / Linux / WSL（bash + jq + python3）
- [FinMind API Token](https://finmindtrade.com/)（免費方案即可，付費方案資料更完整）
- 把本 repo clone 到 `~/.claude/skills/`，或當作 plugin 分享給 Claude

### 設定

```bash
cp .env.example .env
# 編輯 .env，填入你的 FINMIND_API_TOKEN
```

或直接 export：

```bash
export FINMIND_API_TOKEN=your_actual_token
```

### 依賴安裝

```bash
pip install pandas requests
brew install jq   # macOS
# or: apt install jq
```

## 使用方式

### 在 Claude 中觸發

對 Claude 說：

- 「用 Peter Lynch 原則幫我選一輪台股」
- 「跑一次 Lynch 評分，看哪幾檔 PEG < 1」
- 「我想找台股的 Fast Grower」

Claude 會自動載入 `SKILL.md` 並執行腳本。

### 手動執行

```bash
# 1. 抓資料
bash scripts/fetch_finmind.sh

# 2. 計算 Lynch 評分
python3 scripts/score_lynch.py data/raw.json > lynch_scores.csv

# 3. 產報告
python3 scripts/generate_report.py lynch_scores.csv > Lynch_TW_Report_$(date +%F).md
```

## 範例輸出

見 [`examples/Lynch_TW_Report_2026-11-26.md`](examples/Lynch_TW_Report_2026-11-26.md)。

每份報告包含：
- Top 10 Lynch 分數排行（表格 + 分類標籤）
- 三類（權值 / 科技 / 傳產）各自前三名
- 每檔個股的入選理由、指標快照、Lynch 原則對照
- 需警覺的紅旗（負債比 > 60%、連三季獲利衰退、PEG > 2 等）

## 評分方法

| 項目 | 權重 | 滿分條件 |
|------|-----:|---------|
| PEG | 25 | < 1.0 |
| EPS 3 年 CAGR | 20 | > 25% |
| 營收 YoY（近 6 月均） | 15 | > 15% |
| 現金殖利率 | 15 | > 5% |
| 負債比 | 10 | < 40% |
| PER | 10 | 落於 10–15 區間 |
| EPS 連續成長年數 | 5 | ≥ 3 年 |

完整公式見 [`references/scoring_methodology.md`](references/scoring_methodology.md)。

## 候選池

共 35 檔：

- **權值股 15**：2330 台積電、2317 鴻海、2454 聯發科、2382 廣達、2881 富邦金…
- **科技股 10**：2379 瑞昱、3034 聯詠、3231 緯創、3661 世芯-KY…
- **傳產龍頭 10**：1301 台塑、1216 統一、2912 統一超、9910 豐泰、2207 和泰車…

完整名單見 [`references/tw_stock_universe.md`](references/tw_stock_universe.md)。

## 限制

Lynch 框架在台股有幾個明顯缺陷，使用時務必知悉：
- 台股 10-bagger（10 倍股）機會遠少於 1980s 美股
- 景氣循環股（半導體、航運）在 PEG 高點反而該賣
- 金融股（15 檔權值股占不少）負債比指標不適用
- EPS 成長靠業外收入或一次性認列時，PEG 會失真

詳見 [`references/limitations.md`](references/limitations.md)。

## 授權

MIT License — 見 [`LICENSE`](LICENSE)

## 免責聲明

本工具僅供教育與研究用途。所有評分、分類、評論不構成任何證券之買賣建議。投資人應自行判斷風險並承擔交易後果。作者（李永全）為業餘投資者，非持牌投顧。資料來源 FinMind 可能有延遲或錯誤。

## 作者

**李永全** — Taiwan-based clinician, amateur investor
Email: lee.youngchang@gmail.com
