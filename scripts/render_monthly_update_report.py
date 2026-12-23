#!/usr/bin/env python3
"""Render the monthly update bulletin (Markdown, HTML & optional PDF) and maintain history.json."""

from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import sys
from typing import Any

from markdown_it import MarkdownIt
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from render_final_report_pdf import CSS as BASE_CSS, render_html_to_pdf

DATA_PROC = PROJECT_DIR / "data" / "processed"
MONTHLY_DIR = PROJECT_DIR / "outputs" / "monthly_updates"
CACHE_DIR = PROJECT_DIR / "outputs" / "build_cache"
HISTORY_PATH = MONTHLY_DIR / "history.json"
LATEST_MD_PATH = PROJECT_DIR / "outputs" / "monthly_refresh_latest.md"


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def collect_current_snapshot(month_key: str | None = None) -> dict[str, Any]:
    """Gather current model KPIs, latest data vintages, and test summary into a snapshot dict."""
    now = datetime.now()
    m_key = month_key or now.strftime("%Y-%m")

    nc_meta = _load_json(DATA_PROC / "nowcast_latest_meta.json", {})
    online_log = _load_json(DATA_PROC / "online_refresh_log.json", {})
    p2_sum = _load_json(DATA_PROC / "phase2_calibration_summary.json", {})
    p5_sum = _load_json(DATA_PROC / "phase5_summary.json", {})
    run_status = _load_json(MONTHLY_DIR / "last_run_status.json", {})
    fiscal_news = _load_json(MONTHLY_DIR / "fiscal_news_latest.json", {})

    # Latest quarter in processed ESA table
    latest_esa_q = "n/a"
    esa_q_path = DATA_PROC / "esa_quarterly_s13.csv"
    if esa_q_path.exists():
        qdf = pd.read_csv(esa_q_path, usecols=["Trimestru"])
        if not qdf.empty:
            latest_esa_q = str(qdf["Trimestru"].dropna().astype(str).max())

    # Coupled baseline 2026 & 2031 metrics
    b_df = pd.read_csv(DATA_PROC / "phase4_integrated_baseline_2024_2031.csv").set_index("year")
    s_df = pd.read_csv(DATA_PROC / "phase5_scenarios_summary.csv").set_index("scenario_id")

    s0 = s_df.loc["S0_Baseline"]
    s1 = s_df.loc["S1_PBSNTM_Mixt_28"]
    s0_risk = p5_sum.get("S0_Baseline_risk", {})
    s1_risk = p5_sum.get("S1_PBSNTM_Mixt_28_risk", {})

    asw_r2 = (
        p2_sum.get("spread", {})
        .get("quarterly_asw_10y_model", {})
        .get("r2", None)
    )

    kpis = {
        "base_esa_2026_pct_gdp": round(float(b_df.loc[2026, "ESA_B9_PCT_GDP"]), 3),
        "base_cash_2026_pct_gdp": round(float(b_df.loc[2026, "SOLD_PCT_GDP"]), 3),
        "base_debt_2026_pct_gdp": round(float(b_df.loc[2026, "EDP_DEBT_PCT_GDP"]), 3),
        "base_esa_2031_pct_gdp": round(float(s0["ESA_B9_2031_PCT_GDP"]), 3),
        "base_debt_2031_pct_gdp": round(float(s0["EDP_DEBT_2031_PCT_GDP"]), 3),
        "base_gfn_2031_pct_gdp": round(float(s0["GFN_2031_PCT_GDP"]), 3),
        "base_dobanzi_2031_mld": round(float(s0["DOBANZI_2031_MLD"]), 2),
        "s1_esa_2031_pct_gdp": round(float(s1["ESA_B9_2031_PCT_GDP"]), 3),
        "s1_debt_2031_pct_gdp": round(float(s1["EDP_DEBT_2031_PCT_GDP"]), 3),
        "s1_gfn_2031_pct_gdp": round(float(s1["GFN_2031_PCT_GDP"]), 3),
        "s1_dobanzi_2031_mld": round(float(s1["DOBANZI_2031_MLD"]), 2),
        "mc_s0_prob_debt_gt_70": round(float(s0_risk.get("prob_debt_2031_gt_70_pct", 0.0)), 2),
        "mc_s1_prob_debt_gt_70": round(float(s1_risk.get("prob_debt_2031_gt_70_pct", 0.0)), 2),
        "mc_s1_prob_esa_le_3": round(float(s1_risk.get("prob_esa_2031_ge_minus_3_0_pct", 0.0)), 2),
        "asw_10y_r2": round(float(asw_r2), 4) if asw_r2 is not None else None,
    }

    return {
        "month_key": m_key,
        "run_date": now.strftime("%Y-%m-%d %H:%M"),
        "latest_bgc_month": nc_meta.get("latest_ym", "n/a"),
        "latest_esa_quarter": latest_esa_q,
        "online_timestamp_utc": online_log.get("timestamp_utc", "skipped"),
        "kpis": kpis,
        "online_sources": online_log.get("sources", {}),
        "tests_summary": run_status.get("tests", {}),
        "fiscal_news_summary": {
            "since_date": fiscal_news.get("since_date", ""),
            "until_date": fiscal_news.get("until_date", ""),
            "total_items": int(fiscal_news.get("total_items_after_filter", 0)),
            "signal_counts": fiscal_news.get("signal_counts", {}),
            "net_stance_ro": fiscal_news.get("net_stance_ro", ""),
        } if fiscal_news else {},
    }


