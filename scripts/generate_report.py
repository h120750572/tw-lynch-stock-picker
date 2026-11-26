#!/usr/bin/env python3
"""
generate_report.py - 把 lynch_scores.csv 轉為 Markdown 報告

Usage:
    python3 scripts/generate_report.py lynch_scores.csv > Lynch_TW_Report.md
"""

from __future__ import annotations

import csv
import datetime
import sys
from collections import defaultdict


def fmt(v, prec=2, pct=False, dash="—"):
    if v is None or v == "" or v == "None":
        return dash
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    return f"{f:.{prec}f}{'%' if pct else ''}"


def load_rows(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


CATEGORY_GROUPS = {
    "權值股": {"2330", "2317", "2454", "2382", "2308", "2881", "2882", "2412",
             "1303", "2891", "3008", "2886", "1216", "2884", "2303"},
    "科技股": {"2379", "3034", "3231", "3661", "3017", "6669", "2376", "4938",
             "2458", "2345"},
    "傳產龍頭": {"1301", "2912", "9910", "2207", "1101", "2105", "9904", "2801", "1326"},
}


def group_of(sid: str) -> str:
    for g, s in CATEGORY_GROUPS.items():
        if sid in s:
            return g
    return "其他"


def render(rows: list[dict]) -> str:
    today = datetime.date.today().isoformat()
    out: list[str] = []
    out.append(f"# Peter Lynch 台股選股報告")
    out.append("")
    out.append(f"**報告日期**：{today}")
    out.append(f"**候選池**：{len(rows)} 檔（權值 + 科技 + 傳產龍頭）")
    out.append("**評分方法**：100 分制 Lynch Score（PEG 25 + EPS CAGR 20 + 營收 YoY 15 + 殖利率 15 + 負債比 10 + PER 10 + 連續成長 5）")
    out.append("")
    out.append("---")
    out.append("")

    # Top 10
    out.append("## Top 10 排行")
    out.append("")
    out.append("| # | 代碼 | 名稱 | 分類 | 總分 | PEG* | PER | CAGR | 殖利率 | 負債比 |")
    out.append("|---|------|------|------|-----:|-----:|----:|-----:|-------:|-------:|")
    for i, r in enumerate(rows[:10], 1):
        per = r.get("per") or ""
        cagr = r.get("eps_cagr_3y") or ""
        try:
            peg = f"{float(per) / (float(cagr) * 100):.2f}" if per and cagr and float(cagr) > 0 else "—"
        except (ValueError, ZeroDivisionError):
            peg = "—"
        cagr_pct = f"{float(cagr)*100:.1f}%" if cagr else "—"
        out.append(
            f"| {i} | {r['stock_id']} | {r['name']} | {r['category']} | "
            f"{fmt(r['total'], 1)} | {peg} | {fmt(per)} | {cagr_pct} | "
            f"{fmt(r.get('yield_pct'), pct=True)} | {fmt(r.get('debt_ratio'), pct=True)} |"
        )
    out.append("")
    out.append("> *PEG = PER ÷ (EPS CAGR × 100)；景氣循環股分數已打 0.5 折。")
    out.append("")

    # 三類各自前三
    out.append("## 三類各自前三")
    out.append("")
    grouped: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        grouped[group_of(r["stock_id"])].append(r)
    for g in ["權值股", "科技股", "傳產龍頭"]:
        out.append(f"### {g} Top 3")
        out.append("")
        subset = sorted(grouped.get(g, []), key=lambda r: -float(r.get("total") or 0))[:3]
        if not subset:
            out.append("（本類無資料）")
            out.append("")
            continue
        for r in subset:
            out.append(f"- **{r['stock_id']} {r['name']}** · {r['category']} · 總分 {fmt(r['total'], 1)}")
        out.append("")

    # 細節區
    out.append("## 個股細節（Top 10）")
    out.append("")
    for i, r in enumerate(rows[:10], 1):
        per = r.get("per") or ""
        cagr = r.get("eps_cagr_3y") or ""
        try:
            peg = f"{float(per) / (float(cagr) * 100):.2f}" if per and cagr and float(cagr) > 0 else "—"
        except (ValueError, ZeroDivisionError):
            peg = "—"
        out.append(f"### {i}. {r['stock_id']} {r['name']} · {r['category']}")
        out.append("")
        out.append(f"- **總分**：{fmt(r['total'], 1)} / 100")
        out.append(f"- **指標**：PER {fmt(per)} · EPS 3y CAGR {fmt(float(cagr)*100 if cagr else None, 1, pct=True)} · 營收 YoY(6m 均) {fmt(r.get('revenue_yoy_6m'), 1, pct=True)}")
        out.append(f"- **估值**：PEG {peg} · 殖利率 {fmt(r.get('yield_pct'), 2, pct=True)} · 負債比 {fmt(r.get('debt_ratio'), 1, pct=True)}")
        out.append(f"- **分數拆解**：PEG {r.get('peg_score','-')} / CAGR {r.get('cagr_score','-')} / 營收 {r.get('rev_score','-')} / 殖利率 {r.get('yield_score','-')} / 負債 {r.get('debt_score','-')} / PER {r.get('per_score','-')} / 連續成長 {r.get('growth_score','-')}")
        flags = r.get("red_flags", "")
        if flags:
            out.append(f"- **紅旗**：{flags}")
        out.append("")

    # 結論
    out.append("---")
    out.append("")
    out.append("## Peter Lynch 原則提醒")
    out.append("")
    out.append("> \"Know what you own, and know why you own it.\" — Peter Lynch")
    out.append("")
    out.append("- 高分不等於買進訊號，只是值得細看的順序")
    out.append("- 景氣循環股（半導體、塑化、水泥）在高點 PE 低時反而該賣")
    out.append("- 金融股的負債比指標不適用，請另用 ROE、資本適足率判斷")
    out.append("- 建議對每檔 Top 10 讀最近一次法說會與年報再決策")
    out.append("")
    out.append("## 免責聲明")
    out.append("")
    out.append("本報告為自動化量化分析結果，資料來源 FinMind，可能存在延遲或錯誤。所有評分與分類僅供研究，**不構成任何證券之買賣建議**。投資人應自行判斷風險並承擔交易後果。作者（李永全）為業餘投資者，非持牌投顧。")
    out.append("")
    return "\n".join(out)


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: generate_report.py lynch_scores.csv [> report.md]", file=sys.stderr)
        return 1
    rows = load_rows(sys.argv[1])
    rows.sort(key=lambda r: -float(r.get("total") or 0))
    print(render(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
