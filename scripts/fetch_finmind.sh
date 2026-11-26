#!/usr/bin/env bash
# fetch_finmind.sh - 批次抓 FinMind API 資料給 Lynch Skill 用
#
# 需要環境變數：FINMIND_API_TOKEN
# 輸出：data/<stock_id>/<dataset>.json
#
# Usage:
#   export FINMIND_API_TOKEN=xxx
#   bash scripts/fetch_finmind.sh [stock_ids_file]
#
# stock_ids_file 預設 references/stock_ids.txt（每行一個股號）

set -euo pipefail

if [[ -z "${FINMIND_API_TOKEN:-}" ]]; then
  echo "錯誤：請先設定環境變數 FINMIND_API_TOKEN" >&2
  echo "可 cp .env.example .env 並填入 token，再 source .env" >&2
  exit 1
fi

for cmd in curl jq; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "錯誤：缺少必要指令 $cmd" >&2
    exit 1
  fi
done

STOCK_IDS_FILE="${1:-$(dirname "$0")/../references/stock_ids.txt}"
OUT_DIR="$(dirname "$0")/../data"
mkdir -p "$OUT_DIR"

BASE_URL="https://api.finmindtrade.com/api/v4/data"

# 若 stock_ids.txt 不存在，用候選池 35 檔預設清單
if [[ ! -f "$STOCK_IDS_FILE" ]]; then
  echo "找不到 $STOCK_IDS_FILE，使用內建候選池 35 檔" >&2
  STOCK_IDS=(
    2330 2317 2454 2382 2308 2881 2882 2412 1303 2891
    3008 2886 1216 2884 2303
    2379 3034 3231 3661 3017 6669 2376 4938 2458 2345
    1301 2912 9910 2207 1101 2105 9904 2801 1326
  )
else
  mapfile -t STOCK_IDS < "$STOCK_IDS_FILE"
fi

# 日期範圍
END_DATE=$(date +%F)
START_DATE=$(date -v-5y +%F 2>/dev/null || date -d '5 years ago' +%F)
MONTH_START=$(date -v-2y +%F 2>/dev/null || date -d '2 years ago' +%F)

DATASETS=(
  "TaiwanStockFinancialStatements"
  "TaiwanStockBalanceSheet"
  "TaiwanStockPER"
  "TaiwanStockMonthRevenue"
  "TaiwanStockDividend"
  "TaiwanStockPrice"
)

fetch_one() {
  local stock_id="$1" dataset="$2" start="$3"
  local stock_dir="$OUT_DIR/$stock_id"
  mkdir -p "$stock_dir"
  local out="$stock_dir/$dataset.json"

  local url="$BASE_URL?dataset=$dataset&data_id=$stock_id&start_date=$start&end_date=$END_DATE&token=$FINMIND_API_TOKEN"
  local resp
  resp=$(curl -sS --max-time 30 "$url") || {
    echo "  [失敗] $stock_id $dataset" >&2
    return 1
  }

  # 檢查 API 錯誤
  local status
  status=$(echo "$resp" | jq -r '.status // 200')
  if [[ "$status" != "200" ]]; then
    local msg
    msg=$(echo "$resp" | jq -r '.msg // "unknown"')
    echo "  [API 錯誤] $stock_id $dataset: $msg" >&2
    return 1
  fi

  echo "$resp" > "$out"
  local n
  n=$(echo "$resp" | jq '.data | length // 0')
  echo "  [OK] $stock_id $dataset ($n 筆)"
}

echo "開始抓取 ${#STOCK_IDS[@]} 檔股票的 ${#DATASETS[@]} 類資料..."
for stock_id in "${STOCK_IDS[@]}"; do
  echo "[$stock_id]"
  for dataset in "${DATASETS[@]}"; do
    case "$dataset" in
      TaiwanStockMonthRevenue|TaiwanStockPrice|TaiwanStockPER)
        start="$MONTH_START"
        ;;
      *)
        start="$START_DATE"
        ;;
    esac
    fetch_one "$stock_id" "$dataset" "$start" || true
    # 避免打爆免費額度
    sleep 0.3
  done
done

echo ""
echo "完成。資料儲存於 $OUT_DIR"
echo "下一步：python3 scripts/score_lynch.py"
