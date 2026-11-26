#!/usr/bin/env python3
"""
score_lynch.py - 計算 Lynch 評分

讀取 data/<stock_id>/*.json（由 fetch_finmind.sh 產生），
依 references/scoring_methodology.md 的公式算 100 分制 Lynch Score，
輸出 CSV 到 stdout 或 -o 指定路徑。

Usage:
    python3 scripts/score_lynch.py [--data-dir data] [-o lynch_scores.csv]
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any

CYCLICAL_IDS = {"1301", "1303", "1326", "2303", "1101", "2105"}
FINANCIAL_IDS = {"2881", "2882", "2891", "2886", "2884", "2801"}

STOCK_NAMES = {
    "2330": "台積電", "2317": "鴻海", "2454": "聯發科", "2382": "廣達",
    "2308": "台達電", "2881": "富邦金", "2882": "國泰金", "2412": "中華電",
    "1303": "南亞", "2891": "中信金", "3008": "大立光", "2886": "兆豐金",
    "1216": "統一", "2884": "玉山金", "2303": "聯電",
    "2379": "瑞昱", "3034": "聯詠", "3231": "緯創", "3661": "世芯-KY",
    "3017": "奇鋐", "6669": "緯穎", "2376": "技嘉", "4938": "和碩",
    "2458": "義隆", "2345": "智邦",
    "1301": "台塑", "2912": "統一超", "9910": "豐泰", "2207": "和泰車",
    "1101": "台泥", "2105": "正新", "9904": "寶成", "2801": "彰銀",
    "1326": "台化",
}


@dataclass
class StockRow:
    stock_id: str
    name: str
    category: str = ""
    per: float | None = None
    eps_cagr_3y: float | None = None
    revenue_yoy_6m: float | None = None
    yield_pct: float | None = None
    debt_ratio: float | None = None
    consecutive_growth: int = 0
    peg_score: float = 0
    cagr_score: float = 0
    rev_score: float = 0
    yield_score: float = 0
    debt_score: float = 0
    per_score: float = 0
    growth_score: float = 0
    total: float = 0
    red_flags: list[str] = field(default_factory=list)


# ---------- 讀 JSON ----------

def load_json(path: Path) -> list[dict[str, Any]] | None:
    if not path.exists():
        return None
    try:
        obj = json.loads(path.read_text())
    except Exception:
        return None
    return obj.get("data", []) if isinstance(obj, dict) else None


# ---------- 計算指標 ----------

def extract_annual_eps(statements: list[dict[str, Any]]) -> dict[int, float]:
    """從 TaiwanStockFinancialStatements 取出每年 Q4 EPS 作年 EPS 代理"""
    yearly: dict[int, float] = {}
    quarterly: dict[tuple[int, int], float] = {}
    for row in statements:
        if row.get("type") != "EPS":
            continue
        date = str(row.get("date", ""))
        try:
            year = int(date[:4])
            month = int(date[5:7])
        except Exception:
            continue
        quarter = (month - 1) // 3 + 1
        try:
            quarterly[(year, quarter)] = float(row.get("value", 0))
        except (TypeError, ValueError):
            continue

    # 年 EPS = 四季加總
    years = sorted({y for y, _ in quarterly})
    for y in years:
        eps_sum = sum(quarterly.get((y, q), 0) for q in range(1, 5))
        have_full_year = all((y, q) in quarterly for q in range(1, 5))
        if have_full_year:
            yearly[y] = eps_sum
    return yearly


def calc_eps_cagr_3y(yearly: dict[int, float]) -> float | None:
    if not yearly:
        return None
    years = sorted(yearly.keys())
    if len(years) < 2:
        return None
    end_year = years[-1]
    start_year = end_year - 3 if end_year - 3 in yearly else years[0]
    gap = end_year - start_year
    if gap <= 0:
        return None
    s, e = yearly[start_year], yearly[end_year]
    if s <= 0 or e <= 0:
        return None
    return (e / s) ** (1 / gap) - 1


def calc_consecutive_growth(yearly: dict[int, float]) -> int:
    years = sorted(yearly.keys(), reverse=True)
    count = 0
    for i in range(len(years) - 1):
        if yearly[years[i]] > yearly[years[i + 1]]:
            count += 1
        else:
            break
    return count


def latest_per(per_data: list[dict[str, Any]]) -> float | None:
    for row in reversed(per_data):
        try:
            v = float(row.get("PER") or row.get("per") or 0)
            if v > 0:
                return v
        except (TypeError, ValueError):
            continue
    return None


def latest_debt_ratio(statements: list[dict[str, Any]]) -> float | None:
    """負債比 = 總負債 ÷ 總資產。從最新季財報取。"""
    total_liab: dict[str, float] = {}
    total_asset: dict[str, float] = {}
    for row in statements:
        date = str(row.get("date", ""))
        t = row.get("type", "")
        try:
            val = float(row.get("value", 0))
        except (TypeError, ValueError):
            continue
        if t in ("TotalLiabilities", "Liabilities"):
            total_liab[date] = val
        elif t == "TotalAssets":
            total_asset[date] = val
    common = sorted(set(total_liab) & set(total_asset))
    if not common:
        return None
    d = common[-1]
    if total_asset[d] <= 0:
        return None
    return total_liab[d] / total_asset[d] * 100


def revenue_yoy_6m(month_rev: list[dict[str, Any]]) -> float | None:
    """[run-copy fix] FinMind revenue_year 是『年份』非YoY；改用當月營收 ÷ 去年同月 - 1，取近6個月平均(%)。"""
    if not month_rev:
        return None
    by_ym: dict[tuple[int, int], float] = {}
    for r in month_rev:
        try:
            by_ym[(int(r["revenue_year"]), int(r["revenue_month"]))] = float(r["revenue"])
        except (TypeError, ValueError, KeyError):
            continue
    keys = sorted(by_ym)[-6:]
    yoys = []
    for (y, m) in keys:
        prev = by_ym.get((y - 1, m))
        if prev and prev > 0:
            yoys.append((by_ym[(y, m)] / prev - 1) * 100)
    return sum(yoys) / len(yoys) if len(yoys) >= 4 else None


def dividend_yield(dividends: list[dict[str, Any]], price_data: list[dict[str, Any]], per_data: list[dict[str, Any]] | None = None) -> float | None:
    """[run-copy fix] 原版加總『最近4筆』會把多年度/重複公告重複計算；改用 FinMind PER 表最新 dividend_yield(%)，
    缺值時以『近12個月除息日』現金股利合計 ÷ 最新收盤。"""
    if per_data:
        for row in reversed(sorted(per_data, key=lambda r: str(r.get("date", "")))):
            try:
                v = float(row.get("dividend_yield"))
                if v > 0:
                    return v
            except (TypeError, ValueError):
                pass
            break
    if not dividends or not price_data:
        return None
    last_px = sorted(price_data, key=lambda r: str(r.get("date", "")))[-1]
    end = str(last_px["date"])
    start = str(int(end[:4]) - 1) + end[4:]
    tot = 0.0
    for row in dividends:
        d = str(row.get("CashExDividendTradingDate") or "")
        if start < d <= end:
            tot += float(row.get("CashEarningsDistribution") or 0) + float(row.get("CashStatutorySurplus") or 0)
    px = float(last_px.get("close", 0) or 0)
    return tot / px * 100 if px > 0 and tot > 0 else None


# ---------- 評分 ----------

def score_peg(per: float | None, cagr: float | None, is_cyclical: bool) -> float:
    if per is None or cagr is None or cagr <= 0:
        return 0
    peg = per / (cagr * 100)
    if peg <= 0.5: base = 25
    elif peg <= 1.0: base = 20
    elif peg <= 1.5: base = 15
    elif peg <= 2.0: base = 8
    else: base = 0
    return base * 0.5 if is_cyclical else base


def score_cagr(cagr: float | None) -> float:
    if cagr is None: return 0
    pct = cagr * 100
    if pct >= 25: return 20
    if pct >= 20: return 17
    if pct >= 15: return 14
    if pct >= 10: return 10
    if pct >= 5: return 6
    if pct >= 0: return 3
    return 0


def score_rev(yoy: float | None) -> float:
    if yoy is None: return 0
    if yoy >= 15: return 15
    if yoy >= 10: return 12
    if yoy >= 5: return 8
    if yoy >= 0: return 4
    return 0


def score_yield(y: float | None) -> float:
    if y is None: return 0
    if y >= 5: return 15
    if y >= 4: return 12
    if y >= 3: return 9
    if y >= 2: return 5
    if y > 0: return 2
    return 0


def score_debt(d: float | None, is_fin: bool) -> float:
    if is_fin: return 7
    if d is None: return 0
    if d < 30: return 10
    if d < 40: return 8
    if d < 50: return 6
    if d < 60: return 3
    return 0


def score_per(per: float | None, is_cyclical: bool) -> float:
    if per is None or per <= 0: return 0
    if 10 <= per <= 15: base = 10
    elif 8 <= per < 10: base = 8
    elif 15 < per <= 20: base = 7
    elif 5 <= per < 8: base = 5
    elif 20 < per <= 25: base = 4
    else: base = 2
    return base * 0.5 if is_cyclical else base


def score_growth(n: int) -> float:
    if n >= 5: return 5
    if n >= 3: return 4
    if n >= 2: return 2
    if n >= 1: return 1
    return 0


def classify(cagr: float | None, is_cyclical: bool, is_fin: bool) -> str:
    if is_cyclical: return "Cyclical"
    if is_fin: return "Slow Grower (金融)"
    if cagr is None: return "Unknown"
    pct = cagr * 100
    if pct > 20: return "Fast Grower"
    if pct >= 10: return "Stalwart"
    return "Slow Grower"


def red_flags(row: StockRow) -> list[str]:
    flags = []
    if row.debt_ratio is not None and row.debt_ratio > 60 and row.stock_id not in FINANCIAL_IDS:
        flags.append("⚠ 高負債（> 60%）")
    if row.per is not None and row.eps_cagr_3y is not None and row.eps_cagr_3y > 0:
        peg = row.per / (row.eps_cagr_3y * 100)
        if peg > 2:
            flags.append(f"⚠ 估值偏貴 PEG={peg:.2f}")
    if row.yield_pct is not None and row.yield_pct > 8:
        flags.append("⚠ 殖利率陷阱風險")
    if row.revenue_yoy_6m is not None and row.revenue_yoy_6m < -10:
        flags.append("⚠ 營收明顯衰退")
    return flags


# ---------- 主流程 ----------

def process_stock(stock_id: str, data_dir: Path) -> StockRow:
    stock_dir = data_dir / stock_id
    statements = load_json(stock_dir / "TaiwanStockFinancialStatements.json") or []
    balance = load_json(stock_dir / "TaiwanStockBalanceSheet.json") or []
    per_data = load_json(stock_dir / "TaiwanStockPER.json") or []
    month_rev = load_json(stock_dir / "TaiwanStockMonthRevenue.json") or []
    dividends = load_json(stock_dir / "TaiwanStockDividend.json") or []
    price_data = load_json(stock_dir / "TaiwanStockPrice.json") or []

    yearly = extract_annual_eps(statements)
    cagr = calc_eps_cagr_3y(yearly)
    per = latest_per(per_data)
    debt = latest_debt_ratio(balance or statements)
    yoy = revenue_yoy_6m(month_rev)
    y = dividend_yield(dividends, price_data, per_data)
    cg = calc_consecutive_growth(yearly)

    is_cyc = stock_id in CYCLICAL_IDS
    is_fin = stock_id in FINANCIAL_IDS

    row = StockRow(
        stock_id=stock_id,
        name=STOCK_NAMES.get(stock_id, stock_id),
        category=classify(cagr, is_cyc, is_fin),
        per=per,
        eps_cagr_3y=cagr,
        revenue_yoy_6m=yoy,
        yield_pct=y,
        debt_ratio=debt,
        consecutive_growth=cg,
    )
    row.peg_score = score_peg(per, cagr, is_cyc)
    row.cagr_score = score_cagr(cagr)
    row.rev_score = score_rev(yoy)
    row.yield_score = score_yield(y)
    row.debt_score = score_debt(debt, is_fin)
    row.per_score = score_per(per, is_cyc)
    row.growth_score = score_growth(cg)
    row.total = (
        row.peg_score + row.cagr_score + row.rev_score + row.yield_score
        + row.debt_score + row.per_score + row.growth_score
    )
    row.red_flags = red_flags(row)
    return row


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("-o", "--output", default="-")
    args = ap.parse_args()

    data_dir = Path(args.data_dir)
    if not data_dir.is_dir():
        print(f"錯誤：找不到資料目錄 {data_dir}，請先跑 fetch_finmind.sh", file=sys.stderr)
        return 1

    stock_ids = sorted(p.name for p in data_dir.iterdir() if p.is_dir())
    if not stock_ids:
        print(f"錯誤：{data_dir} 底下沒有任何股號目錄", file=sys.stderr)
        return 1

    rows = [process_stock(sid, data_dir) for sid in stock_ids]
    rows.sort(key=lambda r: (-r.total, r.per or math.inf))

    out_fp = sys.stdout if args.output == "-" else open(args.output, "w", newline="", encoding="utf-8")
    fieldnames = [
        "stock_id", "name", "category", "total",
        "per", "eps_cagr_3y", "revenue_yoy_6m", "yield_pct", "debt_ratio",
        "consecutive_growth",
        "peg_score", "cagr_score", "rev_score", "yield_score",
        "debt_score", "per_score", "growth_score",
        "red_flags",
    ]
    writer = csv.DictWriter(out_fp, fieldnames=fieldnames)
    writer.writeheader()
    for r in rows:
        d = asdict(r)
        d["red_flags"] = "; ".join(r.red_flags)
        writer.writerow(d)
    if out_fp is not sys.stdout:
        out_fp.close()
        print(f"已寫入 {args.output}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