def compute_history_and_deltas(
    history_data: dict[str, Any],
    snapshot: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, float | None], dict[str, Any] | None]:
    """Upsert snapshot by month_key in history_data and compute KPI deltas vs previous month."""
    entries: list[dict[str, Any]] = list(history_data.get("entries") or [])
    prev_entries = [e for e in entries if e.get("month_key", "") < snapshot["month_key"]]
    prev = sorted(prev_entries, key=lambda e: e.get("month_key", ""))[-1] if prev_entries else None

    updated = [e for e in entries if e.get("month_key") != snapshot["month_key"]]
    updated.append(snapshot)
    updated.sort(key=lambda e: e.get("month_key", ""))
    new_history = {"entries": updated}

    deltas: dict[str, float | None] = {}
    cur_k = snapshot["kpis"]
    prev_k = (prev or {}).get("kpis", {})
    for k, val in cur_k.items():
        if prev is not None and val is not None and prev_k.get(k) is not None:
            deltas[k] = round(float(val) - float(prev_k[k]), 3)
        else:
            deltas[k] = None
    return new_history, deltas, prev


def _fmt_delta(d: float | None, unit: str = "pp") -> str:
    if d is None:
        return "— *(referință)*"
    sign = "+" if d > 0 else ""
    return f"`{sign}{d:.2f} {unit}`"


