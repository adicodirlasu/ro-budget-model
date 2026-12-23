#!/usr/bin/env python3
"""Build the dedicated full-component forecast & government policy simulator page (docs/forecast_buget.html)."""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path
import shutil
from typing import Any

from urllib.parse import urlparse

import numpy as np
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from src.models.bgc_engine import CORE_EXP_COLS, CORE_REV_COLS, _compute_residual_weights, extract_realized_bgc_year
from src.models.integrated_solver import load_phase4_inputs, load_sibling_macro_regimes, run_integrated_model


def _sanitize_json(obj: Any) -> Any:
    """Recursively convert numpy/pandas/dict keys cleanly to JSON-safe primitives."""
    if isinstance(obj, dict):
        return {str(k): _sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize_json(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        val = float(obj)
        return val if np.isfinite(val) else 0.0
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, float):
        return obj if np.isfinite(obj) else 0.0
    return obj


def _build_params_payload(inp: dict[str, Any]) -> dict[str, Any]:
    demo_df = inp["demo_df"].sort_values("An").copy()
    demo_df["pop65_growth"] = demo_df["POP_65_PLUS"].pct_change().fillna(0.0)
    pop65_map = {str(int(r["An"])): float(r["pop65_growth"]) for _, r in demo_df.iterrows()}

    pbsntm_df = inp["pbsntm_df"]
    ceil_pbs = (
        pbsntm_df[(pbsntm_df["vintage"] == "PBSNTM_aprobat_2025-01") & (pbsntm_df["indicator"] == "max_crestere_neta_anuala_pct")]
        .set_index("year")["value"]
        .to_dict()
    )
    ceil_edp = (
        pbsntm_df[(pbsntm_df["vintage"] == "EDP_revizuit_2025-07") & (pbsntm_df["indicator"] == "max_crestere_neta_anuala_pct")]
        .set_index("year")["value"]
        .to_dict()
    )
    if 2031 not in ceil_edp and 2031 in ceil_pbs:
        ceil_edp[2031] = ceil_pbs[2031]

    ec_df = inp["ec_net_exp_df"]
    ec_2024 = ec_df[ec_df["year"] == 2024].set_index("indicator")["value"].to_dict()
    ec_2025 = ec_df[ec_df["year"] == 2025].set_index("indicator")["value"].to_dict()

    bgc_m = inp["bgc_monthly"]
    rev_res_w, exp_res_w = _compute_residual_weights(bgc_m)
    obs_2026 = bgc_m[bgc_m["Luna"].str.startswith("2026-")].sort_values("Luna")
    obs_cols = ["Luna"] + CORE_REV_COLS + CORE_EXP_COLS + ["VENITURI", "CHELTUIELI"]
    obs_records = [
        {c: (str(r[c]) if c == "Luna" else float(r[c])) for c in obs_cols}
        for _, r in obs_2026.iterrows()
    ]

    return _sanitize_json(
        {
            "macro_cfg": inp["macro_cfg"],
            "tax_cfg": inp["tax_cfg"],
            "cal_cfg": inp["cal_cfg"],
            "exp_cfg": inp["exp_cfg"],
            "eu_cfg": inp["eu_cfg"],
            "fin_cfg": inp["fin_cfg"],
            "pop65_growth_map": pop65_map,
            "pbsntm_ceilings": {
                "pbsntm": {str(int(k)): float(v) for k, v in ceil_pbs.items()},
                "edp": {str(int(k)): float(v) for k, v in ceil_edp.items()},
            },
            "ec_2024": {str(k): float(v) for k, v in ec_2024.items()},
            "ec_2025": {str(k): float(v) for k, v in ec_2025.items()},
            "base_2024_bgc": extract_realized_bgc_year(2024, inp),
            "base_2025_bgc": extract_realized_bgc_year(2025, inp),
            "rev_other_weights": [float(v) for v in rev_res_w.tolist()],
            "exp_other_weights": [float(v) for v in exp_res_w.tolist()],
            "obs_monthly_2026": obs_records,
        }
    )


def _build_benchmarks(inp: dict[str, Any]) -> dict[str, Any]:
    cases = {
        "cnsp_baseline": {"overrides": {}, "enable_feedback": True},
        "internal_models_baseline": {"overrides": {"macro_regime": "internal_models_baseline"}, "enable_feedback": True},
        "internal_models_adverse": {"overrides": {"macro_regime": "internal_models_adverse"}, "enable_feedback": True},
        "preset_consolidation_mix": {
            "overrides": {
                "vat_standard_pp": {y: 1.0 for y in range(2027, 2032)},
                "vat_gap_reduction_pp": {2027: 0.7, 2028: 0.7, 2029: 0.7},
                "keep_imca_2027": True,
                "public_emp_delta_pp": {y: -0.3 for y in range(2027, 2032)},
                "public_wage_delta_pp": {y: -0.9 for y in range(2027, 2032)},
                "bunuri_subventii_level_pct": {y: -2.0 for y in range(2027, 2032)},
            },
            "enable_feedback": True,
        },
        "preset_min_wage_pensions_l360": {
            "overrides": {
                "min_wage_hike_pct": {2027: 12.0},
                "pension_mode": "statutory_l360",
                "other_social_level_pct": {y: 5.0 for y in range(2027, 2032)},
            },
            "enable_feedback": True,
        },
        "preset_tax_reform": {
            "overrides": {
                "vat_standard_pp": {y: 2.0 for y in range(2027, 2032)},
                "vat_gap_reduction_pp": {2027: 0.7, 2028: 0.7, 2029: 0.7},
                "pit_statutory_level_pp": {y: 2.0 for y in range(2027, 2032)},
                "cit_statutory_level_pp": {y: 0.5 for y in range(2027, 2032)},
                "keep_imca_2027": True,
                "dividend_statutory_level_pp": {y: 2.0 for y in range(2027, 2032)},
                "excise_level_shift_pct": {y: 5.0 for y in range(2027, 2032)},
                "property_nontax_level_pct": {y: 10.0 for y in range(2027, 2032)},
            },
            "enable_feedback": True,
        },
    }
    keep_cols = ["VENITURI", "CHELTUIELI", "SOLD", "ESA_B9_MRON", "DOBANZI", "GFN_MRON", "EDP_DEBT_MRON", "EDP_DEBT_PCT_GDP"]
    out: dict[str, Any] = {}
    for cid, spec in cases.items():
        res = run_integrated_model(2024, 2031, spec["overrides"], spec["enable_feedback"], inputs=inp)
        p = res["panel"].set_index("year")
        out[cid] = {
            "overrides": spec["overrides"],
            "enable_feedback": spec["enable_feedback"],
            "years": {
                str(y): {c: round(float(p.loc[y, c]), 4) for c in keep_cols}
                for y in range(2026, 2032)
            },
        }
    return _sanitize_json(out)


def _build_regime_cards_html(regimes_data: dict[str, Any]) -> str:
    regimes = regimes_data.get("regimes", {})
    cards: list[str] = []
    order = ["cnsp_baseline", "internal_models_baseline", "internal_models_adverse", "internal_models_favorable"]
    for rid in order:
        r = regimes.get(rid)
        if not r:
            continue
        a = r["annual"]
        active_cls = " active" if rid == "cnsp_baseline" else ""
        g26 = float(a["2026"]["real_gdp_growth_pct"])
        g27 = float(a["2027"]["real_gdp_growth_pct"])
        g28 = float(a["2028"]["real_gdp_growth_pct"])
        c27 = float(a["2027"]["cpi_avg_pct"])
        fx27 = float(a["2027"]["eur_ron_avg"])
        cards.append(
            f'<button type="button" class="regime-card{active_cls}" data-regime="{html.escape(rid, quote=True)}">'
            f'<div class="rc-title"><span class="ro">{html.escape(r["short_ro"])}</span><span class="en">{html.escape(r["short_en"])}</span></div>'
            f'<div class="rc-stats">PIB: {g26:+.2f}% / {g27:+.2f}% / {g28:+.2f}% &bull; IPC 2027: {c27:.2f}% &bull; FX 2027: {fx27:.2f}</div>'
            f'<div class="rc-desc"><span class="ro">{html.escape(r["desc_ro"])}</span><span class="en">{html.escape(r["desc_en"])}</span></div>'
            f"</button>"
        )
    return "\n        ".join(cards)


def _safe_https_href(url: str) -> str:
    raw = str(url or "").strip()
    if not raw:
        return ""
    try:
        parsed = urlparse(raw)
        if parsed.scheme == "https" and parsed.netloc and "." in parsed.netloc:
            return raw
    except Exception:
        return ""
    return ""


def _build_news_radar_html(project_dir: Path) -> str:
    news_path = project_dir / "outputs" / "monthly_updates" / "fiscal_news_latest.json"
    if not news_path.exists():
        return ""
    try:
        news = json.loads(news_path.read_text(encoding="utf-8"))
    except Exception:
        return ""

    since_d = html.escape(str(news.get("since_date", "")), quote=True)
    until_d = html.escape(str(news.get("until_date", "")), quote=True)
    counts = news.get("signal_counts") or {}
    c_cons = int(counts.get("consolidare", 0))
    c_ease = int(counts.get("relaxare_presiune", 0))
    c_watch = int(counts.get("neutru_monitorizare", 0))
    total = int(news.get("total_items_after_filter", 0))

    synth = news.get("agent_synthesis") or {}
    ov_ro = html.escape(str(synth.get("overall_signal_ro") or news.get("net_stance_ro") or ""), quote=True)
    ov_en = html.escape(str(synth.get("overall_signal_en") or news.get("net_stance_en") or ""), quote=True)
    tk_ro = "".join(f"<li>{html.escape(str(t), quote=True)}</li>" for t in (synth.get("executive_takeaways_ro") or []))
    tk_en = "".join(f"<li>{html.escape(str(t), quote=True)}</li>" for t in (synth.get("executive_takeaways_en") or []))

    takeaways_html = ""
    if tk_ro or tk_en:
        takeaways_html = (
            '<div class="news-takeaways">'
            f'<div><b><span class="ro">Sinteză direcție fiscală:</span><span class="en">Fiscal direction summary:</span></b> '
            f'<span class="ro">{ov_ro}</span><span class="en">{ov_en}</span></div>'
            f'<ul class="ro">{tk_ro}</ul><ul class="en">{tk_en}</ul>'
            "</div>"
        )

    rows_html: list[str] = []
    for it in (news.get("items") or [])[:10]:
        dt = html.escape(str(it.get("published_date", "")), quote=True)
        src = html.escape(str(it.get("source", "")), quote=True)
        title_esc = html.escape(str(it.get("title", "")), quote=True)
        href = _safe_https_href(str(it.get("link", "")))
        if href:
            title_cell = f'<a href="{html.escape(href, quote=True)}" target="_blank" rel="noopener noreferrer">{title_esc}</a>'
        else:
            title_cell = title_esc
        sig_code = str(it.get("signal", "neutru_monitorizare"))
        if sig_code not in ("consolidare", "relaxare_presiune", "neutru_monitorizare"):
            sig_code = "neutru_monitorizare"
        ch_ro = html.escape(str(it.get("channel_ro", "")), quote=True)
        ch_en = html.escape(str(it.get("channel_en", "")), quote=True)
        sg_ro = html.escape(str(it.get("signal_ro", "")), quote=True)
        sg_en = html.escape(str(it.get("signal_en", "")), quote=True)
        lv_ro = html.escape(str(it.get("mapped_levers_ro", "")), quote=True)
        lv_en = html.escape(str(it.get("mapped_levers_en", "")), quote=True)
        rows_html.append(
            f"<tr><td>{dt}</td><td>{src}</td><td>{title_cell}</td>"
            f'<td><span class="ro">{ch_ro}</span><span class="en">{ch_en}</span></td>'
            f'<td><span class="sig-pill {sig_code}"><span class="ro">{sg_ro}</span><span class="en">{sg_en}</span></span></td>'
            f'<td><span class="ro">{lv_ro}</span><span class="en">{lv_en}</span></td></tr>'
        )

    return f"""
      <div class="news-radar-panel" id="radar-stiri-fiscale">
        <div class="news-radar-head">
          <h3><span class="ro">Radar Știri &amp; Indicații Recente de Politică Fiscală ({since_d} &rarr; {until_d})</span><span class="en">Recent Fiscal Policy News &amp; Signals Radar ({since_d} &rarr; {until_d})</span></h3>
          <div class="news-badges">
            <span class="nbadge">{total} <span class="ro">știri noi</span><span class="en">new items</span></span>
            <span class="nbadge cons"><span class="ro">Consolidare</span><span class="en">Consolidation</span>: {c_cons}</span>
            <span class="nbadge ease"><span class="ro">Presiune</span><span class="en">Pressure</span>: {c_ease}</span>
            <span class="nbadge watch"><span class="ro">Monitorizare</span><span class="en">Watch</span>: {c_watch}</span>
          </div>
        </div>
        {takeaways_html}
        <div class="table-wrap">
          <table class="full-budget-table news-table">
            <thead>
              <tr>
                <th><span class="ro">Data</span><span class="en">Date</span></th>
                <th><span class="ro">Sursă</span><span class="en">Source</span></th>
                <th><span class="ro">Știre / Semnal</span><span class="en">Headline / Signal</span></th>
                <th><span class="ro">Canal</span><span class="en">Channel</span></th>
                <th><span class="ro">Semnal Fiscal</span><span class="en">Fiscal Signal</span></th>
                <th><span class="ro">Pârghii Simulator</span><span class="en">Simulator Levers</span></th>
              </tr>
            </thead>
            <tbody>{"".join(rows_html)}</tbody>
          </table>
        </div>
      </div>"""


def build_forecast_page(
    docs_dir: Path,
    assets_vendor_dir: Path,
    run_date: str,
    bgc_ym: str,
    esa_q: str,
) -> Path:
    """Generate docs/forecast_buget.html and docs/assets/budget_sim_{data.js,js,css}."""
    assets_dir = docs_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    for fname in ("budget_sim.css", "budget_sim.js"):
        src = assets_vendor_dir / fname
        if not src.exists():
            raise FileNotFoundError(f"Missing required asset source: {src}")
        shutil.copy2(src, assets_dir / fname)

    inp = load_phase4_inputs()
    regimes_data = load_sibling_macro_regimes()
    params_payload = _build_params_payload(inp)
    benchmarks_payload = _build_benchmarks(inp)

    sim_data_js = (
        "const BUDGET_MODEL_PARAMS = " + json.dumps(params_payload, ensure_ascii=False, allow_nan=False) + ";\n"
        "const MACRO_REGIMES_DATA = " + json.dumps(_sanitize_json(regimes_data), ensure_ascii=False, allow_nan=False) + ";\n"
        "const PYTHON_SOLVER_BENCHMARKS = " + json.dumps(benchmarks_payload, ensure_ascii=False, allow_nan=False) + ";\n"
    )
    (assets_dir / "budget_sim_data.js").write_text(sim_data_js, encoding="utf-8")

    gdp_q = html.escape(str(regimes_data.get("sources", {}).get("gdp_last_actual_q", "2026-Q3")))
    infl_h = html.escape(str(regimes_data.get("sources", {}).get("infl_horizon", "2026-11..2028-10")))
    run_date_esc = html.escape(run_date)
    bgc_ym_esc = html.escape(bgc_ym)
    esa_q_esc = html.escape(esa_q)
    regime_cards_html = _build_regime_cards_html(regimes_data)
    news_radar_html = _build_news_radar_html(PROJECT_DIR)

    # TODO(security): style-src keeps 'unsafe-inline' because Plotly injects inline SVG/style attributes at runtime;
    # script-src remains strictly 'self' with zero inline <script> tags. HTTP-only headers (X-Frame-Options,
    # frame-ancestors, X-Content-Type-Options) cannot be enforced via static GitHub Pages <meta> tags.
    page_html = f"""<!DOCTYPE html>
<html lang="ro">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; object-src 'none'; base-uri 'self';" />
  <title>RO-BGC / DSA — Forecast Complet pe Componente &amp; Simulator Decizii Guvernamentale (2024–2031)</title>
  <link rel="stylesheet" href="assets/style.css" />
  <link rel="stylesheet" href="assets/budget_sim.css" />
  <script src="assets/plotly.min.js" defer></script>
  <script src="assets/budget_sim_data.js" defer></script>
  <script src="assets/budget_sim.js" defer></script>
</head>
<body class="lang-ro">
  <nav class="topbar">
    <div class="topbar-inner">
      <a class="brand" href="index.html">RO-BGC / DSA <span class="tag"><span class="ro">FORECAST &amp; SIMULATOR</span><span class="en">FORECAST &amp; SIMULATOR</span></span></a>
      <div class="nav-links">
        <a href="index.html"><span class="ro">&larr; Dashboard &amp; Monte Carlo</span><span class="en">&larr; Dashboard &amp; Monte Carlo</span></a>
        <a href="#regimuri-macro"><span class="ro">RO-GDP &amp; RO-INFL</span><span class="en">RO-GDP &amp; RO-INFL</span></a>
        <a href="#simulator-guvern"><span class="ro">Simulator Guvern</span><span class="en">Policy Simulator</span></a>
        <a href="#tabel-complet"><span class="ro">Tabel Complet BGC</span><span class="en">Full Budget Table</span></a>
        <a href="#executie-lunara"><span class="ro">Profil Lunar 2026–2027</span><span class="en">Monthly Path 2026–2027</span></a>
        <a class="gh-btn" href="https://github.com/adicodirlasu/ro-budget-model" target="_blank" rel="noopener">GitHub Repo</a>
        <div class="lang-switch" role="group" aria-label="Language switch">
          <button type="button" class="lang-btn active" id="btnLangRo">RO</button>
          <button type="button" class="lang-btn" id="btnLangEn">EN</button>
        </div>
      </div>
    </div>
  </nav>

  <header class="hero" id="top">
    <div class="hero-inner">
      <div class="hero-badges">
        <span class="hbadge ok"><span class="ro">Solver Cuplat 8 Module direct în Browser (Paritate exactă Python)</span><span class="en">8-Module Coupled Fixed-Point Solver in Browser (Exact Python Parity)</span></span>
        <span class="hbadge gold"><span class="ro">Integrat cu RO-GDP ({gdp_q}) &amp; RO-INFL ({infl_h})</span><span class="en">Integrated with RO-GDP ({gdp_q}) &amp; RO-INFL ({infl_h})</span></span>
        <span class="hbadge"><span class="ro">Actualizat: {run_date_esc} | BGC: {bgc_ym_esc} | ESA: {esa_q_esc}</span><span class="en">Updated: {run_date_esc} | BGC: {bgc_ym_esc} | ESA: {esa_q_esc}</span></span>
      </div>
      <h1><span class="ro">Forecast Bugetar Complet pe Componente &amp; Simulator de Decizii Guvernamentale (2024–2031)</span><span class="en">Full Component-by-Component Budget Forecast &amp; Government Policy Simulator (2024–2031)</span></h1>
      <p class="lead">
        <span class="ro">Simulează în timp real efectul deciziilor guvernamentale privind taxele (TVA standard/redus, gap TVA, IVG, profit, IMCA, CAS/CASS, accize, proprietate), salariul minim pe economie, pensiile (Legea 360/2023 vs. PBSNTM), alocațiile sociale, salariile publice, investițiile și fondurile UE — sub 4 regimuri macroeconomice cuplate (CNSP Oficial și modelele interne RO-GDP + RO-INFL).</span>
        <span class="en">Simulate in real time the full fiscal impact of government decisions on taxes (standard/reduced VAT, VAT gap, PIT, CIT, IMCA, SSC, excises, property), minimum gross wage, public pensions (Law 360/2023 vs. PBSNTM), social benefits, public payroll, capex, and EU funds — across 4 coupled macro regimes (Official CNSP and internal RO-GDP + RO-INFL models).</span>
      </p>
      <div class="kpi-strip-8">
        <div class="kpi-card-live blue">
          <div class="lbl"><span class="ro">PIB Nominal (2027 / 2031)</span><span class="en">Nominal GDP (2027 / 2031)</span></div>
          <div class="val" id="kpiGdpVal">—</div>
          <div class="sub" id="kpiGdpSub">—</div>
          <span class="delta" id="kpiGdpDel">—</span>
        </div>
        <div class="kpi-card-live green">
          <div class="lbl"><span class="ro">Venituri Totale BGC (2031)</span><span class="en">Total BGC Revenues (2031)</span></div>
          <div class="val" id="kpiRevVal">—</div>
          <div class="sub" id="kpiRevSub">—</div>
          <span class="delta" id="kpiRevDel">—</span>
        </div>
        <div class="kpi-card-live">
          <div class="lbl"><span class="ro">Cheltuieli Totale BGC (2031)</span><span class="en">Total BGC Expenditures (2031)</span></div>
          <div class="val" id="kpiExpVal">—</div>
          <div class="sub" id="kpiExpSub">—</div>
          <span class="delta" id="kpiExpDel">—</span>
        </div>
        <div class="kpi-card-live purple">
          <div class="lbl"><span class="ro">Sold ESA 2010 &amp; Cash (2031)</span><span class="en">ESA 2010 &amp; Cash Balance (2031)</span></div>
          <div class="val" id="kpiEsaVal">—</div>
          <div class="sub" id="kpiEsaSub">—</div>
          <span class="delta" id="kpiEsaDel">—</span>
        </div>
        <div class="kpi-card-live">
          <div class="lbl"><span class="ro">Asistență Socială &amp; Pensii (2031)</span><span class="en">Social Assistance &amp; Pensions (2031)</span></div>
          <div class="val" id="kpiSocVal">—</div>
          <div class="sub" id="kpiSocSub">—</div>
          <span class="delta" id="kpiSocDel">—</span>
        </div>
        <div class="kpi-card-live red">
          <div class="lbl"><span class="ro">Datorie Publică EDP (2031)</span><span class="en">EDP Public Debt (2031)</span></div>
          <div class="val" id="kpiDebtVal">—</div>
          <div class="sub" id="kpiDebtSub">—</div>
          <span class="delta" id="kpiDebtDel">—</span>
        </div>
        <div class="kpi-card-live blue">
          <div class="lbl"><span class="ro">GFN &amp; Dobânzi Cash (2031)</span><span class="en">GFN &amp; Cash Interest (2031)</span></div>
          <div class="val" id="kpiGfnVal">—</div>
          <div class="sub" id="kpiGfnSub">—</div>
          <span class="delta" id="kpiGfnDel">—</span>
        </div>
        <div class="kpi-card-live green">
          <div class="lbl"><span class="ro">Regula PBSNTM / Cont de Control</span><span class="en">PBSNTM Rule / Control Account</span></div>
          <div class="val" id="kpiRuleVal">—</div>
          <div class="sub" id="kpiRuleSub">—</div>
          <span class="delta" id="kpiRuleDel">—</span>
        </div>
      </div>
    </div>
  </header>

  <main class="container">
    <section class="sec" id="regimuri-macro">
      <h2 class="sec-title"><span class="ro">1. Regimuri Macroeconomice &amp; Proiecții Integrate (RO-GDP Model + RO-INFL Model)</span><span class="en">1. Macroeconomic Regimes &amp; Integrated Projections (RO-GDP Model + RO-INFL Model)</span></h2>
      <p class="sec-sub"><span class="ro">Selectați scenariul macroeconomic pentru a comuta instantaneu între prognoza oficială CNSP și proiecțiile cuplate din proiectele surori RO-GDP (Ensemble MinT / BVAR) și RO-INFL (8 componente BNR, 24 luni).</span><span class="en">Select the macroeconomic regime to switch instantaneously between official CNSP assumptions and the coupled forecasts from sibling projects RO-GDP (Ensemble MinT / BVAR) and RO-INFL (8 NBR components, 24M).</span></p>
      <div class="regime-grid">
        {regime_cards_html}
      </div>
      <div class="grid-2">
        <div class="panel"><div id="fig_macro_gdp_qoq"></div></div>
        <div class="panel"><div id="fig_macro_gdp_comp"></div></div>
      </div>
      <div class="grid-2">
        <div class="panel"><div id="fig_macro_infl_paths"></div></div>
        <div class="panel"><div id="fig_macro_infl_comp"></div></div>
      </div>
      <div class="panel">
        <h3><span class="ro">Cadrul Macroeconomic Anual Comparativ (2024–2031)</span><span class="en">Comparative Annual Macroeconomic Framework (2024–2031)</span></h3>
        <div class="table-wrap sticky-col">
          <table class="full-budget-table">
            <thead>
              <tr>
                <th><span class="ro">Indicator Macroeconomic</span><span class="en">Macro Indicator</span></th>
                <th>2024</th><th>2025</th><th>2026</th><th>2027</th><th>2028</th><th>2029</th><th>2030</th><th>2031</th>
              </tr>
            </thead>
            <tbody id="macroTableBody"></tbody>
          </table>
        </div>
        <div class="small-note"><span class="ro">Notă: Treceți cursorul peste celulele colorate pentru a vedea valoarea CNSP de referință și diferența Δ. Surse: <code>GDP Model/Gemini</code> ({gdp_q}) și <code>Inflation Model/Gemini</code> ({infl_h}).</span><span class="en">Note: Hover highlighted cells to view official CNSP reference and Δ wedge. Sources: <code>GDP Model/Gemini</code> ({gdp_q}) and <code>Inflation Model/Gemini</code> ({infl_h}).</span></div>
      </div>
    </section>

    <section class="sec" id="simulator-guvern">
      <h2 class="sec-title"><span class="ro">2. Simulator Interactiv de Decizii Guvernamentale</span><span class="en">2. Interactive Government Policy Decision Simulator</span></h2>
      <p class="sec-sub"><span class="ro">Orice modificare recalculează endogen toate cele 11 linii de venituri, 12 linii de cheltuieli, puntea Cash–ESA 2010, GFN pe 5 canale, spread-ul ASW/CDS, dobânzile și dinamica datoriei publice (cu feedback macroeconomic Keynesian).</span><span class="en">Every adjustment re-solves all 11 revenue lines, 12 expenditure lines, Cash–ESA 2010 bridge, 5-channel GFN, endogenous ASW/CDS spreads, interest bill, and debt dynamics (with Keynesian macro feedback).</span></p>

      <div class="solver-status-bar" id="solverStatusBar">Initializare solver...</div>
      {news_radar_html}

      <div class="sim-toolbar">
        <label for="selMacroRegime"><span class="ro">Regim Macro:</span><span class="en">Macro Regime:</span>
          <select id="selMacroRegime">
            <option value="cnsp_baseline">CNSP / PBSNTM Oficial</option>
            <option value="internal_models_baseline">RO-GDP Ensemble + RO-INFL (Bază)</option>
            <option value="internal_models_adverse">Stres EA20 + Energie (Advers)</option>
            <option value="internal_models_favorable">Favorabil EA20 + Dezinflație</option>
          </select>
        </label>
        <label for="selStartYear"><span class="ro">An intrare în vigoare:</span><span class="en">Start year:</span>
          <select id="selStartYear">
            <option value="2026">2026</option>
            <option value="2027" selected>2027</option>
            <option value="2028">2028</option>
          </select>
        </label>
        <label for="chkMacroFeedback">
          <input type="checkbox" id="chkMacroFeedback" checked />
          <span class="ro">Feedback Macro Keynesian (multiplicatori 0.85 / 0.50 / −0.35)</span>
          <span class="en">Keynesian Macro Feedback (0.85 / 0.50 / −0.35 multipliers)</span>
        </label>
      </div>

      <div class="preset-bar">
        <button type="button" class="preset-btn primary" id="presetBase"><span class="ro">Baseline CNSP</span><span class="en">CNSP Baseline</span></button>
        <button type="button" class="preset-btn blue" id="presetInternal"><span class="ro">Modele RO-GDP + RO-INFL</span><span class="en">RO-GDP + RO-INFL</span></button>
        <button type="button" class="preset-btn amber" id="presetSocial"><span class="ro">Salariu Minim +12% &amp; Pensii L360</span><span class="en">Min Wage +12% &amp; L360 Pensions</span></button>
        <button type="button" class="preset-btn green" id="presetMixS1"><span class="ro">Consolidare Mixtă S1 (-2.8%)</span><span class="en">Mixed Consolidation S1 (-2.8%)</span></button>
        <button type="button" class="preset-btn" id="presetTaxReform"><span class="ro">Reformă Fiscală Venituri</span><span class="en">Revenue Tax Reform</span></button>
        <button type="button" class="preset-btn" id="presetExpCut"><span class="ro">Ajustare Cheltuieli Publice</span><span class="en">Spending Restraint</span></button>
        <button type="button" class="preset-btn" id="presetEuBoost"><span class="ro">Impuls Investiții &amp; UE (+15%)</span><span class="en">EU Funds &amp; Capex Boost (+15%)</span></button>
      </div>

      <div class="lever-grid-4">
        <div class="lever-box">
          <h4><span class="ro">A. Taxe pe Consum &amp; Conformare ANAF</span><span class="en">A. Consumption Taxes &amp; Compliance</span></h4>
          <div class="lrow">
            <div class="lrow-head"><span><span class="ro">TVA cotă standard (bază 21%)</span><span class="en">Standard VAT rate (base 21%)</span></span><span class="lval" id="lblVatStd">+0.0 pp (21.0%)</span></div>
            <input type="range" id="slVatStd" min="-3" max="4" step="0.5" value="0" />
          </div>
          <div class="lrow">
            <div class="lrow-head"><span><span class="ro">TVA cotă redusă (bază 11%)</span><span class="en">Reduced VAT rate (base 11%)</span></span><span class="lval" id="lblVatRed">+0.0 pp (11.0%)</span></div>
            <input type="range" id="slVatRed" min="-6" max="5" step="0.5" value="0" />
          </div>
          <div class="lrow">
            <div class="lrow-head"><span><span class="ro">Reducere Gap TVA (3 ani)</span><span class="en">VAT Gap reduction (3 yrs)</span></span><span class="lval" id="lblVatGap">+0.0 pp/an</span></div>
            <input type="range" id="slVatGap" min="-1" max="2" step="0.1" value="0" />
          </div>
          <div class="lrow">
            <div class="lrow-head"><span><span class="ro">Accize (nivel tarife)</span><span class="en">Excise duties (tariff level)</span></span><span class="lval" id="lblExcise">+0.0%</span></div>
            <input type="range" id="slExcise" min="-10" max="20" step="1" value="0" />
          </div>
        </div>

        <div class="lever-box gold">
          <h4><span class="ro">B. Muncă, Salariu Minim, Capital &amp; Proprietate</span><span class="en">B. Labor, Min Wage, Capital &amp; Property</span></h4>
          <div class="lrow">
            <div class="lrow-head"><span><span class="ro">Salariul minim brut pe economie</span><span class="en">Statutory gross minimum wage</span></span><span class="lval" id="lblMinWage">+0% (4,325 RON)</span></div>
            <input type="range" id="slMinWage" min="-5" max="25" step="1" value="0" />
            <div class="lrow-hint"><span class="ro">Transmisie: CAS/CASS, IVG, grila publică, consum/IPC, profit</span><span class="en">Pass-through: SSC, PIT, public wage grid, consumption/CPI, CIT</span></div>
          </div>
          <div class="lrow">
            <div class="lrow-head"><span><span class="ro">Impozit pe venit / IVG (bază 10%)</span><span class="en">Personal Income Tax (base 10%)</span></span><span class="lval" id="lblPit">+0.0 pp (10.0%)</span></div>
            <input type="range" id="slPit" min="-3" max="6" step="0.5" value="0" />
          </div>
          <div class="lrow">
            <div class="lrow-head"><span><span class="ro">Contribuții sociale CAS+CASS (35%)</span><span class="en">Social Contrib. CAS+CASS (35%)</span></span><span class="lval" id="lblCasCass">+0.0 pp (35.0%)</span></div>
            <input type="range" id="slCasCass" min="-5" max="5" step="0.5" value="0" />
          </div>
          <div class="lrow">
            <div class="lrow-head"><span><span class="ro">Impozit pe profit / CIT (bază 16%)</span><span class="en">Corporate Income Tax (base 16%)</span></span><span class="lval" id="lblCit">+0.0 pp (16.0%)</span></div>
            <input type="range" id="slCit" min="-4" max="6" step="0.5" value="0" />
          </div>
          <div class="lrow">
            <label class="check-row" for="chkKeepImca">
              <input type="checkbox" id="chkKeepImca" />
              <span class="ro">Menține IMCA 0.5% în 2027+</span><span class="en">Keep 0.5% IMCA in 2027+</span>
            </label>
          </div>
          <div class="lrow">
            <div class="lrow-head"><span><span class="ro">Impozit dividende (bază 16%)</span><span class="en">Dividend tax rate (base 16%)</span></span><span class="lval" id="lblDivTax">+0.0 pp (16.0%)</span></div>
            <input type="range" id="slDivTax" min="-6" max="4" step="1" value="0" />
          </div>
          <div class="lrow">
            <div class="lrow-head"><span><span class="ro">Proprietate &amp; dividende stat</span><span class="en">Property tax &amp; SOE dividends</span></span><span class="lval" id="lblPropNontax">+0.0%</span></div>
            <input type="range" id="slPropNontax" min="-15" max="40" step="2.5" value="0" />
          </div>
        </div>

        <div class="lever-box red">
          <h4><span class="ro">C. Pensii, Asistență Socială &amp; Salarii Publice</span><span class="en">C. Pensions, Social Aid &amp; Public Payroll</span></h4>
          <div class="lrow">
            <div class="lrow-head"><span><span class="ro">Regim indexare pensii (VPR)</span><span class="en">Pension indexation rule (VPR)</span></span></div>
            <select id="selPensionMode">
              <option value="capped_pbsntm">Plafonat PBSNTM (Baseline)</option>
              <option value="statutory_l360">Integral Legea 360/2023 (IPC t-2 + 50% salariu real)</option>
            </select>
          </div>
          <div class="lrow">
            <div class="lrow-head"><span><span class="ro">Ajustare suplimentară VPR</span><span class="en">Additional VPR indexation</span></span><span class="lval" id="lblVprDelta">+0.00 pp/an</span></div>
            <input type="range" id="slVprDelta" min="-4" max="6" step="0.25" value="0" />
          </div>
          <div class="lrow">
            <div class="lrow-head"><span><span class="ro">Alte prestații (alocații, ajutoare)</span><span class="en">Other social benefits (allowances)</span></span><span class="lval" id="lblOtherSocial">+0.0%</span></div>
            <input type="range" id="slOtherSocial" min="-15" max="25" step="1" value="0" />
          </div>
          <div class="lrow">
            <div class="lrow-head"><span><span class="ro">Salarii medii sector public (Δ ritm)</span><span class="en">Public sector wage growth (Δ)</span></span><span class="lval" id="lblPubWage">+0.00 pp/an</span></div>
            <input type="range" id="slPubWage" min="-4" max="5" step="0.25" value="0" />
          </div>
          <div class="lrow">
            <div class="lrow-head"><span><span class="ro">Posturi ocupate sector public (Δ)</span><span class="en">Public headcount growth (Δ)</span></span><span class="lval" id="lblPubEmp">+0.00 pp/an</span></div>
            <input type="range" id="slPubEmp" min="-3" max="2" step="0.25" value="0" />
          </div>
        </div>

        <div class="lever-box green">
          <h4><span class="ro">D. Bunuri, Subvenții, Investiții &amp; Fonduri UE</span><span class="en">D. Goods, Subsidies, Capex &amp; EU Funds</span></h4>
          <div class="lrow">
            <div class="lrow-head"><span><span class="ro">Bunuri &amp; servicii și subvenții</span><span class="en">Goods &amp; services and subsidies</span></span><span class="lval" id="lblBsSub">+0.0%</span></div>
            <input type="range" id="slBsSub" min="-15" max="15" step="1" value="0" />
          </div>
          <div class="lrow">
            <div class="lrow-head"><span><span class="ro">Investiții naționale (Capital)</span><span class="en">National capital expenditure</span></span><span class="lval" id="lblCapex">+0.0%</span></div>
            <input type="range" id="slCapex" min="-20" max="30" step="2" value="0" />
          </div>
          <div class="lrow">
            <div class="lrow-head"><span><span class="ro">Absorbție Fonduri UE (Coez. &amp; PNRR)</span><span class="en">EU Funds absorption (Coh. &amp; RRF)</span></span><span class="lval" id="lblEuAbsorb">+0.0%</span></div>
            <input type="range" id="slEuAbsorb" min="-30" max="20" step="2.5" value="0" />
          </div>
          <div class="lrow">
            <div class="lrow-head"><span><span class="ro">An comparat în graficul pe componente</span><span class="en">Comparison year (delta bar chart)</span></span></div>
            <select id="selDeltaYear">
              <option value="2026">2026</option>
              <option value="2027" selected>2027</option>
              <option value="2028">2028</option>
              <option value="2029">2029</option>
              <option value="2030">2030</option>
              <option value="2031">2031</option>
            </select>
          </div>
        </div>
      </div>

      <div class="grid-2">
        <div class="panel"><div id="fig_sim_balances"></div></div>
        <div class="panel"><div id="fig_sim_debt_gfn"></div></div>
      </div>
      <div class="grid-2">
        <div class="panel"><div id="fig_sim_delta_comp"></div></div>
        <div class="panel"><div id="fig_sim_structure"></div></div>
      </div>
    </section>

    <section class="sec" id="tabel-complet">
      <h2 class="sec-title"><span class="ro">3. Forecast Complet al Bugetului General Consolidat pe Fiecare Componentă (2024–2031)</span><span class="en">3. Full Component-by-Component Consolidated General Budget Forecast (2024–2031)</span></h2>
      <p class="sec-sub"><span class="ro">Tabel integrat cu toate cele 11 linii de venituri, 12 linii de cheltuieli (inclusiv defalcarea Pensii / Alte prestații), puntea Cash–ESA 2010, regula PBSNTM, finanțarea GFN pe 5 canale și datoria EDP cu descompunere Maastricht Snowball.</span><span class="en">Integrated table displaying all 11 revenue streams, 12 expenditure streams (with Pensions / Other Social split), Cash–ESA 2010 bridge, PBSNTM rule, 5-channel GFN funding, and EDP Debt with Maastricht Snowball decomposition.</span></p>
      <div class="panel">
        <div class="controls">
          <label for="selTableUnit"><span class="ro">Unitate de afișare:</span><span class="en">Display unit:</span>
            <select id="selTableUnit">
              <option value="bln" selected>mld. RON (Simulat)</option>
              <option value="mln">mil. RON (Simulat)</option>
              <option value="pct_gdp">% din PIB (Simulat)</option>
              <option value="yoy">Ritm anual YoY (%)</option>
              <option value="d_bln">Δ vs. Baseline CNSP (mld. RON)</option>
              <option value="d_pp">Δ vs. Baseline CNSP (pp PIB)</option>
            </select>
          </label>
          <label for="selTableCat"><span class="ro">Filtru secțiune:</span><span class="en">Section filter:</span>
            <select id="selTableCat">
              <option value="all" selected>Toate secțiunile (Macro + Venituri + Cheltuieli + ESA + GFN)</option>
              <option value="rev">Doar Venituri BGC (13 linii)</option>
              <option value="exp">Doar Cheltuieli BGC (15 linii)</option>
              <option value="esa">Solduri, Punte Cash–ESA &amp; PBSNTM</option>
              <option value="fin">Finanțare GFN, Spread &amp; Datorie EDP</option>
            </select>
          </label>
          <button type="button" class="export-btn" id="btnExportCsv"><span class="ro">Descarcă Tabel Simulat (.csv)</span><span class="en">Export Simulated Table (.csv)</span></button>
        </div>
        <div class="table-wrap sticky-col">
          <table class="full-budget-table">
            <thead>
              <tr>
                <th><span class="ro">Componentă Bugetară</span><span class="en">Budget Line Item</span></th>
                <th>2024</th><th>2025</th><th>2026</th><th>2027</th><th>2028</th><th>2029</th><th>2030</th><th>2031</th>
              </tr>
            </thead>
            <tbody id="fullBudgetBody"></tbody>
          </table>
        </div>
      </div>
    </section>

    <section class="sec" id="executie-lunara">
      <h2 class="sec-title"><span class="ro">4. Profilul Lunar al Execuției și Proiecției BGC (2026–2027, 24 Luni)</span><span class="en">4. Monthly BGC Execution &amp; Seasonal Forecast Path (2026–2027, 24 Months)</span></h2>
      <p class="sec-sub"><span class="ro">Reconciliere exactă între lunile deja realizate în 2026 (REAL, Ministerul Finanțelor) și lunile prognozate sezonier (PRG) astfel încât suma celor 12 luni să coincidă exact cu proiecția anuală simulată.</span><span class="en">Exact reconciliation between realized 2026 monthly outturns (ACT, Ministry of Finance) and seasonally distributed forecast months (FCT) summing identically to the simulated annual budget.</span></p>
      <div class="panel"><div id="fig_monthly_path"></div></div>
      <div class="panel">
        <div class="table-wrap sticky-col">
          <table class="full-budget-table">
            <thead>
              <tr>
                <th><span class="ro">Luna (mld. RON)</span><span class="en">Month (bn RON)</span></th>
                <th>Venituri</th><th>TVA</th><th>Accize</th><th>CAS/CASS</th><th>IVG</th><th>Profit</th>
                <th>Cheltuieli</th><th>Personal</th><th>Bunuri/S.</th><th>Dobânzi</th><th>Asist. Soc.</th><th>Capital</th><th>Sold</th>
              </tr>
            </thead>
            <tbody id="monthlyTableBody"></tbody>
          </table>
        </div>
      </div>
    </section>
  </main>

  <footer>
    <b><span class="ro">RO-BGC / DSA România</span><span class="en">RO-BGC / DSA Romania</span></b> &bull;
    <a href="index.html"><span class="ro">Dashboard Principal &amp; Monte Carlo</span><span class="en">Main Dashboard &amp; Monte Carlo</span></a> &bull;
    <span class="ro">Autor:</span><span class="en">Author:</span> Adrian Codirlașu (<a href="https://github.com/adicodirlasu" target="_blank" rel="noopener">@adicodirlasu</a>) &bull;
    <span class="ro">Actualizat:</span><span class="en">Updated:</span> {run_date_esc}
  </footer>
</body>
</html>
"""
    out_path = docs_dir / "forecast_buget.html"
    out_path.write_text(page_html, encoding="utf-8")
    print(f"Wrote forecast page to {out_path} ({out_path.stat().st_size:,} bytes) + budget_sim_data.js ({(assets_dir / 'budget_sim_data.js').stat().st_size:,} bytes)")
    return out_path


def main() -> None:
    build_forecast_page(
        docs_dir=PROJECT_DIR / "docs",
        assets_vendor_dir=PROJECT_DIR / "assets",
        run_date="2026-12",
        bgc_ym="2026-10",
        esa_q="2026-Q2",
    )


if __name__ == "__main__":
    main()
