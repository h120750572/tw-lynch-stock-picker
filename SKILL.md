---
name: tw-lynch-stock-picker
description: 用 Peter Lynch《One Up on Wall Street》《Beating the Street》的選股原則分析台股（權值股、科技股、傳產龍頭）。整合 FinMind API，計算 PEG、EPS 成長、營收 YoY、殖利率、負債比的 100 分制 Lynch 評分，分類 Fast Grower / Stalwart / Slow Grower / Cyclical / Turnaround / Asset Play。觸發：Peter Lynch、彼得林區、台股選股、PEG、Fast Grower、Stalwart、GARP、FinMind 選股、台股 Lynch
---

# TW Lynch Stock Picker

把 Peter Lynch 在 Fidelity Magellan 基金任內（1977–1990 年化 29%）總結出的選股原則，套用在台股候選池（權值 15 檔 + 科技 10 檔 + 傳產 10 檔），產出 100 分制 Lynch 評分與六分類結果。

## 使用時機

- 使用者說「用 Peter Lynch 原則選台股」「彼得林區 選股」「GARP 台股」
- 使用者問「PEG < 1 的台股」「台股 Fast Grower」「台股 Stalwart」
- 使用者要跑一輪 FinMind 選股，但希望用 Lynch 框架而非純技術面

## 執行流程

1. **讀 references/**：先 `Read` `references/lynch_principles.md`（六分類定義）與 `references/scoring_methodology.md`（評分公式），理解該怎麼算。候選股池與限制分別在 `references/tw_stock_universe.md` 與 `references/limitations.md`。
2. **抓資料**：執行 `scripts/fetch_finmind.sh` 批次抓 FinMind 的 `TaiwanStockFinancialStatements`、`TaiwanStockBalanceSheet`、`TaiwanStockPER`、`TaiwanStockMonthRevenue`、`TaiwanStockDividend`。需要環境變數 `FINMIND_API_TOKEN`（見 `.env.example`）。
3. **評分**：執行 `scripts/score_lynch.py`，讀 JSON 計算七項分數加總，輸出 `lynch_scores.csv`。
4. **出報告**：執行 `scripts/generate_report.py`，產 `Lynch_TW_Report_<YYYY-MM-DD>.md`。格式參考 `examples/Lynch_TW_Report_2026-11-26.md`。
5. **呈現**：在 Cowork 用 `mcp__cowork__present_files` 把報告交給使用者。

## 評分公式（總分 100）

| 項目 | 權重 | 說明 |
|------|------|------|
| PEG | 25 | PER ÷ 近 3 年 EPS 年增率；<1 給滿分 |
| EPS 3 年 CAGR | 20 | 近三年 EPS 年化成長率 |
| 營收 YoY（近 6 月平均） | 15 | 最新月營收年增率平均 |
| 現金殖利率 | 15 | 近 12 月配息 ÷ 股價 |
| 負債比 | 10 | 總負債 ÷ 總資產，越低越好 |
| PER | 10 | 本益比，越低越好（區間給分） |
| 連續成長年數 | 5 | EPS 連續正成長年數 |

詳細公式見 `references/scoring_methodology.md`。

## 六大分類

- **Fast Grower**：EPS CAGR > 20%，PEG < 1（Lynch 最愛）
- **Stalwart**：EPS CAGR 10–20%，PEG < 1.5（防守型大型股）
- **Slow Grower**：EPS CAGR < 10%，殖利率 > 4%（配息股）
- **Cyclical**：景氣循環（半導體、航運、原物料）
- **Turnaround**：轉機股（EPS 由負轉正、虧損收斂）
- **Asset Play**：資產股（NAV 被低估）

## 限制

Lynch 原始框架在美股設計，套用台股時 10-bagger 機會稀少、金融股負債比不適用、PEG 在景氣循環股失真。詳見 `references/limitations.md`，報告結論務必附免責聲明。

## 不適合的情境

- 期權、當沖、技術面選股 → 本 Skill 不處理
- 需要即時盤中報價 → FinMind 免費版有延遲，請使用者知悉
- 美股、港股、ETF → 本 Skill 僅涵蓋台股個股

## 參考

- Peter Lynch, *One Up on Wall Street* (1989)
- Peter Lynch, *Beating the Street* (1993)
- FinMind API: https://finmindtrade.com/