def build_monthly_markdown(
    snapshot: dict[str, Any],
    deltas: dict[str, float | None],
    prev: dict[str, Any] | None,
) -> str:
    k = snapshot["kpis"]
    nc_df = pd.read_csv(DATA_PROC / "nowcast_latest_ytd.csv")
    nc_meta = _load_json(DATA_PROC / "nowcast_latest_meta.json", {})
    scen_df = pd.read_csv(DATA_PROC / "phase5_scenarios_summary.csv")
    base_df = pd.read_csv(DATA_PROC / "phase4_integrated_baseline_2024_2031.csv")

    prev_label = prev["month_key"] if prev else "Fără rulare anterioară (baseline inițial)"

    # Online summary rows
    src = snapshot.get("online_sources", {})
    eu_ov = (src.get("eurostat") or {}).get("overlay", {})
    bnr_info = src.get("bnr_fx") or {}
    ecb_info = src.get("ecb") or {}
    mf_info = src.get("mfinante") or {}

    mf_bgc_page = (mf_info.get("pages") or {}).get("executie_bgc", {})
    mf_debt_page = (mf_info.get("pages") or {}).get("datorie_publica", {})

    lines = [
        f"# Buletin Lunar de Actualizare — Model Integrat BGC & DSA România ({snapshot['month_key']})",
        "",
        f"**Data rulării:** `{snapshot['run_date']}`  ",
        f"**Ultima lună BGC cash detectată:** `{snapshot['latest_bgc_month']}` · **Ultimul trimestru ESA:** `{snapshot['latest_esa_quarter']}` · **Referință anterioară:** `{prev_label}`",
        "",
        "---",
        "",
        "## 1. Sumar Executiv și Revizuiri față de Rularea Anterioară",
        "",
        "| Indicator Cheie (`2026` / `2031`) | Valoare Curentă | Diferență vs. Anterior | Interpretare |",
        "| :--- | ---: | ---: | :--- |",
        f"| **Deficit Cash 2026 (Baseline, % PIB)** | `{k['base_cash_2026_pct_gdp']:.2f}%` | {_fmt_delta(deltas.get('base_cash_2026_pct_gdp'))} | Ancoră structurală anuală |",
        f"| **Deficit ESA B.9 2026 (Baseline, % PIB)** | `{k['base_esa_2026_pct_gdp']:.2f}%` | {_fmt_delta(deltas.get('base_esa_2026_pct_gdp'))} | Punte Cash–ESA + SAFE/accrual |",
        f"| **Datorie EDP 2026 (Baseline, % PIB)** | `{k['base_debt_2026_pct_gdp']:.2f}%` | {_fmt_delta(deltas.get('base_debt_2026_pct_gdp'))} | Stoc curent + FX + buffer |",
        f"| **Deficit ESA B.9 2031 (`S0_Baseline`)** | `{k['base_esa_2031_pct_gdp']:.2f}%` | {_fmt_delta(deltas.get('base_esa_2031_pct_gdp'))} | Politici curente (fără consolidare nouă) |",
        f"| **Datorie EDP 2031 (`S0_Baseline`)** | `{k['base_debt_2031_pct_gdp']:.2f}%` | {_fmt_delta(deltas.get('base_debt_2031_pct_gdp'))} | Presiune dobânzi (`{k['base_dobanzi_2031_mld']:.1f} mld.`) |",
        f"| **Deficit ESA B.9 2031 (`S1_PBSNTM_Mixt_28`)** | **`{k['s1_esa_2031_pct_gdp']:.2f}%`** | {_fmt_delta(deltas.get('s1_esa_2031_pct_gdp'))} | Țintă consolidare mixtă (`-2.80%`) |",
        f"| **Datorie EDP 2031 (`S1_PBSNTM_Mixt_28`)** | **`{k['s1_debt_2031_pct_gdp']:.2f}%`** | {_fmt_delta(deltas.get('s1_debt_2031_pct_gdp'))} | Stabilizare sub `65% PIB` |",
        f"| **GFN 2031 (`S0` / `S1`, % PIB)** | `{k['base_gfn_2031_pct_gdp']:.2f}%` / `{k['s1_gfn_2031_pct_gdp']:.2f}%` | {_fmt_delta(deltas.get('s1_gfn_2031_pct_gdp'))} | Necesar brut de finanțare |",
        f"| **Risc Monte Carlo `P(Datorie > 70% PIB)` (`S0` → `S1`)** | `{k['mc_s0_prob_debt_gt_70']:.1f}%` → **`{k['mc_s1_prob_debt_gt_70']:.1f}%`** | {_fmt_delta(deltas.get('mc_s1_prob_debt_gt_70'))} | `N = 500` simulări Cholesky |",
        f"| **Probabilitate `P(ESA 2031 ≤ -3.0%)` în `S1`** | **`{k['mc_s1_prob_esa_le_3']:.1f}%`** | {_fmt_delta(deltas.get('mc_s1_prob_esa_le_3'))} | Respectare prag tratat |",
        "",
        "---",
        "",
        "## 2. Actualizarea Surselor de Date (Hibrid: Local + Live Online)",
        "",
        f"- **Eurostat API (`gov_10q_ggdebt`, `gov_10q_ggnfa`, `gov_10dd_edpt1`):** Rânduri noi datorie trimestrială = `{eu_ov.get('debt_quarterly_esa_added_rows', 0)}`, trimestre noi ESA = `{eu_ov.get('esa_quarterly_added_quarters', [])}`, ani noi EDP = `{eu_ov.get('edp_annual_added_years', [])}`.",
        f"- **BNR XML (`nbrfxrates`):** Status = `{bnr_info.get('status', 'skipped')}`, observații noi adăugate = `{(bnr_info.get('overlay') or {}).get('added_rows', 0)}`, ultimul curs EUR/RON = `{(bnr_info.get('overlay') or {}).get('latest_eur_ron', 'n/a')}` (`{(bnr_info.get('overlay') or {}).get('latest_date', 'n/a')}`).",
        f"- **ECB Data Portal (`RO 10Y LTIR`, `EURIBOR 3M`):** Status = `{ecb_info.get('status', 'skipped')}`, înregistrări totale = `{ecb_info.get('rows', 0)}`.",
        f"- **Ministerul Finanțelor (`mfinante.gov.ro`):** BGC local max = `{mf_info.get('current_local_bgc_max_ym', snapshot['latest_bgc_month'])}` | Execuție MF detectată online = `{mf_bgc_page.get('latest_detected_ym', 'n/a')}` (`{mf_bgc_page.get('newer_than_local_count', 0)}` fișiere/linkuri mai noi) | Datorie MF detectată = `{mf_debt_page.get('latest_detected_ym', 'n/a')}`.",
        "",
        "---",
        "",
        "## 3. Monitorizare Știri & Indicații de Politică Fiscală (apărute față de ultima rulare)",
        "",
    ]
    fiscal_news = _load_json(MONTHLY_DIR / "fiscal_news_latest.json", {})
    if fiscal_news:
        sc = fiscal_news.get("signal_counts") or {}
        lines.append(
            f"**Interval monitorizat:** `{fiscal_news.get('since_date', 'n/a')}` → `{fiscal_news.get('until_date', 'n/a')}` "
            f"· **Știri fiscale relevante:** `{fiscal_news.get('total_items_after_filter', 0)}` "
            f"· **Semnale:** Consolidare `{sc.get('consolidare', 0)}` | Presiune/Relaxare `{sc.get('relaxare_presiune', 0)}` | Monitorizare `{sc.get('neutru_monitorizare', 0)}`  "
        )
        lines.append(f"**Orientare generală:** {fiscal_news.get('net_stance_ro', 'n/a')}")
        synth = fiscal_news.get("agent_synthesis") or {}
        takeaways = synth.get("executive_takeaways_ro") or []
        if takeaways:
            lines.append("")
            lines.append("**Sinteză indicații legislative & decizii guvernamentale (mapate în simulator):**")
            for tk in takeaways:
                lines.append(f"- {str(tk).replace(chr(10), ' ').strip()}")
        items = (fiscal_news.get("items") or [])[:12]
        if items:
            lines.extend(
                [
                    "",
                    "| Data | Sursă | Titlu Știre | Canal | Semnal Fiscal | Pârghii Model |",
                    "| :--- | :--- | :--- | :--- | :--- | :--- |",
                ]
            )
            for it in items:
                safe_title = str(it.get("title", "")).replace("|", "/").replace("\n", " ").strip()
                safe_src = str(it.get("source", "")).replace("|", "/").replace("\n", " ").strip()
                lines.append(
                    f"| `{it.get('published_date', '')}` | {safe_src} | {safe_title} | {it.get('channel_ro', '')} | {it.get('signal_ro', '')} | {it.get('mapped_levers_ro', '')} |"
                )
    else:
        lines.append("*Nu există încă date în `outputs/monthly_updates/fiscal_news_latest.json`. Rulează `python3 -m src.etl.fetch_fiscal_news`.*")

    lines.extend(
        [
            "",
            "---",
            "",
            f"## 4. Nowcast Dinamic YTD (`{nc_meta.get('latest_ym', 'n/a')}`)",
            "",
            "| Linie Bugetară | Cumulat YTD (mld. RON) | Dinamică YoY (%) | Nowcast Anual Recent (mld. RON) | Nowcast (% PIB) |",
            "| :--- | ---: | ---: | ---: | ---: |",
        ]
    )
    for _, r in nc_df.iterrows():
        yoy_s = f"{r['yoy_pct']:+.2f}%" if pd.notna(r["yoy_pct"]) else "n/a"
        lines.append(
            f"| **{r['line']}** | {r['ytd_cur_mron']/1000.0:,.2f} | {yoy_s} | {r['nowcast_recent_mron']/1000.0:,.2f} | {r['nowcast_recent_pct_gdp']:.2f}% |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 5. Traiectoria Baseline Cuplată (`2024–2031`) & Scenarii (`S0–S7`)",
            "",
            "| An | Sold Cash (% PIB) | Sold ESA (% PIB) | Dobânzi (mld. RON) | GFN (% PIB) | Datorie EDP (% PIB) | *r - g* (pp) |",
            "| ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for _, r in base_df.iterrows():
        gfn_s = f"{r['GFN_PCT_GDP']:.2f}%" if pd.notna(r["GFN_PCT_GDP"]) else "—"
        rg_s = f"{r['R_MINUS_G_PP']:+.2f}" if pd.notna(r["R_MINUS_G_PP"]) else "—"
        lines.append(
            f"| {int(r['year'])} | {r['SOLD_PCT_GDP']:.2f}% | {r['ESA_B9_PCT_GDP']:.2f}% | {r['DOBANZI']/1000.0:.2f} | {gfn_s} | {r['EDP_DEBT_PCT_GDP']:.2f}% | {rg_s} |"
        )

    lines.extend(
        [
            "",
            "| Scenariu (`2031`) | ESA B.9 2027 | ESA B.9 2031 | Datorie EDP 2031 | GFN 2031 | Dobânzi 2031 (mld.) |",
            "| :--- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for _, r in scen_df.iterrows():
        lines.append(
            f"| **{r['scenario_id']}** | {r['ESA_B9_2027_PCT_GDP']:.2f}% | {r['ESA_B9_2031_PCT_GDP']:.2f}% | {r['EDP_DEBT_2031_PCT_GDP']:.2f}% | {r['GFN_2031_PCT_GDP']:.2f}% | {r['DOBANZI_2031_MLD']:.2f} |"
        )

    tests_info = snapshot.get("tests_summary") or {}
    lines.extend(["", "---", "", "## 6. Status Verificare Automată & Suite de Teste", ""])
    if tests_info:
        lines.append("| Suită / Verificare | Status | Detalii |")
        lines.append("| :--- | :---: | :--- |")
        for tname, tdet in tests_info.items():
            st = "PASS" if tdet.get("ok") else "FAIL"
            lines.append(f"| `{tname}` | **{st}** | rc={tdet.get('returncode', 0)} ({tdet.get('duration_sec', 0):.2f}s) |")
    else:
        lines.append("*Rulează `python3 -m src.refresh_monthly` complet pentru tabelul de verificare a testelor.*")

    return "\n".join(lines) + "\n"


def main(render_pdf: bool = False, month_key: str | None = None) -> None:
    MONTHLY_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    snapshot = collect_current_snapshot(month_key=month_key)
    hist_old = _load_json(HISTORY_PATH, {"entries": []})
    hist_new, deltas, prev = compute_history_and_deltas(hist_old, snapshot)
    HISTORY_PATH.write_text(json.dumps(hist_new, indent=2, ensure_ascii=False), encoding="utf-8")

    md_text = build_monthly_markdown(snapshot, deltas, prev)
    dated_md = MONTHLY_DIR / f"Raport_Actualizare_Lunara_{snapshot['month_key']}.md"
    dated_md.write_text(md_text, encoding="utf-8")
    LATEST_MD_PATH.write_text(md_text, encoding="utf-8")
    print(f"Wrote {dated_md} and {LATEST_MD_PATH}")

    md = MarkdownIt("commonmark", {"html": True}).enable("table")
    body_html = md.render(md_text)
    doc_html = f"""<!DOCTYPE html>
<html lang="ro">
<head>
<meta charset="utf-8"/>
<title>Buletin Lunar — Model BGC & DSA România ({snapshot['month_key']})</title>
<style>{BASE_CSS}</style>
</head>
<body>
{body_html}
</body>
</html>
"""
    html_out = CACHE_DIR / f"monthly_update_{snapshot['month_key']}.html"
    html_out.write_text(doc_html, encoding="utf-8")
    print(f"Wrote {html_out} ({html_out.stat().st_size:,} bytes)")

    if render_pdf:
        pdf_out = MONTHLY_DIR / f"Raport_Actualizare_Lunara_{snapshot['month_key']}.pdf"
        render_html_to_pdf(html_out, pdf_out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", action="store_true", help="Render monthly bulletin PDF via Chrome headless")
    parser.add_argument("--month", type=str, default=None, help="Override month key YYYY-MM")
    args = parser.parse_args()
    main(render_pdf=args.pdf, month_key=args.month)
