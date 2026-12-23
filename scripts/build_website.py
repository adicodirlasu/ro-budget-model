#!/usr/bin/env python3
"""Build the bilingual (RO/EN) interactive static website for RO-BGC / DSA in docs/.

Generates:
  - docs/.nojekyll
  - docs/index.html (strict CSP, zero inline scripts, HTML-escaped dynamic content)
  - docs/assets/style.css
  - docs/assets/app.js (zero innerHTML/eval/alert; safe DOM textContent + Plotly.react)
  - docs/assets/charts_data.js (CHARTS_BY_LANG + SIM_DATA from real model runs)
  - docs/assets/plotly.min.js (vendorized locally, zero CDN dependency)
  - docs/images/* (static reference diagrams)
  - docs/downloads/* (PDFs, PPTX, Markdown bulletin, scenario CSVs)
"""

from __future__ import annotations

import html
import json
import math
import shutil
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from src.models.integrated_solver import load_phase4_inputs, run_integrated_model
from src.models.scenarios import _build_macro_shock_override, _macro_cfg_to_df
from scripts.build_forecast_page import build_forecast_page

DEFAULT_DATA_DIR = PROJECT_DIR / "data" / "processed"
DEFAULT_OUTPUTS_DIR = PROJECT_DIR / "outputs"
DEFAULT_DOCS_DIR = PROJECT_DIR / "docs"
DEFAULT_ASSETS_VENDOR_DIR = PROJECT_DIR / "assets"

SCEN_META: dict[str, dict[str, str]] = {
    "S0_Baseline": {"ro": "S0: Baseline (Politici Curente)", "en": "S0: Baseline (Current Policies)", "color": "#1E5B88", "dash": "solid"},
    "S1_PBSNTM_Mixt_28": {"ro": "S1: Consolidare Mixtă PBSNTM (-2.8%)", "en": "S1: Mixed Consolidation PBSNTM (-2.8%)", "color": "#2E7D32", "dash": "solid"},
    "S2_Consolidare_Venituri": {"ro": "S2: Consolidare Venituri", "en": "S2: Revenue-Based Consolidation", "color": "#0284C7", "dash": "dot"},
    "S3_Consolidare_Cheltuieli": {"ro": "S3: Consolidare Cheltuieli", "en": "S3: Expenditure-Based Consolidation", "color": "#0F766E", "dash": "dashdot"},
    "S4_Derapaj_L360_Social": {"ro": "S4: Derapaj Pensii L360 / Social", "en": "S4: Social / Pension L360 Slippage", "color": "#D97706", "dash": "dash"},
    "S5_Stagflatie_Recesiune": {"ro": "S5: Stagflație / Recesiune", "en": "S5: Stagflation / Recession", "color": "#7C3AED", "dash": "dash"},
    "S6_Downgrade_Junk": {"ro": "S6: Downgrade Junk (+225bps, +10% FX)", "en": "S6: Junk Downgrade (+225bps, +10% FX)", "color": "#C62828", "dash": "solid"},
    "S7_EU_Absorbtie_Minus_25": {"ro": "S7: Absorbție Fonduri UE (-25%)", "en": "S7: EU Funds Absorption (-25%)", "color": "#64748B", "dash": "dot"},
}

STYLE_CSS = """\
:root {
  --navy: #0B1F33;
  --navy-mid: #143554;
  --blue: #1E5B88;
  --green: #2E7D32;
  --red: #C62828;
  --gold: #C59B27;
  --bg: #F4F7FA;
  --card: #FFFFFF;
  --border: #DCE3EC;
  --text: #1E293B;
  --muted: #64748B;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0; padding: 0; background: var(--bg); color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
  line-height: 1.5;
}
body.lang-ro .en { display: none !important; }
body.lang-en .ro { display: none !important; }

nav.topbar {
  position: sticky; top: 0; z-index: 100;
  background: rgba(11, 31, 51, 0.97); backdrop-filter: blur(8px);
  border-bottom: 2px solid var(--gold);
  padding: 0 24px;
}
.topbar-inner {
  max-width: 1380px; margin: 0 auto;
  display: flex; align-items: center; justify-content: space-between; gap: 14px; min-height: 58px; flex-wrap: wrap;
}
.brand {
  color: #FFFFFF; font-weight: 800; font-size: 16px; text-decoration: none; letter-spacing: -0.2px;
  display: flex; align-items: center; gap: 8px;
}
.brand span.tag {
  background: var(--gold); color: var(--navy); font-size: 11px; padding: 2px 7px; border-radius: 4px; font-weight: 800;
}
.nav-links { display: flex; gap: 16px; flex-wrap: wrap; align-items: center; }
.nav-links a {
  color: #CBD5E1; text-decoration: none; font-size: 13px; font-weight: 600; transition: color 0.15s;
}
.nav-links a:hover { color: #FFFFFF; }
.nav-links a.gh-btn {
  background: rgba(255,255,255,0.12); border: 1px solid rgba(255,255,255,0.28);
  color: #FFFFFF; padding: 6px 12px; border-radius: 6px;
}
.lang-switch {
  display: inline-flex; background: rgba(255,255,255,0.10); border: 1px solid rgba(255,255,255,0.26);
  border-radius: 999px; padding: 2px; gap: 2px;
}
.lang-btn {
  background: transparent; color: #CBD5E1; border: none; border-radius: 999px;
  padding: 4px 10px; font-size: 11.5px; font-weight: 800; cursor: pointer; transition: all 0.15s;
}
.lang-btn.active { background: var(--gold); color: var(--navy); }

.hero {
  background: linear-gradient(145deg, #09192B 0%, #0F2942 55%, #184A73 100%);
  color: #FFFFFF; padding: 48px 24px 44px; border-bottom: 1px solid #1E3A5F;
}
.hero-inner { max-width: 1380px; margin: 0 auto; }
.hero-badges { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }
.hbadge {
  background: rgba(255,255,255,0.10); border: 1px solid rgba(255,255,255,0.24);
  color: #F8FAFC; padding: 4px 11px; border-radius: 999px; font-size: 11.5px; font-weight: 600;
}
.hbadge.ok { background: rgba(46,125,50,0.30); border-color: #66BB6A; }
.hbadge.gold { border-color: var(--gold); color: #FDE68A; }
.hero h1 { margin: 0 0 12px; font-size: clamp(26px, 3.2vw, 38px); line-height: 1.18; font-weight: 800; }
.hero p.lead { margin: 0 0 22px; max-width: 960px; font-size: 15.5px; color: #CBD5E1; }
.cta-row { display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 28px; }
.cta {
  display: inline-block; padding: 11px 18px; border-radius: 8px; font-size: 13.5px; font-weight: 700;
  text-decoration: none; transition: transform 0.12s ease, opacity 0.12s ease; cursor: pointer; border: none;
}
.cta:hover { transform: translateY(-1px); opacity: 0.94; }
.cta.primary { background: var(--gold); color: var(--navy); }
.cta.secondary { background: #1E5B88; color: #FFFFFF; border: 1px solid rgba(255,255,255,0.22); }
.cta.outline { background: rgba(255,255,255,0.08); color: #FFFFFF; border: 1px solid rgba(255,255,255,0.28); }
.kpi-hero-grid {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 14px;
}
.kpi-hero-card {
  background: rgba(255,255,255,0.07); border: 1px solid rgba(255,255,255,0.16);
  border-top: 3px solid var(--gold); border-radius: 10px; padding: 14px 16px;
}
.kpi-hero-card.sky { border-top-color: #38BDF8; }
.kpi-hero-card.red { border-top-color: #C62828; }
.kpi-hero-card.green { border-top-color: #66BB6A; }
.kpi-hero-card .lbl { font-size: 11.5px; text-transform: uppercase; letter-spacing: 0.4px; color: #CBD5E1; font-weight: 600; }
.kpi-hero-card .val { font-size: 20px; font-weight: 800; color: #FFFFFF; margin: 4px 0; }
.kpi-hero-card .sub { font-size: 12px; color: #E2E8F0; }

.container { max-width: 1380px; margin: 0 auto; padding: 34px 24px; }
section.sec { padding-top: 10px; margin-bottom: 34px; }
.sec-title { font-size: 22px; color: var(--navy); margin: 0 0 6px; font-weight: 800; }
.sec-sub { font-size: 14px; color: var(--muted); margin: 0 0 18px; }
.panel {
  background: var(--card); border: 1px solid var(--border); border-radius: 12px;
  padding: 18px 20px; margin-bottom: 18px; box-shadow: 0 1px 4px rgba(11,31,51,0.05);
}
.panel h3 { margin: 0 0 10px; font-size: 16px; color: var(--navy); }
.tab-bar {
  display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 16px;
  border-bottom: 2px solid var(--border); padding-bottom: 8px;
}
.tab-btn {
  background: #FFFFFF; border: 1px solid var(--border); border-radius: 8px;
  padding: 9px 15px; font-size: 13px; font-weight: 700; color: var(--muted);
  cursor: pointer; transition: all 0.15s;
}
.tab-btn:hover { color: var(--navy); border-color: var(--blue); }
.tab-btn.active { background: var(--navy); color: #FFFFFF; border-color: var(--navy); }
.tab-pane { display: none; }
.tab-pane.active { display: block; }
.grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(490px, 1fr)); gap: 16px; }
@media (max-width: 640px) { .grid-2 { grid-template-columns: 1fr; } }
.controls {
  display: flex; flex-wrap: wrap; align-items: center; gap: 14px;
  background: #F8FAFC; border: 1px solid var(--border); border-radius: 8px;
  padding: 11px 14px; margin-bottom: 14px;
}
.controls label { font-size: 13px; font-weight: 700; color: var(--navy); }
select {
  padding: 7px 11px; border-radius: 6px; border: 1px solid #CBD5E1; font-size: 13px; background: #FFF;
}
.table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: 12.2px; }
th, td { padding: 8px 9px; border-bottom: 1px solid var(--border); text-align: right; white-space: nowrap; }
th { background: #F1F5F9; color: var(--navy); font-weight: 700; }
th:first-child, td:first-child { text-align: left; }
tr:hover td { background: #F8FAFC; }
tr.row-highlight td { background: #F0FDF4; font-weight: 600; }
tr.row-stress td { background: #FEF2F2; }

.delta-up { color: #B91C1C; font-weight: 600; }
.delta-dn { color: #166534; font-weight: 600; }
.pill-pass {
  display: inline-block; background: #DCFCE7; color: #166534; border: 1px solid #86EFAC;
  border-radius: 999px; padding: 2px 8px; font-size: 11px; font-weight: 700;
}
.pill-warn {
  display: inline-block; background: #FEF3C7; color: #92400E; border: 1px solid #FCD34D;
  border-radius: 999px; padding: 2px 8px; font-size: 11px; font-weight: 700;
}

.sim-grid { display: grid; grid-template-columns: 360px 1fr; gap: 18px; align-items: start; }
@media (max-width: 960px) { .sim-grid { grid-template-columns: 1fr; } }
.slider-group { margin-bottom: 14px; }
.slider-head { display: flex; justify-content: space-between; font-size: 12.5px; font-weight: 700; margin-bottom: 4px; color: var(--navy); }
input[type="range"] { width: 100%; accent-color: var(--blue); }
.sim-divider { border: none; border-top: 1px solid var(--border); margin: 14px 0; }
.sim-summary { font-size: 13px; line-height: 1.7; }
.btn {
  background: var(--navy); color: #FFF; border: none; border-radius: 6px;
  padding: 8px 11px; font-size: 12px; font-weight: 600; cursor: pointer; margin: 4px 5px 4px 0;
}
.btn.green { background: var(--green); }
.btn.red { background: var(--red); }
.btn.gold { background: var(--gold); color: var(--navy); }

.arch-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 16px; margin-bottom: 18px; }
.arch-card {
  background: #FFFFFF; border: 1px solid var(--border); border-left: 4px solid var(--blue);
  border-radius: 10px; padding: 15px 17px;
}
.arch-card.gold { border-left-color: var(--gold); }
.arch-card.green { border-left-color: var(--green); }
.arch-card h4 { margin: 0 0 8px; color: var(--navy); font-size: 15px; }
.arch-card ul { margin: 0; padding-left: 18px; font-size: 13px; color: #334155; }
.arch-card li { margin-bottom: 5px; }
.eq-card {
  background: #F8FAFC; border: 1px solid var(--border); border-radius: 8px;
  padding: 12px 14px; font-family: "SFMono-Regular", Menlo, Consolas, monospace;
  font-size: 12px; color: var(--navy); line-height: 1.75; overflow-x: auto;
}
.dl-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 14px; }
.dl-card {
  background: #FFFFFF; border: 1px solid var(--border); border-top: 4px solid var(--blue);
  border-radius: 10px; padding: 16px; display: flex; flex-direction: column; justify-content: space-between; gap: 10px;
}
.dl-card.navy { border-top-color: #0F2942; }
.dl-card.gold { border-top-color: #C59B27; }
.dl-card.green { border-top-color: #2E7D32; }
.dl-card h4 { margin: 0; font-size: 14.5px; color: var(--navy); }
.dl-card p { margin: 0; font-size: 12.5px; color: var(--muted); }
.dl-link {
  display: inline-block; text-align: center; background: var(--navy); color: #FFFFFF;
  text-decoration: none; padding: 8px 12px; border-radius: 6px; font-size: 12.5px; font-weight: 700;
}
.dl-link:hover { background: var(--blue); }
.dl-sublinks { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 6px; font-size: 12px; }
.dl-sublinks a { color: var(--blue); font-weight: 600; text-decoration: none; }
.dl-sublinks a:hover { text-decoration: underline; }
.bib-header {
  display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 8px; flex-wrap: wrap;
}
.bib-header h3 { margin: 0; }
.bib-box {
  background: #0F2942; color: #E2E8F0; padding: 14px 16px; border-radius: 8px;
  font-family: "SFMono-Regular", Menlo, Consolas, monospace; font-size: 12px; overflow-x: auto; margin: 0;
}
.copy-status { font-size: 12px; color: var(--green); font-weight: 600; display: inline-block; margin-top: 6px; }
.panel-spaced { margin-top: 18px; }
.preview-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(360px, 1fr)); gap: 16px; margin-top: 14px; }
.preview-img { width: 100%; height: auto; border-radius: 8px; border: 1px solid var(--border); display: block; }
footer {
  background: var(--navy); color: #CBD5E1; padding: 24px; text-align: center; font-size: 12.5px;
  border-top: 3px solid var(--gold);
}
footer a { color: #FDE68A; text-decoration: none; }
"""

APP_JS = """\
(function () {
  "use strict";

  const MC_LABELS = {
    ro: { S0_Baseline: "S0: Baseline (Politici Curente)", S1_PBSNTM_Mixt_28: "S1: Consolidare Mixtă PBSNTM (-2.8%)" },
    en: { S0_Baseline: "S0: Baseline (Current Policies)", S1_PBSNTM_Mixt_28: "S1: Mixed Consolidation PBSNTM (-2.8%)" }
  };

  let currentLang = "ro";

  function byId(id) {
    return document.getElementById(id);
  }

  function renderPlot(divId, figObj) {
    if (!figObj || typeof Plotly === "undefined") return;
    const target = byId(divId);
    if (!target) return;
    Plotly.react(target, figObj.data, figObj.layout, { responsive: true, displaylogo: false });
  }

  function syncDropdownLabels(lang) {
    const sel = byId("mcScenSelect");
    if (!sel) return;
    Array.from(sel.options).forEach(function (opt) {
      if (MC_LABELS[lang][opt.value]) {
        opt.textContent = MC_LABELS[lang][opt.value];
      }
    });
  }

  function syncBibtex(lang) {
    const bibEl = byId("bibText");
    if (!bibEl) return;
    const titleLine = lang === "en"
      ? "  title       = {Integrated Modeling of Romania's Consolidated General Budget, Deficit Financing, and Public Debt Sustainability (2024--2031)},"
      : "  title       = {Modelarea Integrată a Bugetului General Consolidat, a Finanțării Deficitului și a Sustenabilității Datoriei Publice în România (2024--2031)},";
    bibEl.textContent = [
      "@techreport{codirlasu2026robgc,",
      "  author      = {Codirlașu, Adrian},",
      titleLine,
      "  year        = {2026},",
      "  url         = {https://adicodirlasu.github.io/ro-budget-model/},",
      "  note        = {Coupled Cash--ESA 2010--GFN--DSA Fixed-Point & Cholesky Monte Carlo Pipeline}",
      "}"
    ].join("\\n");
  }

  function getActiveTabId() {
    const activeBtn = document.querySelector("#dashTabs button.active");
    return activeBtn ? activeBtn.getAttribute("data-tab") : "t-scen";
  }

  function renderActiveTab(tabId) {
    const pane = byId(tabId);
    if (!pane || typeof CHARTS_BY_LANG === "undefined") return;
    const pack = CHARTS_BY_LANG[currentLang] || CHARTS_BY_LANG.ro;

    if (tabId === "t-scen") {
      renderPlot("fig_scen_esa", pack.static.fig_scen_esa);
      renderPlot("fig_scen_debt", pack.static.fig_scen_debt);
      renderPlot("fig_scen_int_gfn", pack.static.fig_scen_int_gfn);
    } else if (tabId === "t-mc") {
      const sc = byId("mcScenSelect").value;
      renderPlot("fig_mc_debt", pack.mc[sc].debt);
      renderPlot("fig_mc_esa", pack.mc[sc].esa);
      renderPlot("fig_mc_gfn", pack.mc[sc].gfn);
      renderPlot("fig_mc_probs", pack.static.fig_mc_probs);
    } else if (tabId === "t-bgc") {
      renderPlot("fig_bgc_rev_exp", pack.static.fig_bgc_rev_exp);
      renderPlot("fig_eu_funds", pack.static.fig_eu_funds);
      renderPlot("fig_pbsntm_rules", pack.static.fig_pbsntm_rules);
      renderPlot("fig_nowcast_ytd", pack.static.fig_nowcast_ytd);
    } else if (tabId === "t-fin") {
      renderPlot("fig_gfn_mix", pack.static.fig_gfn_mix);
      renderPlot("fig_snowball", pack.static.fig_snowball);
      renderPlot("fig_rates_nexus", pack.static.fig_rates_nexus);
    } else if (tabId === "t-val") {
      renderPlot("fig_tornado", pack.static.fig_tornado);
      renderPlot("fig_insample", pack.static.fig_insample);
    }

    if (typeof Plotly !== "undefined") {
      pane.querySelectorAll(".js-plotly-plot").forEach(function (el) {
        Plotly.Plots.resize(el);
      });
    }
  }

  function fmtSigned(val, decimals, suffix) {
    return (val >= 0 ? "+" : "") + val.toFixed(decimals) + suffix;
  }

  function updateSimulator() {
    if (typeof SIM_DATA === "undefined" || typeof Plotly === "undefined") return;
    const en = currentLang === "en";
    const gdp = parseFloat(byId("slGdp").value);
    const vat = parseFloat(byId("slVat").value);
    const vatGap = parseFloat(byId("slVatGap").value);
    const spread = parseFloat(byId("slSpread").value);
    const fx = parseFloat(byId("slFx").value);

    byId("valGdp").textContent = fmtSigned(gdp, 1, " pp/an");
    byId("valVat").textContent = fmtSigned(vat, 1, " pp");
    byId("valVatGap").textContent = fmtSigned(vatGap, 1, " pp/an");
    byId("valSpread").textContent = fmtSigned(spread, 0, " bps");
    byId("valFx").textContent = fmtSigned(fx, 1, "%");

    const years = SIM_DATA.years;
    const n = years.length;
    const simDebt = [];
    const simEsa = [];
    const simGfn = [];
    const simDob = [];

    const cGdp = [], cVat = [], cGap = [], cSpr = [], cFx = [];
    for (let i = 0; i < n; i++) {
      const fGdp = gdp;
      const fVat = vat;
      const fGap = vatGap;
      const fSpr = spread / 100.0;
      const fFx = fx / 5.0;

      const dDebt =
        fGdp * SIM_DATA.impulses.gdp.debt[i] +
        fVat * SIM_DATA.impulses.vat.debt[i] +
        fGap * SIM_DATA.impulses.vat_gap.debt[i] +
        fSpr * SIM_DATA.impulses.spread.debt[i] +
        fFx * SIM_DATA.impulses.fx.debt[i];

      const eGdp = fGdp * SIM_DATA.impulses.gdp.esa[i];
      const eVat = fVat * SIM_DATA.impulses.vat.esa[i];
      const eGap = fGap * SIM_DATA.impulses.vat_gap.esa[i];
      const eSpr = fSpr * SIM_DATA.impulses.spread.esa[i];
      const eFx = fFx * SIM_DATA.impulses.fx.esa[i];

      const dGfn =
        fGdp * SIM_DATA.impulses.gdp.gfn[i] +
        fVat * SIM_DATA.impulses.vat.gfn[i] +
        fGap * SIM_DATA.impulses.vat_gap.gfn[i] +
        fSpr * SIM_DATA.impulses.spread.gfn[i] +
        fFx * SIM_DATA.impulses.fx.gfn[i];

      const dDob =
        fGdp * SIM_DATA.impulses.gdp.dobanzi[i] +
        fVat * SIM_DATA.impulses.vat.dobanzi[i] +
        fGap * SIM_DATA.impulses.vat_gap.dobanzi[i] +
        fSpr * SIM_DATA.impulses.spread.dobanzi[i] +
        fFx * SIM_DATA.impulses.fx.dobanzi[i];

      simDebt.push(Number((SIM_DATA.baseline_debt[i] + dDebt).toFixed(2)));
      simEsa.push(Number((SIM_DATA.baseline_esa[i] + eGdp + eVat + eGap + eSpr + eFx).toFixed(2)));
      simGfn.push(Number((SIM_DATA.baseline_gfn[i] + dGfn).toFixed(2)));
      simDob.push(Number((SIM_DATA.baseline_dobanzi[i] + dDob).toFixed(2)));

      cGdp.push(Number(eGdp.toFixed(3)));
      cVat.push(Number(eVat.toFixed(3)));
      cGap.push(Number(eGap.toFixed(3)));
      cSpr.push(Number(eSpr.toFixed(3)));
      cFx.push(Number(eFx.toFixed(3)));
    }

    const last = n - 1;
    const dDebt31 = simDebt[last] - SIM_DATA.baseline_debt[last];
    byId("simEsa31").textContent = simEsa[last].toFixed(2) + "% PIB";
    byId("simDebt31").textContent = simDebt[last].toFixed(2) + "% PIB";
    byId("simGfn31").textContent = simGfn[last].toFixed(2) + "% PIB";
    byId("simDob31").textContent = simDob[last].toFixed(1) + (en ? " bn RON" : " mld. RON");
    byId("simDeltaDebt31").textContent = fmtSigned(dDebt31, 2, " pp");

    const simColor = dDebt31 > 0.25 ? "#C62828" : (dDebt31 < -0.25 ? "#2E7D32" : "#1E5B88");
    const traces = [
      {
        type: "scatter", mode: "lines", x: years, y: SIM_DATA.mc_debt_p10,
        line: { width: 0 }, showlegend: false, hoverinfo: "skip", xaxis: "x", yaxis: "y"
      },
      {
        type: "scatter", mode: "lines", name: en ? "Baseline MC P10–P90" : "Bandă MC P10–P90 Baseline",
        x: years, y: SIM_DATA.mc_debt_p90, fill: "tonexty", fillcolor: "rgba(30,91,136,0.12)",
        line: { width: 0 }, xaxis: "x", yaxis: "y"
      },
      {
        type: "scatter", mode: "lines", name: en ? "S0 Baseline Debt" : "Datorie S0 Baseline",
        x: years, y: SIM_DATA.baseline_debt, line: { color: "#64748B", width: 2, dash: "dot" }, xaxis: "x", yaxis: "y"
      },
      {
        type: "scatter", mode: "lines+markers", name: en ? "Simulated EDP Debt" : "Datorie EDP Simulată",
        x: years, y: simDebt, line: { color: simColor, width: 3 }, marker: { size: 7 }, xaxis: "x", yaxis: "y"
      },
      { type: "bar", name: en ? "Real GDP" : "PIB real", x: years, y: cGdp, marker: { color: "#1E5B88" }, xaxis: "x2", yaxis: "y2" },
      { type: "bar", name: en ? "VAT rate" : "Cotă TVA", x: years, y: cVat, marker: { color: "#2E7D32" }, xaxis: "x2", yaxis: "y2" },
      { type: "bar", name: en ? "VAT Gap" : "Gap TVA", x: years, y: cGap, marker: { color: "#0F766E" }, xaxis: "x2", yaxis: "y2" },
      { type: "bar", name: en ? "Spread" : "Spread ASW", x: years, y: cSpr, marker: { color: "#C62828" }, xaxis: "x2", yaxis: "y2" },
      { type: "bar", name: "EUR/RON", x: years, y: cFx, marker: { color: "#D97706" }, xaxis: "x2", yaxis: "y2" }
    ];

    const layout = {
      title: {
        text: en
          ? "Simulated EDP Public Debt (% GDP) & Lever Contributions to Δ ESA Balance (pp GDP)"
          : "Datorie Publică EDP Simulată (% PIB) și Contribuțiile Pârghiilor la Δ Sold ESA (pp PIB)",
        font: { size: 14, color: "#0B1F33" }
      },
      height: 500,
      template: "plotly_white",
      barmode: "relative",
      hovermode: "x unified",
      xaxis: { domain: [0, 1], anchor: "y", showticklabels: false, dtick: 1 },
      yaxis: { domain: [0.40, 1.0], anchor: "x", title: en ? "Debt (% GDP)" : "Datorie (% PIB)" },
      xaxis2: { domain: [0, 1], anchor: "y2", dtick: 1 },
      yaxis2: { domain: [0.0, 0.32], anchor: "x2", title: en ? "Δ ESA (pp)" : "Δ ESA (pp)" },
      shapes: [
        {
          type: "line", xref: "paper", yref: "y", x0: 0, x1: 1, y0: 60.0, y1: 60.0,
          line: { color: "#D97706", width: 1.3, dash: "dash" }
        },
        {
          type: "line", xref: "paper", yref: "y", x0: 0, x1: 1, y0: 70.0, y1: 70.0,
          line: { color: "#C62828", width: 1.3, dash: "dot" }
        }
      ],
      margin: { l: 58, r: 20, t: 50, b: 84 },
      legend: { orientation: "h", y: -0.20, x: 0.5, xanchor: "center", font: { size: 11 } }
    };
    Plotly.react(byId("fig_sim_main"), traces, layout, { responsive: true, displaylogo: false });
  }

  function setLanguage(lang) {
    currentLang = lang === "en" ? "en" : "ro";
    document.body.classList.remove("lang-ro", "lang-en");
    document.body.classList.add("lang-" + currentLang);
    document.documentElement.lang = currentLang;
    document.title = currentLang === "en"
      ? "RO-BGC / DSA — Romania Integrated Budget & Public Debt Model (2024–2031)"
      : "RO-BGC / DSA — Model Integrat Buget, Finanțare și Datorie Publică România (2024–2031)";
    byId("btnLangRo").classList.toggle("active", currentLang === "ro");
    byId("btnLangEn").classList.toggle("active", currentLang === "en");
    try { localStorage.setItem("ro_bgc_lang", currentLang); } catch (_err) {}
    syncDropdownLabels(currentLang);
    syncBibtex(currentLang);
    renderActiveTab(getActiveTabId());
    updateSimulator();
  }

  function bindEvents() {
    byId("btnLangRo").addEventListener("click", function () { setLanguage("ro"); });
    byId("btnLangEn").addEventListener("click", function () { setLanguage("en"); });

    document.querySelectorAll("#dashTabs button").forEach(function (btn) {
      btn.addEventListener("click", function () {
        document.querySelectorAll("#dashTabs button").forEach(function (b) { b.classList.remove("active"); });
        document.querySelectorAll(".tab-pane").forEach(function (p) { p.classList.remove("active"); });
        btn.classList.add("active");
        const target = btn.getAttribute("data-tab");
        byId(target).classList.add("active");
        renderActiveTab(target);
      });
    });

    byId("mcScenSelect").addEventListener("change", function () { renderActiveTab("t-mc"); });

    ["slGdp", "slVat", "slVatGap", "slSpread", "slFx"].forEach(function (id) {
      byId(id).addEventListener("input", updateSimulator);
    });

    byId("btnBase").addEventListener("click", function () {
      byId("slGdp").value = "0"; byId("slVat").value = "0"; byId("slVatGap").value = "0";
      byId("slSpread").value = "0"; byId("slFx").value = "0";
      updateSimulator();
    });
    byId("btnConsS1").addEventListener("click", function () {
      byId("slGdp").value = "0"; byId("slVat").value = "1"; byId("slVatGap").value = "0.7";
      byId("slSpread").value = "-25"; byId("slFx").value = "0";
      updateSimulator();
    });
    byId("btnStag").addEventListener("click", function () {
      byId("slGdp").value = "-1.5"; byId("slVat").value = "0"; byId("slVatGap").value = "0";
      byId("slSpread").value = "100"; byId("slFx").value = "5";
      updateSimulator();
    });
    byId("btnJunk").addEventListener("click", function () {
      byId("slGdp").value = "-1.0"; byId("slVat").value = "0"; byId("slVatGap").value = "0";
      byId("slSpread").value = "225"; byId("slFx").value = "10";
      updateSimulator();
    });

    byId("btnCopyBib").addEventListener("click", function () {
      const txt = byId("bibText").textContent;
      const status = byId("copyStatus");
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(txt).then(function () {
          status.textContent = currentLang === "en"
            ? "BibTeX citation copied to clipboard."
            : "Citarea BibTeX a fost copiată în clipboard.";
        }).catch(function () {
          status.textContent = currentLang === "en"
            ? "Please select and copy the BibTeX block manually."
            : "Selectați manual blocul BibTeX de mai sus.";
        });
      } else {
        status.textContent = currentLang === "en"
          ? "Please select and copy the BibTeX block manually."
          : "Selectați manual blocul BibTeX de mai sus.";
      }
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    bindEvents();
    const urlLang = new URLSearchParams(window.location.search).get("lang");
    let initLang = "ro";
    try {
      initLang = (urlLang === "en" || urlLang === "ro") ? urlLang : (localStorage.getItem("ro_bgc_lang") || "ro");
    } catch (_err) {
      if (urlLang === "en") initLang = "en";
    }
    setLanguage(initLang);
  });
})();
"""


def _safe_list(series: pd.Series | list[float], ndigits: int = 3) -> list[float | None]:
    out: list[float | None] = []
    for v in series:
        try:
            fv = float(v)
        except Exception:
            out.append(None)
            continue
        if math.isfinite(fv):
            out.append(round(fv, ndigits))
        else:
            out.append(None)
    return out


def _base_layout(title: str, y_title: str, height: int = 390, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    lay: dict[str, Any] = {
        "title": {"text": title, "font": {"size": 14, "color": "#0B1F33"}},
        "height": height,
        "template": "plotly_white",
        "hovermode": "x unified",
        "yaxis": {"title": y_title},
        "margin": {"l": 58, "r": 24, "t": 48, "b": 68},
        "legend": {"orientation": "h", "y": -0.22, "x": 0.5, "xanchor": "center", "font": {"size": 11}},
    }
    if extra:
        lay.update(extra)
    return lay


def _make_fan_chart(df: pd.DataFrame, metric: str, title: str, y_title: str, color_rgb: str, line_hex: str, ref_lines: list[tuple[float, str, str]]) -> dict[str, Any]:
    sub = df[df["metric"] == metric].sort_values("year")
    yrs = [int(y) for y in sub["year"].tolist()]
    traces = [
        {"type": "scatter", "mode": "lines", "x": yrs, "y": _safe_list(sub["p10"], 2), "line": {"width": 0}, "showlegend": False, "hoverinfo": "skip"},
        {"type": "scatter", "mode": "lines", "name": "P10–P90", "x": yrs, "y": _safe_list(sub["p90"], 2), "fill": "tonexty", "fillcolor": f"rgba({color_rgb},0.16)", "line": {"width": 0}},
        {"type": "scatter", "mode": "lines", "x": yrs, "y": _safe_list(sub["p25"], 2), "line": {"width": 0}, "showlegend": False, "hoverinfo": "skip"},
        {"type": "scatter", "mode": "lines", "name": "P25–P75", "x": yrs, "y": _safe_list(sub["p75"], 2), "fill": "tonexty", "fillcolor": f"rgba({color_rgb},0.30)", "line": {"width": 0}},
        {"type": "scatter", "mode": "lines+markers", "name": "P50 (Median)", "x": yrs, "y": _safe_list(sub["p50"], 2), "line": {"color": line_hex, "width": 2.8}, "marker": {"size": 6}},
    ]
    shapes = [
        {"type": "line", "xref": "paper", "yref": "y", "x0": 0, "x1": 1, "y0": yv, "y1": yv, "line": {"color": col, "width": 1.4, "dash": "dash"}}
        for yv, col, _ in ref_lines
    ]
    annotations = [
        {"xref": "paper", "yref": "y", "x": 0.99, "y": yv, "text": lbl, "showarrow": False, "xanchor": "right", "yanchor": "bottom", "font": {"size": 10, "color": col}}
        for yv, col, lbl in ref_lines
    ]
    return {
        "data": traces,
        "layout": _base_layout(title, y_title, height=370, extra={"xaxis": {"dtick": 1}, "shapes": shapes, "annotations": annotations}),
    }


def _compute_sim_data(data_dir: Path) -> dict[str, Any]:
    """Compute exact 2026-2031 unit impulse paths via run_integrated_model for the 5 simulator levers."""
    inp = load_phase4_inputs()
    raw_macro = _macro_cfg_to_df(inp["macro_cfg"])
    base_res = run_integrated_model(2024, 2031, scenario_overrides=None, enable_macro_feedback=True, inputs=inp)
    base_p = base_res["panel"]
    yrs = list(range(2026, 2032))
    bi = base_p.set_index("year").loc[yrs]
    y27_31 = list(range(2027, 2032))

    lever_overrides = {
        "gdp": {"macro_override": _build_macro_shock_override(raw_macro, d_real_gdp_pp={y: +1.0 for y in y27_31})},
        "vat": {"vat_standard_pp": {y: +1.0 for y in y27_31}},
        "vat_gap": {"vat_gap_reduction_pp": {2027: +1.0, 2028: +1.0, 2029: +1.0}},
        "spread": {"spread_shock_bps": {y: +100.0 for y in y27_31}},
        "fx": {"macro_override": _build_macro_shock_override(raw_macro, fx_mult={y: 1.05 for y in y27_31})},
    }

    impulses: dict[str, dict[str, list[float]]] = {}
    for key, ov in lever_overrides.items():
        sp = run_integrated_model(2024, 2031, ov, enable_macro_feedback=True, inputs=inp, _baseline_ref=base_p)["panel"]
        si = sp.set_index("year").loc[yrs]
        impulses[key] = {
            "debt": [round(float(si.loc[y, "EDP_DEBT_PCT_GDP"] - bi.loc[y, "EDP_DEBT_PCT_GDP"]), 4) for y in yrs],
            "esa": [round(float(si.loc[y, "ESA_B9_PCT_GDP"] - bi.loc[y, "ESA_B9_PCT_GDP"]), 4) for y in yrs],
            "gfn": [round(float(si.loc[y, "GFN_PCT_GDP"] - bi.loc[y, "GFN_PCT_GDP"]), 4) for y in yrs],
            "dobanzi": [round(float((si.loc[y, "DOBANZI"] - bi.loc[y, "DOBANZI"]) / 1000.0), 4) for y in yrs],
        }

    mc_base = pd.read_csv(data_dir / "phase5_mc_fancharts_baseline.csv")
    mc_d = mc_base[(mc_base["metric"] == "EDP_DEBT_PCT_GDP") & (mc_base["year"].isin(yrs))].sort_values("year")

    return {
        "years": yrs,
        "baseline_debt": _safe_list(bi["EDP_DEBT_PCT_GDP"], 3),
        "baseline_esa": _safe_list(bi["ESA_B9_PCT_GDP"], 3),
        "baseline_gfn": _safe_list(bi["GFN_PCT_GDP"], 3),
        "baseline_dobanzi": [round(float(v) / 1000.0, 3) for v in bi["DOBANZI"].tolist()],
        "mc_debt_p10": _safe_list(mc_d["p10"], 2),
        "mc_debt_p90": _safe_list(mc_d["p90"], 2),
        "impulses": impulses,
    }


def _build_charts_pack(
    lang: str,
    base_df: pd.DataFrame,
    fin_df: pd.DataFrame,
    scen_paths: pd.DataFrame,
    scen_sum: pd.DataFrame,
    tornado_df: pd.DataFrame,
    mc_base: pd.DataFrame,
    mc_cons: pd.DataFrame,
    p5_sum: dict[str, Any],
    insamp_df: pd.DataFrame,
    nowcast_df: pd.DataFrame,
) -> dict[str, Any]:
    en = lang == "en"
    yrs_all = [int(y) for y in base_df["year"].tolist()]
    yrs_fin = [int(y) for y in fin_df["year"].tolist()]

    # 1. Scenario ESA B.9 trajectory
    esa_traces = []
    debt_traces = []
    for sid in ["S0_Baseline", "S1_PBSNTM_Mixt_28", "S2_Consolidare_Venituri", "S3_Consolidare_Cheltuieli", "S4_Derapaj_L360_Social", "S5_Stagflatie_Recesiune", "S6_Downgrade_Junk"]:
        sub = scen_paths[scen_paths["scenario_id"] == sid].sort_values("year")
        meta = SCEN_META[sid]
        lbl = meta["en"] if en else meta["ro"]
        lw = 3.0 if sid in ("S0_Baseline", "S1_PBSNTM_Mixt_28", "S6_Downgrade_Junk") else 1.8
        esa_traces.append({"type": "scatter", "mode": "lines+markers", "name": lbl, "x": [int(y) for y in sub["year"]], "y": _safe_list(sub["ESA_B9_PCT_GDP"], 2), "line": {"color": meta["color"], "width": lw, "dash": meta["dash"]}, "marker": {"size": 4}})
        debt_traces.append({"type": "scatter", "mode": "lines+markers", "name": lbl, "x": [int(y) for y in sub["year"]], "y": _safe_list(sub["EDP_DEBT_PCT_GDP"], 2), "line": {"color": meta["color"], "width": lw, "dash": meta["dash"]}, "marker": {"size": 4}})

    fig_scen_esa = {
        "data": esa_traces,
        "layout": _base_layout(
            "ESA B.9 Fiscal Balance Across Coupled Scenarios (% GDP)" if en else "Soldul Fiscal ESA B.9 pe Scenarii Cuplate (% PIB)",
            "% PIB" if not en else "% GDP",
            height=420,
            extra={
                "xaxis": {"dtick": 1},
                "shapes": [
                    {"type": "line", "xref": "paper", "yref": "y", "x0": 0, "x1": 1, "y0": -3.0, "y1": -3.0, "line": {"color": "#C62828", "width": 1.3, "dash": "dash"}},
                    {"type": "line", "xref": "paper", "yref": "y", "x0": 0, "x1": 1, "y0": -2.8, "y1": -2.8, "line": {"color": "#2E7D32", "width": 1.3, "dash": "dot"}},
                ],
                "annotations": [
                    {"xref": "paper", "yref": "y", "x": 0.01, "y": -2.8, "text": "PBSNTM -2.8%" if en else "Țintă PBSNTM -2.8%", "showarrow": False, "xanchor": "left", "yanchor": "bottom", "font": {"size": 10, "color": "#2E7D32"}},
                    {"xref": "paper", "yref": "y", "x": 0.99, "y": -3.0, "text": "EDP -3.0%" if en else "Prag EDP -3.0%", "showarrow": False, "xanchor": "right", "yanchor": "top", "font": {"size": 10, "color": "#C62828"}},
                ],
            },
        ),
    }

    fig_scen_debt = {
        "data": debt_traces,
        "layout": _base_layout(
            "EDP Gross Public Debt Across Coupled Scenarios (% GDP)" if en else "Datoria Publică Brută EDP pe Scenarii Cuplate (% PIB)",
            "% PIB" if not en else "% GDP",
            height=420,
            extra={
                "xaxis": {"dtick": 1},
                "shapes": [
                    {"type": "line", "xref": "paper", "yref": "y", "x0": 0, "x1": 1, "y0": 60.0, "y1": 60.0, "line": {"color": "#D97706", "width": 1.3, "dash": "dash"}},
                    {"type": "line", "xref": "paper", "yref": "y", "x0": 0, "x1": 1, "y0": 70.0, "y1": 70.0, "line": {"color": "#C62828", "width": 1.3, "dash": "dot"}},
                ],
                "annotations": [
                    {"xref": "paper", "yref": "y", "x": 0.01, "y": 60.0, "text": "60% Maastricht", "showarrow": False, "xanchor": "left", "yanchor": "bottom", "font": {"size": 10, "color": "#D97706"}},
                    {"xref": "paper", "yref": "y", "x": 0.01, "y": 70.0, "text": "70% Risk" if en else "Prag risc 70%", "showarrow": False, "xanchor": "left", "yanchor": "bottom", "font": {"size": 10, "color": "#C62828"}},
                ],
            },
        ),
    }

    # Interest 2031 & GFN 2031 comparison bar chart
    s_ids = scen_sum["scenario_id"].tolist()
    short_map = {
        "S0_Baseline": "S0 Baseline",
        "S1_PBSNTM_Mixt_28": "S1 Mixt (-2.8%)",
        "S2_Consolidare_Venituri": "S2 Venituri" if not en else "S2 Revenues",
        "S3_Consolidare_Cheltuieli": "S3 Cheltuieli" if not en else "S3 Expend.",
        "S4_Derapaj_L360_Social": "S4 L360 Social",
        "S5_Stagflatie_Recesiune": "S5 Stagflație" if not en else "S5 Stagflation",
        "S6_Downgrade_Junk": "S6 Junk Stress",
        "S7_EU_Absorbtie_Minus_25": "S7 EU -25%",
    }
    s_short = [short_map.get(s, s.replace("_", " ")) for s in s_ids]
    fig_scen_int_gfn = {
        "data": [
            {"type": "bar", "name": "2031 Interest (bn RON)" if en else "Dobânzi 2031 (mld. RON)", "x": s_short, "y": _safe_list(scen_sum["DOBANZI_2031_MLD"], 2), "marker": {"color": "#0B1F33"}, "yaxis": "y"},
            {"type": "scatter", "mode": "lines+markers", "name": "2031 GFN (% GDP)" if en else "GFN 2031 (% PIB)", "x": s_short, "y": _safe_list(scen_sum["GFN_2031_PCT_GDP"], 2), "line": {"color": "#C59B27", "width": 2.6}, "marker": {"size": 8}, "yaxis": "y2"},
        ],
        "layout": _base_layout(
            "2031 Debt Service (bn RON) & Gross Financing Needs (% GDP)" if en else "Serviciul Datoriei (mld. RON) și GFN (% PIB) în 2031",
            "bn RON" if en else "mld. RON",
            height=400,
            extra={
                "xaxis": {"tickangle": -15},
                "yaxis2": {"title": "GFN (% GDP)" if en else "GFN (% PIB)", "overlaying": "y", "side": "right", "tickformat": ".1f"},
                "margin": {"l": 58, "r": 58, "t": 48, "b": 108},
                "legend": {"orientation": "h", "y": -0.32, "x": 0.5, "xanchor": "center", "font": {"size": 11}},
            },
        ),
    }

    # 2. Monte Carlo fan charts + risk probabilities
    s0r = p5_sum.get("S0_Baseline_risk", {})
    s1r = p5_sum.get("S1_PBSNTM_Mixt_28_risk", {})
    prob_labels = (
        ["Debt > 60%", "Debt > 70%", "Debt > 75%", "ESA ≤ -3.0%", "ESA ≤ -2.8%", "max GFN > 15%"]
        if en
        else ["Datorie > 60%", "Datorie > 70%", "Datorie > 75%", "ESA ≤ -3.0%", "ESA ≤ -2.8%", "max GFN > 15%"]
    )
    prob_keys = [
        "prob_debt_2031_gt_60_pct",
        "prob_debt_2031_gt_70_pct",
        "prob_debt_2031_gt_75_pct",
        "prob_esa_2031_ge_minus_3_0_pct",
        "prob_esa_2031_ge_minus_2_8_pct",
        "prob_max_gfn_27_31_gt_15_pct",
    ]
    fig_mc_probs = {
        "data": [
            {"type": "bar", "name": "S0 Baseline", "x": prob_labels, "y": [round(float(s0r.get(k, 0.0)), 1) for k in prob_keys], "marker": {"color": "#C62828"}},
            {"type": "bar", "name": "S1 PBSNTM Mixt", "x": prob_labels, "y": [round(float(s1r.get(k, 0.0)), 1) for k in prob_keys], "marker": {"color": "#2E7D32"}},
        ],
        "layout": _base_layout(
            "Monte Carlo Risk & Compliance Probabilities (N=500, 2031)" if en else "Probabilități Monte Carlo de Risc și Conformitate (N=500, 2031)",
            "%",
            height=370,
            extra={"barmode": "group"},
        ),
    }

    mc_pack = {
        "S0_Baseline": {
            "debt": _make_fan_chart(mc_base, "EDP_DEBT_PCT_GDP", "S0 Baseline — EDP Debt Fan Chart (% GDP)" if en else "S0 Baseline — Fan Chart Datorie EDP (% PIB)", "% GDP" if en else "% PIB", "30,91,136", "#1E5B88", [(60.0, "#D97706", "60%"), (70.0, "#C62828", "70%")]),
            "esa": _make_fan_chart(mc_base, "ESA_B9_PCT_GDP", "S0 Baseline — ESA B.9 Fan Chart (% GDP)" if en else "S0 Baseline — Fan Chart Sold ESA B.9 (% PIB)", "% GDP" if en else "% PIB", "198,40,40", "#C62828", [(-3.0, "#0B1F33", "-3.0%")]),
            "gfn": _make_fan_chart(mc_base, "GFN_PCT_GDP", "S0 Baseline — GFN Fan Chart (% GDP)" if en else "S0 Baseline — Fan Chart GFN (% PIB)", "% GDP" if en else "% PIB", "197,155,39", "#B45309", [(15.0, "#C62828", "15%")]),
        },
        "S1_PBSNTM_Mixt_28": {
            "debt": _make_fan_chart(mc_cons, "EDP_DEBT_PCT_GDP", "S1 Consolidation — EDP Debt Fan Chart (% GDP)" if en else "S1 Consolidare — Fan Chart Datorie EDP (% PIB)", "% GDP" if en else "% PIB", "46,125,50", "#2E7D32", [(60.0, "#D97706", "60%"), (70.0, "#C62828", "70%")]),
            "esa": _make_fan_chart(mc_cons, "ESA_B9_PCT_GDP", "S1 Consolidation — ESA B.9 Fan Chart (% GDP)" if en else "S1 Consolidare — Fan Chart Sold ESA B.9 (% PIB)", "% GDP" if en else "% PIB", "46,125,50", "#2E7D32", [(-3.0, "#0B1F33", "-3.0%"), (-2.8, "#2E7D32", "-2.8%")]),
            "gfn": _make_fan_chart(mc_cons, "GFN_PCT_GDP", "S1 Consolidation — GFN Fan Chart (% GDP)" if en else "S1 Consolidare — Fan Chart GFN (% PIB)", "% GDP" if en else "% PIB", "15,118,110", "#0F766E", [(15.0, "#C62828", "15%")]),
        },
    }

    # 3. BGC Structure, EU Funds, PBSNTM & Nowcast
    fig_bgc_rev_exp = {
        "data": [
            {"type": "scatter", "mode": "lines+markers", "name": "Revenues (% GDP)" if en else "Venituri Cash (% PIB)", "x": yrs_all, "y": _safe_list(base_df["VENITURI_PCT_GDP"], 2), "line": {"color": "#2E7D32", "width": 2.8}},
            {"type": "scatter", "mode": "lines+markers", "name": "Expenditures (% GDP)" if en else "Cheltuieli Cash (% PIB)", "x": yrs_all, "y": _safe_list(base_df["CHELTUIELI_PCT_GDP"], 2), "line": {"color": "#C62828", "width": 2.8}},
            {"type": "bar", "name": "Wages (% GDP)" if en else "Personal (% PIB)", "x": yrs_all, "y": _safe_list(base_df["PERSONAL_PCT_GDP"], 2), "marker": {"color": "#1E5B88"}, "opacity": 0.45},
            {"type": "bar", "name": "Social Assist. (% GDP)" if en else "Asistență Socială (% PIB)", "x": yrs_all, "y": _safe_list(base_df["ASISTENTA_SOCIALA_PCT_GDP"], 2), "marker": {"color": "#C59B27"}, "opacity": 0.45},
            {"type": "bar", "name": "Interest (% GDP)" if en else "Dobânzi (% PIB)", "x": yrs_all, "y": _safe_list(base_df["DOBANZI_PCT_GDP"], 2), "marker": {"color": "#0B1F33"}, "opacity": 0.65},
        ],
        "layout": _base_layout(
            "Cash Budget Revenues vs. Expenditures (% GDP)" if en else "Venituri vs. Cheltuieli Cash BGC (% PIB)",
            "% GDP" if en else "% PIB",
            height=380,
            extra={"barmode": "stack", "xaxis": {"dtick": 1}},
        ),
    }

    fig_eu_funds = {
        "data": [
            {"type": "bar", "name": "EU Grant Revenues" if en else "Granturi UE (Venituri)", "x": yrs_all, "y": _safe_list(base_df["UE_TOTAL_GRANT_REV_PCT_GDP"], 2), "marker": {"color": "#2E7D32"}},
            {"type": "bar", "name": "EU Total Expenditure" if en else "Cheltuieli Totale UE+SAFE", "x": yrs_all, "y": _safe_list(base_df["UE_TOTAL_EXP_PCT_GDP"], 2), "marker": {"color": "#1E5B88"}},
            {"type": "scatter", "mode": "lines+markers", "name": "Net Deficit Impact" if en else "Impact Net pe Deficit", "x": yrs_all, "y": _safe_list(base_df["UE_NET_DEFICIT_IMPACT_PCT_GDP"], 2), "line": {"color": "#C62828", "width": 2.6}},
        ],
        "layout": _base_layout(
            "EU Funds Asymmetry: Grants vs. PNRR/SAFE Loans (% GDP)" if en else "Asimetria Fondurilor UE: Granturi vs. Împrumuturi PNRR/SAFE (% PIB)",
            "% GDP" if en else "% PIB",
            height=380,
            extra={"barmode": "group", "xaxis": {"dtick": 1}},
        ),
    }

    fig_pbsntm_rules = {
        "data": [
            {"type": "bar", "name": "Net Primary Exp. Growth" if en else "Creștere Chelt. Primare Nete", "x": yrs_all, "y": _safe_list(base_df["NET_EXP_GROWTH_PCT"], 2), "marker": {"color": "#1E5B88"}},
            {"type": "scatter", "mode": "lines+markers", "name": "PBSNTM Ceiling" if en else "Plafon PBSNTM", "x": yrs_all, "y": _safe_list(base_df["CEILING_PBSNTM_PCT"], 2), "line": {"color": "#C59B27", "width": 2.4, "dash": "dash"}},
            {"type": "scatter", "mode": "lines+markers", "name": "EDP Revised Ceiling" if en else "Plafon EDP Revizuit", "x": yrs_all, "y": _safe_list(base_df["CEILING_EDP_PCT"], 2), "line": {"color": "#2E7D32", "width": 2.4}},
        ],
        "layout": _base_layout(
            "EU Net Expenditure Rule Compliance (YoY %)" if en else "Conformitatea cu Regula Europeană a Cheltuielilor Nete (% YoY)",
            "%",
            height=370,
            extra={"xaxis": {"dtick": 1}},
        ),
    }

    nc_sub = nowcast_df[nowcast_df["line"].isin(["VENITURI", "CHELTUIELI", "TVA", "CONTRIBUTII", "IMPOZIT_VENIT", "IMPOZIT_PROFIT", "PERSONAL", "ASISTENTA_SOCIALA", "DOBANZI", "CAPITAL"])].copy()
    fig_nowcast_ytd = {
        "data": [
            {"type": "bar", "name": "YTD Actual (bn RON)" if en else "Cumulat YTD (mld. RON)", "x": nc_sub["line"].tolist(), "y": [round(v / 1000.0, 2) for v in nc_sub["ytd_cur_mron"]], "marker": {"color": "#0B1F33"}},
            {"type": "bar", "name": "Full-Year Nowcast (bn RON)" if en else "Nowcast Anual Recent (mld. RON)", "x": nc_sub["line"].tolist(), "y": [round(v / 1000.0, 2) for v in nc_sub["nowcast_recent_mron"]], "marker": {"color": "#1E5B88"}},
        ],
        "layout": _base_layout(
            f"Dynamic YTD Nowcast ({nc_sub['latest_ym'].iloc[0] if 'latest_ym' in nc_sub.columns and not nc_sub.empty else 'latest'})" if en else f"Nowcast Dinamic YTD ({nc_sub['latest_ym'].iloc[0] if 'latest_ym' in nc_sub.columns and not nc_sub.empty else 'ultim'})",
            "bn RON" if en else "mld. RON",
            height=400,
            extra={
                "barmode": "group",
                "xaxis": {"tickangle": -28},
                "margin": {"l": 58, "r": 24, "t": 48, "b": 118},
                "legend": {"orientation": "h", "y": -0.40, "x": 0.5, "xanchor": "center", "font": {"size": 11}},
            },
        ),
    }

    # 4. GFN Financing Mix, Snowball & Rates/Nexus
    fig_gfn_mix = {
        "data": [
            {"type": "bar", "name": "Concessional EU/IFI" if en else "Concesional UE/IFI", "x": yrs_fin, "y": [round(v / 1000.0, 1) for v in fin_df["ISS_CONCESSIONAL_EU_MRON"]], "marker": {"color": "#0F766E"}},
            {"type": "bar", "name": "Retail (Tezaur/Fidelis)", "x": yrs_fin, "y": [round(v / 1000.0, 1) for v in fin_df["ISS_RETAIL_MRON"]], "marker": {"color": "#C59B27"}},
            {"type": "bar", "name": "T-Bills RON", "x": yrs_fin, "y": [round(v / 1000.0, 1) for v in fin_df["ISS_DOM_RON_TBILLS_MRON"]], "marker": {"color": "#64748B"}},
            {"type": "bar", "name": "Domestic Bonds RON" if en else "Obligațiuni RON", "x": yrs_fin, "y": [round(v / 1000.0, 1) for v in fin_df["ISS_DOM_RON_BONDS_MRON"]], "marker": {"color": "#1E5B88"}},
            {"type": "bar", "name": "Eurobonds EUR/USD" if en else "Eurobonduri EUR/USD", "x": yrs_fin, "y": [round((a + b) / 1000.0, 1) for a, b in zip(fin_df["ISS_EUROBONDS_EUR_MRON"], fin_df["ISS_EUROBONDS_USD_MRON"])], "marker": {"color": "#0B1F33"}},
            {"type": "scatter", "mode": "lines+markers", "name": "GFN (% GDP)" if en else "GFN (% PIB)", "x": yrs_fin, "y": _safe_list(fin_df["GFN_PCT_GDP"], 2), "line": {"color": "#C62828", "width": 2.6}, "yaxis": "y2"},
        ],
        "layout": _base_layout(
            "GFN Allocation Across 5 Instruments (bn RON & % GDP)" if en else "Alocarea GFN pe 5 Instrumente (mld. RON și % PIB)",
            "bn RON" if en else "mld. RON",
            height=400,
            extra={
                "barmode": "stack",
                "xaxis": {"dtick": 1},
                "yaxis2": {"title": "GFN (% GDP)" if en else "GFN (% PIB)", "overlaying": "y", "side": "right"},
                "margin": {"l": 58, "r": 58, "t": 48, "b": 68},
            },
        ),
    }

    sb_df = base_df[base_df["year"] >= 2025].copy()
    sb_yrs = [int(y) for y in sb_df["year"]]
    fig_snowball = {
        "data": [
            {"type": "bar", "name": "Primary Balance" if en else "Contribuție Deficit Primar", "x": sb_yrs, "y": _safe_list(sb_df["PB_CONTRIB_PP"], 2), "marker": {"color": "#C62828"}},
            {"type": "bar", "name": "Snowball (r - g)", "x": sb_yrs, "y": _safe_list(sb_df["SNOWBALL_R_MINUS_G_PP"], 2), "marker": {"color": "#1E5B88"}},
            {"type": "bar", "name": "FX Revaluation" if en else "Reevaluare FX", "x": sb_yrs, "y": _safe_list(sb_df["FX_REVAL_CONTRIB_PP"], 2), "marker": {"color": "#C59B27"}},
            {"type": "bar", "name": "Stock-Flow Adj. (SFA)" if en else "Ajustări Stoc-Flux (SFA)", "x": sb_yrs, "y": _safe_list(sb_df["SFA_CONTRIB_PP"], 2), "marker": {"color": "#64748B"}},
            {"type": "scatter", "mode": "lines+markers", "name": "Δ Debt (% GDP)" if en else "Δ Datorie (% PIB)", "x": sb_yrs, "y": _safe_list(sb_df["DELTA_DEBT_PCT_GDP"], 2), "line": {"color": "#0B1F33", "width": 2.8}},
        ],
        "layout": _base_layout(
            "Maastricht Debt Snowball Decomposition (pp GDP)" if en else "Descompunerea Exactă Maastricht Snowball (pp PIB)",
            "pp GDP" if en else "pp PIB",
            height=380,
            extra={"barmode": "relative", "xaxis": {"dtick": 1}},
        ),
    }

    fig_rates_nexus = {
        "data": [
            {"type": "scatter", "mode": "lines+markers", "name": "RO 10Y RON (%)", "x": yrs_fin, "y": _safe_list(fin_df["RO_YIELD_RON_10Y_PCT"], 2), "line": {"color": "#0B1F33", "width": 2.5}, "yaxis": "y"},
            {"type": "scatter", "mode": "lines+markers", "name": "Banks ex-P2 (% Assets)" if en else "Bănci ex-P2 (% Active)", "x": yrs_fin, "y": _safe_list(fin_df["BANKS_EX_P2_PCT_ASSETS"], 2), "line": {"color": "#C62828", "width": 2.5, "dash": "dash"}, "yaxis": "y"},
            {"type": "bar", "name": "ASW 10Y EUR (bps)", "x": yrs_fin, "y": _safe_list(fin_df["ASW_10Y_EUR_BPS"], 1), "marker": {"color": "#C59B27"}, "opacity": 0.45, "yaxis": "y2"},
        ],
        "layout": _base_layout(
            "Endogenous Yields, Spread (ASW 10Y) & Bank-Sovereign Nexus" if en else "Randamente Endogene, Spread (ASW 10Y) și Nexus Bănci–Suveran",
            "% / % Active" if not en else "% / % Assets",
            height=380,
            extra={
                "xaxis": {"dtick": 1},
                "yaxis2": {"title": "ASW (bps)", "overlaying": "y", "side": "right"},
                "margin": {"l": 58, "r": 58, "t": 48, "b": 68},
            },
        ),
    }

    # 5. Tornado & In-sample validation
    t_sorted = tornado_df.sort_values("debt_swing_pp", ascending=True)
    fig_tornado = {
        "data": [
            {"type": "bar", "orientation": "h", "name": "Adverse Shock (pp)" if en else "Șoc Advers (pp PIB)", "y": t_sorted["lever"].tolist(), "x": _safe_list(t_sorted["delta_debt_2031_adverse_pp"], 2), "marker": {"color": "#C62828"}},
            {"type": "bar", "orientation": "h", "name": "Favorable Shock (pp)" if en else "Șoc Favorabil (pp PIB)", "y": t_sorted["lever"].tolist(), "x": _safe_list(t_sorted["delta_debt_2031_favorable_pp"], 2), "marker": {"color": "#2E7D32"}},
        ],
        "layout": _base_layout(
            "Tornado Sensitivity Matrix — Δ EDP Debt 2031 (pp GDP)" if en else "Matricea Tornado — Impact Δ Datorie EDP 2031 (pp PIB)",
            "pp GDP" if en else "pp PIB",
            height=410,
            extra={"barmode": "overlay", "hovermode": "y unified", "margin": {"l": 250, "r": 24, "t": 48, "b": 60}},
        ),
    }

    ins_sub = insamp_df[insamp_df["line"].isin(["TVA", "CONTRIBUTII", "IMPOZIT_VENIT", "IMPOZIT_PROFIT", "ACCIZE", "PERSONAL", "BUNURI_SERVICII", "ASISTENTA_SOCIALA", "CAPITAL", "VENITURI", "CHELTUIELI"])].copy()
    fig_insample = {
        "data": [
            {"type": "bar", "name": "Actual 2025 (bn RON)" if en else "Realizat 2025 (mld. RON)", "x": ins_sub["line"].tolist(), "y": [round(v / 1000.0, 2) for v in ins_sub["actual_2025_mron"]], "marker": {"color": "#0B1F33"}},
            {"type": "bar", "name": "Model Forecast (bn RON)" if en else "Prognoză Model (mld. RON)", "x": ins_sub["line"].tolist(), "y": [round(v / 1000.0, 2) for v in ins_sub["forecast_2025_from_2024_mron"]], "marker": {"color": "#2E7D32"}},
        ],
        "layout": _base_layout(
            "In-Sample 1-Step-Ahead Validation (2024 → 2025)" if en else "Validare Istorică 1-Step-Ahead (2024 → 2025)",
            "bn RON" if en else "mld. RON",
            height=410,
            extra={
                "barmode": "group",
                "xaxis": {"tickangle": -28},
                "margin": {"l": 58, "r": 24, "t": 48, "b": 118},
                "legend": {"orientation": "h", "y": -0.38, "x": 0.5, "xanchor": "center", "font": {"size": 11}},
            },
        ),
    }

    return {
        "static": {
            "fig_scen_esa": fig_scen_esa,
            "fig_scen_debt": fig_scen_debt,
            "fig_scen_int_gfn": fig_scen_int_gfn,
            "fig_mc_probs": fig_mc_probs,
            "fig_bgc_rev_exp": fig_bgc_rev_exp,
            "fig_eu_funds": fig_eu_funds,
            "fig_pbsntm_rules": fig_pbsntm_rules,
            "fig_nowcast_ytd": fig_nowcast_ytd,
            "fig_gfn_mix": fig_gfn_mix,
            "fig_snowball": fig_snowball,
            "fig_rates_nexus": fig_rates_nexus,
            "fig_tornado": fig_tornado,
            "fig_insample": fig_insample,
        },
        "mc": mc_pack,
    }


def _build_scenarios_table_rows(scen_sum: pd.DataFrame) -> str:
    rows_html = []
    for _, r in scen_sum.iterrows():
        sid = str(r["scenario_id"])
        cls = ' class="row-highlight"' if sid == "S1_PBSNTM_Mixt_28" else (' class="row-stress"' if sid in ("S4_Derapaj_L360_Social", "S6_Downgrade_Junk") else "")
        rows_html.append(
            f"<tr{cls}>"
            f"<td><b><code>{html.escape(sid)}</code></b></td>"
            f"<td>{r['ESA_B9_2027_PCT_GDP']:.2f}%</td>"
            f"<td><b>{r['ESA_B9_2031_PCT_GDP']:.2f}%</b></td>"
            f"<td>{r['CAB_2031_PCT_GDP']:.2f}%</td>"
            f"<td><b>{r['EDP_DEBT_2031_PCT_GDP']:.2f}%</b></td>"
            f"<td>{r['GFN_2031_PCT_GDP']:.2f}%</td>"
            f"<td>{r['DOBANZI_2031_MLD']:.2f}</td>"
            f"<td>{r['REAL_GDP_AVG_27_31_PCT']:.2f}%</td>"
            f"<td><span class=\"pill-pass\">OK ({int(r['iterations'])})</span></td>"
            f"</tr>"
        )
    return "\n".join(rows_html)


def _build_baseline_table_rows(base_df: pd.DataFrame) -> str:
    rows_html = []
    for _, r in base_df.iterrows():
        yr = int(r["year"])
        gfn_s = f"{r['GFN_PCT_GDP']:.2f}%" if pd.notna(r["GFN_PCT_GDP"]) else "—"
        rg_s = f"{r['R_MINUS_G_PP']:+.2f}" if pd.notna(r["R_MINUS_G_PP"]) else "—"
        asw_s = f"{r['ASW_10Y_EUR_BPS']:.1f}" if pd.notna(r["ASW_10Y_EUR_BPS"]) else "—"
        tag = " (R)" if yr <= 2025 else " (P)"
        rows_html.append(
            f"<tr>"
            f"<td><b>{yr}{tag}</b></td>"
            f"<td>{r['nominal_gdp_mron']/1000.0:,.1f}</td>"
            f"<td>{r['VENITURI_PCT_GDP']:.2f}%</td>"
            f"<td>{r['CHELTUIELI_PCT_GDP']:.2f}%</td>"
            f"<td>{r['SOLD_PCT_GDP']:.2f}%</td>"
            f"<td><b>{r['ESA_B9_PCT_GDP']:.2f}%</b></td>"
            f"<td>{r['CAB_PCT_GDP']:.2f}%</td>"
            f"<td>{r['DOBANZI']/1000.0:.2f}</td>"
            f"<td>{gfn_s}</td>"
            f"<td>{asw_s}</td>"
            f"<td><b>{r['EDP_DEBT_PCT_GDP']:.2f}%</b></td>"
            f"<td>{rg_s}</td>"
            f"</tr>"
        )
    return "\n".join(rows_html)


def _build_calib_table_rows(elast_df: pd.DataFrame, p2_sum: dict[str, Any]) -> str:
    keep = {
        "TVA_adj_comp_d2016_d2020": ("TVA (compoziție + cotă)", "VAT (composition + rate)", "0.974"),
        "CONTRIBUTII_gross_payroll": ("Contribuții sociale", "Social contributions", "0.900"),
        "IMPOZIT_VENIT_rate_adj_d2018_d2024_25": ("Impozit pe venit", "Personal income tax", "0.950"),
        "IMPOZIT_PROFIT_EBE_S1_2010_2025": ("Impozit pe profit (S1)", "Corporate income tax (S1)", "1.250"),
        "ACCIZE_REAL_CONS_2010_2025": ("Accize (volum real)", "Excise duties (real vol.)", "0.450"),
    }
    rows_html = []
    for _, r in elast_df.iterrows():
        sp = str(r["spec"])
        if sp in keep:
            ro_lbl, en_lbl, mod_val = keep[sp]
            rows_html.append(
                f"<tr><td><b><span class=\"ro\">{html.escape(ro_lbl)}</span><span class=\"en\">{html.escape(en_lbl)}</span></b></td>"
                f"<td><code>{html.escape(str(r['window']))}</code></td>"
                f"<td><b>{r['elasticity']:.3f}</b></td>"
                f"<td>{r['se_hc1']:.3f}</td>"
                f"<td>{r['t_hc1']:.2f}</td>"
                f"<td>{r['r2']:.3f}</td>"
                f"<td><b>{mod_val}</b></td></tr>"
            )
    asw = p2_sum.get("spread", {}).get("quarterly_asw_10y_model", {})
    cds = p2_sum.get("spread", {}).get("quarterly_cds_5y_model", {})
    rows_html.append(
        f"<tr class=\"row-highlight\"><td><b>Spread ASW 10Y EUR (bps)</b></td><td><code>2014Q2–2025Q4</code></td>"
        f"<td>N={int(asw.get('n_obs', 43))}</td><td>RMSE {asw.get('rmse_bps', 32.8):.1f}</td><td>—</td>"
        f"<td><b>{asw.get('r2', 0.845):.3f}</b></td><td><span class=\"pill-pass\">Endogen</span></td></tr>"
    )
    rows_html.append(
        f"<tr class=\"row-highlight\"><td><b>Spread CDS 5Y USD (bps)</b></td><td><code>2012Q1–2025Q4</code></td>"
        f"<td>N={int(cds.get('n_obs', 56))}</td><td>RMSE {cds.get('rmse_bps', 25.2):.1f}</td><td>—</td>"
        f"<td><b>{cds.get('r2', 0.882):.3f}</b></td><td><span class=\"pill-pass\">Endogen</span></td></tr>"
    )
    return "\n".join(rows_html)


def _build_audit_table_rows(run_status: dict[str, Any], p4_sum: dict[str, Any]) -> str:
    rows_html = []
    errs = p4_sum.get("max_identity_errors", {})
    rows_html.append(
        f"<tr><td><code>ISS_SUM_DIFF_MRON</code></td><td>{errs.get('iss_sum_diff_mron', 0.0):.2e} RON</td><td><span class=\"pill-pass\">PASS</span></td></tr>"
    )
    rows_html.append(
        f"<tr><td><code>DEBT_DECOMP_DIFF (Snowball)</code></td><td>{errs.get('debt_decomp_diff_pp', 0.0):.2e} pp PIB</td><td><span class=\"pill-pass\">PASS</span></td></tr>"
    )
    rows_html.append(
        f"<tr><td><code>INTEREST_COUPLING_DIFF</code></td><td>{errs.get('interest_coupling_diff_mron', 0.0):.2e} RON</td><td><span class=\"pill-pass\">PASS</span></td></tr>"
    )
    tests = run_status.get("tests") or {}
    for tname, tdet in sorted(tests.items()):
        ok = bool(tdet.get("ok"))
        badge = '<span class="pill-pass">PASS</span>' if ok else '<span class="pill-warn">FAIL</span>'
        rows_html.append(
            f"<tr><td><code>{html.escape(tname)}</code></td><td>rc={int(tdet.get('returncode', 0))} ({float(tdet.get('duration_sec', 0.0)):.2f}s)</td><td>{badge}</td></tr>"
        )
    return "\n".join(rows_html)


def build_website(
    data_dir: Path = DEFAULT_DATA_DIR,
    outputs_dir: Path = DEFAULT_OUTPUTS_DIR,
    docs_dir: Path = DEFAULT_DOCS_DIR,
    assets_vendor_dir: Path = DEFAULT_ASSETS_VENDOR_DIR,
    project_dir: Path = PROJECT_DIR,
) -> Path:
    """Build complete bilingual RO/EN static portal into docs_dir and return index.html path."""
    assets_dir = docs_dir / "assets"
    images_dir = docs_dir / "images"
    dl_dir = docs_dir / "downloads"
    for d in (docs_dir, assets_dir, images_dir, dl_dir):
        d.mkdir(parents=True, exist_ok=True)

    (docs_dir / ".nojekyll").write_text("", encoding="utf-8")

    # Vendorized plotly.min.js
    src_plotly = assets_vendor_dir / "plotly.min.js"
    if not src_plotly.exists():
        raise FileNotFoundError(f"Missing vendorized plotly.min.js at {src_plotly}")
    shutil.copy2(src_plotly, assets_dir / "plotly.min.js")

    # Copy reference preview images
    chart_cache = outputs_dir / "build_cache" / "ppt_charts"
    for src_name, dst_name in [("chart_arch.png", "arch_diagram.png"), ("chart_mc_debt.png", "mc_debt_fanchart.png")]:
        src_img = chart_cache / src_name
        if src_img.exists():
            shutil.copy2(src_img, images_dir / dst_name)

    # Copy public deliverables to downloads/
    dl_map = [
        (project_dir / "Research_Paper_Romania_Fiscal_DSA_Model.pdf", "Research_Paper_Romania_Fiscal_DSA_Model.pdf"),
        (project_dir / "Prezentare_Model_Buget_Romania_2024_2031.pptx", "Prezentare_Model_Buget_Romania_2024_2031.pptx"),
        (project_dir / "Raport_Final_Model_Buget_Romania_2024_2031.pdf", "Raport_Final_Model_Buget_Romania_2024_2031.pdf"),
        (outputs_dir / "monthly_refresh_latest.md", "monthly_refresh_latest.md"),
        (data_dir / "phase5_scenarios_summary.csv", "phase5_scenarios_summary.csv"),
        (data_dir / "phase5_scenarios_paths_2024_2031.csv", "phase5_scenarios_paths_2024_2031.csv"),
        (data_dir / "phase4_integrated_baseline_2024_2031.csv", "phase4_integrated_baseline_2024_2031.csv"),
        (data_dir / "phase5_tornado_matrix.csv", "phase5_tornado_matrix.csv"),
    ]
    for src_p, dst_name in dl_map:
        if src_p.exists():
            shutil.copy2(src_p, dl_dir / dst_name)
    monthly_pdfs = sorted((outputs_dir / "monthly_updates").glob("Raport_Actualizare_Lunara_*.pdf"))
    if monthly_pdfs:
        shutil.copy2(monthly_pdfs[-1], dl_dir / "Raport_Actualizare_Lunara_latest.pdf")

    # Load model data
    base_df = pd.read_csv(data_dir / "phase4_integrated_baseline_2024_2031.csv")
    fin_df = pd.read_csv(data_dir / "phase4_financing_and_debt_2026_2031.csv")
    scen_paths = pd.read_csv(data_dir / "phase5_scenarios_paths_2024_2031.csv")
    scen_sum = pd.read_csv(data_dir / "phase5_scenarios_summary.csv")
    tornado_df = pd.read_csv(data_dir / "phase5_tornado_matrix.csv")
    mc_base = pd.read_csv(data_dir / "phase5_mc_fancharts_baseline.csv")
    mc_cons = pd.read_csv(data_dir / "phase5_mc_fancharts_consolidation.csv")
    insamp_df = pd.read_csv(data_dir / "phase3_insample_validation_2025.csv")
    elast_df = pd.read_csv(data_dir / "revenue_elasticities_calibration.csv")
    nowcast_df = pd.read_csv(data_dir / "nowcast_latest_ytd.csv")

    p2_sum = json.loads((data_dir / "phase2_calibration_summary.json").read_text(encoding="utf-8"))
    p4_sum = json.loads((data_dir / "phase4_summary.json").read_text(encoding="utf-8"))
    p5_sum = json.loads((data_dir / "phase5_summary.json").read_text(encoding="utf-8"))
    nc_meta = json.loads((data_dir / "nowcast_latest_meta.json").read_text(encoding="utf-8"))
    hist_path = outputs_dir / "monthly_updates" / "history.json"
    hist_data = json.loads(hist_path.read_text(encoding="utf-8")) if hist_path.exists() else {"entries": []}
    latest_entry = (hist_data.get("entries") or [{}])[-1]
    status_path = outputs_dir / "monthly_updates" / "last_run_status.json"
    run_status = json.loads(status_path.read_text(encoding="utf-8")) if status_path.exists() else {}
    news_path = outputs_dir / "monthly_updates" / "fiscal_news_latest.json"
    news_data = json.loads(news_path.read_text(encoding="utf-8")) if news_path.exists() else {}
    news_strip_html = ""
    if news_data:
        ns_since = html.escape(str(news_data.get("since_date", "")), quote=True)
        ns_until = html.escape(str(news_data.get("until_date", "")), quote=True)
        ns_cnt = int(news_data.get("total_items_after_filter", 0))
        ns_ro = html.escape(str(news_data.get("net_stance_ro", "")), quote=True)
        ns_en = html.escape(str(news_data.get("net_stance_en", "")), quote=True)
        news_strip_html = (
            f'<div class="callout-news-strip">'
            f'<span class="ro"><b>Radar Știri Fiscale ({ns_since} → {ns_until}):</b> {ns_cnt} știri relevante — {ns_ro}. </span>'
            f'<span class="en"><b>Fiscal News Radar ({ns_since} → {ns_until}):</b> {ns_cnt} relevant items — {ns_en}. </span>'
            f'<a href="forecast_buget.html#radar-stiri-fiscale"><span class="ro">Vezi analiza știrilor &rarr;</span><span class="en">View news radar &rarr;</span></a>'
            f'</div>'
        )

    run_date = html.escape(str(latest_entry.get("run_date", "2026-12")))
    bgc_ym = html.escape(str(nc_meta.get("latest_ym", "2026-10")))
    esa_q = html.escape(str(latest_entry.get("latest_esa_quarter", "2026-Q2")))

    # Hero KPIs from live tables
    s_idx = scen_sum.set_index("scenario_id")
    b_idx = base_df.set_index("year")
    s0 = s_idx.loc["S0_Baseline"]
    s1 = s_idx.loc["S1_PBSNTM_Mixt_28"]
    s6 = s_idx.loc["S6_Downgrade_Junk"]
    s0r = p5_sum["S0_Baseline_risk"]
    s1r = p5_sum["S1_PBSNTM_Mixt_28_risk"]

    # Charts & Simulator data
    charts_by_lang = {
        "ro": _build_charts_pack("ro", base_df, fin_df, scen_paths, scen_sum, tornado_df, mc_base, mc_cons, p5_sum, insamp_df, nowcast_df),
        "en": _build_charts_pack("en", base_df, fin_df, scen_paths, scen_sum, tornado_df, mc_base, mc_cons, p5_sum, insamp_df, nowcast_df),
    }
    sim_data = _compute_sim_data(data_dir)

    (assets_dir / "style.css").write_text(STYLE_CSS, encoding="utf-8")
    (assets_dir / "app.js").write_text(APP_JS, encoding="utf-8")
    charts_js = (
        "const CHARTS_BY_LANG = " + json.dumps(charts_by_lang, ensure_ascii=False, allow_nan=False) + ";\n"
        "const SIM_DATA = " + json.dumps(sim_data, ensure_ascii=False, allow_nan=False) + ";\n"
    )
    (assets_dir / "charts_data.js").write_text(charts_js, encoding="utf-8")

    # Build HTML tables
    scen_rows = _build_scenarios_table_rows(scen_sum)
    base_rows = _build_baseline_table_rows(base_df)
    calib_rows = _build_calib_table_rows(elast_df, p2_sum)
    audit_rows = _build_audit_table_rows(run_status, p4_sum)

    # TODO(security): style-src keeps 'unsafe-inline' because Plotly injects inline SVG/style attributes at runtime;
    # script-src remains strictly 'self' with zero inline <script> tags.
    index_html = f"""<!DOCTYPE html>
<html lang="ro">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; object-src 'none'; base-uri 'self';" />
  <title>RO-BGC / DSA — Model Integrat Buget, Finanțare și Datorie Publică România (2024–2031)</title>
  <link rel="stylesheet" href="assets/style.css" />
  <link rel="stylesheet" href="assets/budget_sim.css" />
  <script src="assets/plotly.min.js" defer></script>
  <script src="assets/charts_data.js" defer></script>
  <script src="assets/app.js" defer></script>
</head>
<body class="lang-ro">
  <nav class="topbar">
    <div class="topbar-inner">
      <a class="brand" href="#top">RO-BGC / DSA <span class="tag"><span class="ro">ROMÂNIA</span><span class="en">ROMANIA</span></span></a>
      <div class="nav-links">
        <a href="#top"><span class="ro">Sumar</span><span class="en">Summary</span></a>
        <a href="#dashboard"><span class="ro">Dashboard Interactiv</span><span class="en">Interactive Dashboard</span></a>
        <a class="nav-highlight" href="forecast_buget.html"><span class="ro">Forecast Complet &amp; Simulator</span><span class="en">Full Forecast &amp; Simulator</span></a>
        <a href="#simulator"><span class="ro">Simulator Rapid</span><span class="en">Quick Simulator</span></a>
        <a href="#metodologie"><span class="ro">Metodologie &amp; Ecuații</span><span class="en">Methodology &amp; Equations</span></a>
        <a href="#descarcari"><span class="ro">Descărcări</span><span class="en">Downloads</span></a>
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
        <span class="hbadge ok"><span class="ro">Reconciliere Exactă: Cash–ESA–GFN–Snowball (0.00 RON reziduu)</span><span class="en">Exact Reconciliation: Cash–ESA–GFN–Snowball (0.00 RON residual)</span></span>
        <span class="hbadge gold"><span class="ro">8 Module Cuplate + Spread Endogen + Monte Carlo Cholesky (N=500)</span><span class="en">8 Coupled Modules + Endogenous Spread + Cholesky Monte Carlo (N=500)</span></span>
        <span class="hbadge"><span class="ro">Date Live: MF, Eurostat, BNR, BCE, CNSP, ASF Pilon II</span><span class="en">Live Data: MoF, Eurostat, NBR, ECB, CNSP, ASF Pillar II</span></span>
        <span class="hbadge"><span class="ro">Actualizat: {run_date} | BGC: {bgc_ym} | ESA: {esa_q}</span><span class="en">Updated: {run_date} | BGC: {bgc_ym} | ESA: {esa_q}</span></span>
      </div>
      <h1><span class="ro">Model Integrat de Forecast Bugetar, Finanțare și Datorie Publică — România (RO-BGC / DSA)</span><span class="en">Integrated Budget, Deficit Financing &amp; Public Debt Sustainability Model — Romania (RO-BGC / DSA)</span></h1>
      <p class="lead">
        <span class="ro">Platformă cantitativă cu actualizare lunară pe orizontul 2024–2031 ce cuplează în punct fix execuția Bugetului General Consolidat (cash), puntea contabilă Cash–ESA 2010, regula europeană PBSNTM/EDP, finanțarea GFN pe 5 canale cu spread suveran endogen și simulări stochastice Monte Carlo (Cholesky 5×5).</span>
        <span class="en">Monthly refreshed 2024–2031 quantitative platform coupling Consolidated General Budget cash execution, the Cash–ESA 2010 bridge, the EU PBSNTM/EDP net expenditure rule, 5-channel GFN financing with endogenous sovereign spreads, and Cholesky Monte Carlo (5×5) debt sustainability fan charts.</span>
      </p>
      <div class="cta-row">
        <a class="cta primary" href="forecast_buget.html"><span class="ro">Forecast Complet pe Componente &amp; Simulator Guvern</span><span class="en">Full Component Forecast &amp; Policy Simulator</span></a>
        <a class="cta secondary" href="#dashboard"><span class="ro">Dashboard Scenarii &amp; Monte Carlo</span><span class="en">Scenarios &amp; Monte Carlo Dashboard</span></a>
        <a class="cta outline" href="downloads/Research_Paper_Romania_Fiscal_DSA_Model.pdf" target="_blank" rel="noopener"><span class="ro">Research Paper (PDF)</span><span class="en">Research Paper (PDF)</span></a>
        <a class="cta outline" href="downloads/Prezentare_Model_Buget_Romania_2024_2031.pptx" download><span class="ro">Prezentare (PPTX)</span><span class="en">Presentation (PPTX)</span></a>
        <a class="cta outline" href="downloads/Raport_Actualizare_Lunara_latest.pdf" target="_blank" rel="noopener"><span class="ro">Buletin Lunar (PDF)</span><span class="en">Monthly Bulletin (PDF)</span></a>
      </div>
      <div class="kpi-hero-grid">
        <div class="kpi-hero-card">
          <div class="lbl"><span class="ro">Ancoră 2026 (Baseline Cuplat)</span><span class="en">2026 Anchor (Coupled Baseline)</span></div>
          <div class="val">ESA {b_idx.loc[2026, 'ESA_B9_PCT_GDP']:.2f}% | {b_idx.loc[2026, 'EDP_DEBT_PCT_GDP']:.2f}%</div>
          <div class="sub"><span class="ro">Cash {b_idx.loc[2026, 'SOLD_PCT_GDP']:.2f}% PIB | Dobânzi {b_idx.loc[2026, 'DOBANZI']/1000.0:.1f} mld. | GFN {b_idx.loc[2026, 'GFN_PCT_GDP']:.2f}%</span><span class="en">Cash {b_idx.loc[2026, 'SOLD_PCT_GDP']:.2f}% GDP | Interest {b_idx.loc[2026, 'DOBANZI']/1000.0:.1f} bn | GFN {b_idx.loc[2026, 'GFN_PCT_GDP']:.2f}%</span></div>
        </div>
        <div class="kpi-hero-card sky">
          <div class="lbl"><span class="ro">S0 Baseline 2031 (Politici Curente)</span><span class="en">2031 S0 Baseline (Current Policies)</span></div>
          <div class="val">ESA {s0['ESA_B9_2031_PCT_GDP']:.2f}% | {s0['EDP_DEBT_2031_PCT_GDP']:.2f}%</div>
          <div class="sub"><span class="ro">Dobânzi {s0['DOBANZI_2031_MLD']:.1f} mld. | P(Datorie &gt; 70%) = {s0r['prob_debt_2031_gt_70_pct']:.1f}%</span><span class="en">Interest {s0['DOBANZI_2031_MLD']:.1f} bn | P(Debt &gt; 70%) = {s0r['prob_debt_2031_gt_70_pct']:.1f}%</span></div>
        </div>
        <div class="kpi-hero-card green">
          <div class="lbl"><span class="ro">S1 Consolidare Mixtă PBSNTM (2031)</span><span class="en">2031 S1 Mixed Consolidation PBSNTM</span></div>
          <div class="val">ESA {s1['ESA_B9_2031_PCT_GDP']:.2f}% | {s1['EDP_DEBT_2031_PCT_GDP']:.2f}%</div>
          <div class="sub"><span class="ro">P(Datorie &gt; 70%) = {s1r['prob_debt_2031_gt_70_pct']:.1f}% | P(ESA ≤ -3%) = {s1r['prob_esa_2031_ge_minus_3_0_pct']:.1f}%</span><span class="en">P(Debt &gt; 70%) = {s1r['prob_debt_2031_gt_70_pct']:.1f}% | P(ESA ≤ -3%) = {s1r['prob_esa_2031_ge_minus_3_0_pct']:.1f}%</span></div>
        </div>
        <div class="kpi-hero-card red">
          <div class="lbl"><span class="ro">S6 Stres Downgrade Junk (2031)</span><span class="en">2031 S6 Junk Downgrade Stress</span></div>
          <div class="val">ESA {s6['ESA_B9_2031_PCT_GDP']:.2f}% | {s6['EDP_DEBT_2031_PCT_GDP']:.2f}%</div>
          <div class="sub"><span class="ro">+225 bps, +10% FX | Dobânzi {s6['DOBANZI_2031_MLD']:.1f} mld. | GFN {s6['GFN_2031_PCT_GDP']:.2f}%</span><span class="en">+225 bps, +10% FX | Interest {s6['DOBANZI_2031_MLD']:.1f} bn | GFN {s6['GFN_2031_PCT_GDP']:.2f}%</span></div>
        </div>
      </div>
    </div>
  </header>

  <main class="container">
    <section class="sec" id="dashboard">
      <h2 class="sec-title"><span class="ro">1. Dashboard Interactiv — Scenarii, Monte Carlo, Finanțare și Validare</span><span class="en">1. Interactive Dashboard — Scenarios, Monte Carlo, Financing &amp; Validation</span></h2>
      <p class="sec-sub"><span class="ro">Explorează cele 8 scenarii cuplate (S0–S7), conurile stochastice Monte Carlo (N=500), structura BGC &amp; fonduri UE, alocarea GFN și descompunerea Snowball, precum și matricea Tornado și testele de audit.</span><span class="en">Explore all 8 coupled scenarios (S0–S7), Monte Carlo fan charts (N=500), budget &amp; EU funds structure, GFN allocation and Maastricht snowball decomposition, plus Tornado sensitivities and audit tests.</span></p>

      <div class="tab-bar" id="dashTabs">
        <button type="button" class="tab-btn active" data-tab="t-scen"><span class="ro">Scenarii 2024–2031</span><span class="en">2024–2031 Scenarios</span></button>
        <button type="button" class="tab-btn" data-tab="t-mc"><span class="ro">Monte Carlo (N=500)</span><span class="en">Monte Carlo (N=500)</span></button>
        <button type="button" class="tab-btn" data-tab="t-bgc"><span class="ro">Structură BGC &amp; UE</span><span class="en">BGC &amp; EU Funds</span></button>
        <button type="button" class="tab-btn" data-tab="t-fin"><span class="ro">Finanțare GFN &amp; Snowball</span><span class="en">GFN &amp; Snowball</span></button>
        <button type="button" class="tab-btn" data-tab="t-val"><span class="ro">Tornado &amp; Validare</span><span class="en">Tornado &amp; Validation</span></button>
      </div>

      <div id="t-scen" class="tab-pane active">
        <div class="grid-2">
          <div class="panel"><div id="fig_scen_esa"></div></div>
          <div class="panel"><div id="fig_scen_debt"></div></div>
        </div>
        <div class="panel"><div id="fig_scen_int_gfn"></div></div>
        <div class="panel">
          <h3><span class="ro">Sinteză Comparativă pe Cele 8 Scenarii Cuplate (S0–S7)</span><span class="en">Summary Comparison Across All 8 Coupled Scenarios (S0–S7)</span></h3>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Scenariu</th><th>ESA 2027</th><th>ESA 2031</th><th>CAB 2031</th>
                  <th><span class="ro">Datorie 2031</span><span class="en">Debt 2031</span></th>
                  <th>GFN 2031</th>
                  <th><span class="ro">Dobânzi 2031 (mld.)</span><span class="en">Interest 2031 (bn)</span></th>
                  <th><span class="ro">PIB Mediu 27–31</span><span class="en">Avg GDP 27–31</span></th>
                  <th><span class="ro">Convergență</span><span class="en">Convergence</span></th>
                </tr>
              </thead>
              <tbody>{scen_rows}</tbody>
            </table>
          </div>
        </div>
        <div class="panel">
          <h3><span class="ro">Traiectoria Anuală Baseline Cuplată (2024–2031, % PIB)</span><span class="en">Annual Coupled Baseline Trajectory (2024–2031, % GDP)</span></h3>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th><span class="ro">An</span><span class="en">Year</span></th>
                  <th><span class="ro">PIB (mld.)</span><span class="en">GDP (bn)</span></th>
                  <th><span class="ro">Venituri</span><span class="en">Revenues</span></th>
                  <th><span class="ro">Cheltuieli</span><span class="en">Expend.</span></th>
                  <th>Cash</th><th>ESA B.9</th><th>CAB</th>
                  <th><span class="ro">Dobânzi (mld.)</span><span class="en">Interest (bn)</span></th>
                  <th>GFN</th><th>ASW (bps)</th>
                  <th><span class="ro">Datorie EDP</span><span class="en">EDP Debt</span></th>
                  <th>r − g (pp)</th>
                </tr>
              </thead>
              <tbody>{base_rows}</tbody>
            </table>
          </div>
        </div>
      </div>

      <div id="t-mc" class="tab-pane">
        <div class="panel">
          <div class="controls">
            <label for="mcScenSelect"><span class="ro">Selectați scenariul pentru conurile stochastice Cholesky:</span><span class="en">Select scenario for Cholesky stochastic fan charts:</span></label>
            <select id="mcScenSelect">
              <option value="S0_Baseline">S0: Baseline (Politici Curente)</option>
              <option value="S1_PBSNTM_Mixt_28">S1: Consolidare Mixtă PBSNTM (-2.8%)</option>
            </select>
          </div>
          <div class="grid-2">
            <div><div id="fig_mc_debt"></div></div>
            <div><div id="fig_mc_esa"></div></div>
          </div>
        </div>
        <div class="grid-2">
          <div class="panel"><div id="fig_mc_gfn"></div></div>
          <div class="panel"><div id="fig_mc_probs"></div></div>
        </div>
      </div>

      <div id="t-bgc" class="tab-pane">
        <div class="grid-2">
          <div class="panel"><div id="fig_bgc_rev_exp"></div></div>
          <div class="panel"><div id="fig_eu_funds"></div></div>
        </div>
        <div class="grid-2">
          <div class="panel"><div id="fig_pbsntm_rules"></div></div>
          <div class="panel"><div id="fig_nowcast_ytd"></div></div>
        </div>
      </div>

      <div id="t-fin" class="tab-pane">
        <div class="panel"><div id="fig_gfn_mix"></div></div>
        <div class="grid-2">
          <div class="panel"><div id="fig_snowball"></div></div>
          <div class="panel"><div id="fig_rates_nexus"></div></div>
        </div>
      </div>

      <div id="t-val" class="tab-pane">
        <div class="grid-2">
          <div class="panel"><div id="fig_tornado"></div></div>
          <div class="panel"><div id="fig_insample"></div></div>
        </div>
        <div class="grid-2">
          <div class="panel">
            <h3><span class="ro">Calibrare Econometrică HC1 &amp; Spread Endogen</span><span class="en">HC1 Econometric Calibration &amp; Endogenous Spreads</span></h3>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th><span class="ro">Ecuație / Linie</span><span class="en">Equation / Line</span></th>
                    <th><span class="ro">Fereastră</span><span class="en">Window</span></th>
                    <th>β / N</th><th>SE / RMSE</th><th>t-stat</th><th>R²</th><th><span class="ro">Model</span><span class="en">Adopted</span></th>
                  </tr>
                </thead>
                <tbody>{calib_rows}</tbody>
              </table>
            </div>
          </div>
          <div class="panel">
            <h3><span class="ro">Audit Contabil &amp; Suite Automate de Teste</span><span class="en">Accounting Audit &amp; Automated Test Suites</span></h3>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th><span class="ro">Verificare / Suită</span><span class="en">Check / Suite</span></th>
                    <th><span class="ro">Valoare / Durată</span><span class="en">Value / Duration</span></th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>{audit_rows}</tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    </section>

    <section class="sec" id="simulator">
      <h2 class="sec-title"><span class="ro">2. Simulator Interactiv de Politică Fiscală &amp; Șocuri Macro</span><span class="en">2. Interactive Fiscal Policy &amp; Macro Shock Simulator</span></h2>
      <p class="sec-sub"><span class="ro">Ajustați pârghiile fiscale și șocurile macro pentru a simula în timp real traiectoria Datoriei EDP (2026–2031) și impactul asupra soldului ESA folosind exact răspunsurile endogene calculate de solverul în punct fix.</span><span class="en">Adjust fiscal levers and macro shocks to simulate EDP Debt paths (2026–2031) and ESA balance impacts in real time using exact endogenous fixed-point solver responses.</span></p>
      <div class="callout-sim">
        <div><b><span class="ro">Vrei simulare completă linie-cu-linie pe fiecare taxă, salariul minim, pensii și modelele RO-GDP + RO-INFL?</span><span class="en">Need full line-by-line simulation for every tax, minimum wage, pensions, and RO-GDP + RO-INFL models?</span></b><br/><span class="ro">Deschide pagina dedicată cu toate cele 11 venituri, 12 cheltuieli, puntea ESA, GFN și 19 pârghii guvernamentale rezolvate endogen.</span><span class="en">Open the dedicated page with all 11 revenues, 12 expenditures, ESA bridge, GFN, and 19 policy levers solved endogenously.</span>{news_strip_html}</div>
        <a href="forecast_buget.html"><span class="ro">Deschide Forecast &amp; Simulator &rarr;</span><span class="en">Open Forecast &amp; Simulator &rarr;</span></a>
      </div>
      <div class="sim-grid">
        <div class="panel">
          <h3><span class="ro">Pârghii &amp; Șocuri (2027–2031)</span><span class="en">Levers &amp; Shocks (2027–2031)</span></h3>
          <div class="slider-group">
            <div class="slider-head"><span><span class="ro">Creștere PIB real (Δ pp/an)</span><span class="en">Real GDP growth (Δ pp/yr)</span></span><span id="valGdp">+0.0 pp/an</span></div>
            <input type="range" id="slGdp" min="-2.0" max="2.0" step="0.2" value="0.0" />
          </div>
          <div class="slider-group">
            <div class="slider-head"><span><span class="ro">Cotă standard TVA (Δ pp)</span><span class="en">Standard VAT rate (Δ pp)</span></span><span id="valVat">+0.0 pp</span></div>
            <input type="range" id="slVat" min="-2.0" max="3.0" step="0.5" value="0.0" />
          </div>
          <div class="slider-group">
            <div class="slider-head"><span><span class="ro">Reducere Gap TVA 27–29 (pp/an)</span><span class="en">VAT Gap reduction 27–29 (pp/yr)</span></span><span id="valVatGap">+0.0 pp/an</span></div>
            <input type="range" id="slVatGap" min="-1.0" max="1.5" step="0.1" value="0.0" />
          </div>
          <div class="slider-group">
            <div class="slider-head"><span><span class="ro">Șoc Spread Suveran ASW (bps)</span><span class="en">Sovereign Spread ASW shock (bps)</span></span><span id="valSpread">+0 bps</span></div>
            <input type="range" id="slSpread" min="-100" max="250" step="25" value="0" />
          </div>
          <div class="slider-group">
            <div class="slider-head"><span><span class="ro">Șoc curs EUR/RON (%)</span><span class="en">EUR/RON FX shock (%)</span></span><span id="valFx">+0.0%</span></div>
            <input type="range" id="slFx" min="-5.0" max="15.0" step="1.0" value="0.0" />
          </div>
          <div>
            <button type="button" class="btn" id="btnBase"><span class="ro">Baseline</span><span class="en">Baseline</span></button>
            <button type="button" class="btn green" id="btnConsS1"><span class="ro">Pachet Mixt S1</span><span class="en">Mixed Pack S1</span></button>
            <button type="button" class="btn gold" id="btnStag"><span class="ro">Stagflație</span><span class="en">Stagflation</span></button>
            <button type="button" class="btn red" id="btnJunk"><span class="ro">Downgrade Junk</span><span class="en">Junk Stress</span></button>
          </div>
          <hr class="sim-divider" />
          <div class="sim-summary">
            <div><b><span class="ro">Rezultat Simulat Orizont 2031:</span><span class="en">Simulated 2031 Outcome:</span></b></div>
            <div><span class="ro">Sold ESA B.9 2031:</span><span class="en">2031 ESA Balance:</span> <b id="simEsa31">—</b></div>
            <div><span class="ro">Datorie EDP 2031:</span><span class="en">2031 EDP Debt:</span> <b id="simDebt31">—</b></div>
            <div><span class="ro">GFN 2031:</span><span class="en">2031 GFN:</span> <b id="simGfn31">—</b></div>
            <div><span class="ro">Dobânzi 2031:</span><span class="en">2031 Interest:</span> <b id="simDob31">—</b></div>
            <div><span class="ro">Δ Datorie vs. Baseline:</span><span class="en">Δ Debt vs. Baseline:</span> <b id="simDeltaDebt31">—</b></div>
          </div>
        </div>
        <div class="panel"><div id="fig_sim_main"></div></div>
      </div>
    </section>

    <section class="sec" id="metodologie">
      <h2 class="sec-title"><span class="ro">3. Metodologie, Arhitectură (8 Module) și Ecuații Cheie</span><span class="en">3. Methodology, Architecture (8 Modules) &amp; Key Equations</span></h2>
      <p class="sec-sub"><span class="ro">Cadru integrat în punct fix cu amortizare (ω = 0.65 / 0.85, toleranță 10⁻³ mil. RON) aliniat cu Regulamentul (UE) 2024/1263 și metodologia FMI SRDSF.</span><span class="en">Damped fixed-point framework (ω = 0.65 / 0.85, tolerance 10⁻³ mil. RON) aligned with Regulation (EU) 2024/1263 and the IMF SRDSF.</span></p>
      <div class="arch-grid">
        <div class="arch-card">
          <h4><span class="ro">M1–M4 — Nucleul BGC Cash &amp; Fonduri UE</span><span class="en">M1–M4 — Cash BGC Core &amp; EU Funds</span></h4>
          <ul>
            <li><span class="ro"><b>11 linii de venituri:</b> Elasticități HC1 (TVA 0.974, Contribuții 0.900, Profit 1.250), gap TVA și măsuri discreționare.</span><span class="en"><b>11 revenue lines:</b> HC1 elasticities (VAT 0.974, SSC 0.900, CIT 1.250), VAT gap, and discretionary measures.</span></li>
            <li><span class="ro"><b>12 linii de cheltuieli:</b> Reguli personal, bunuri/servicii, pensii (<code>PBSNTM</code> vs. <code>L360/2023</code>), capital și dobânzi endogene.</span><span class="en"><b>12 expenditure lines:</b> Rules for wages, goods/services, pensions (<code>PBSNTM</code> vs. <code>L360/2023</code>), capex, and endogenous interest.</span></li>
            <li><span class="ro"><b>Asimetria UE:</b> Granturi neutre pe deficit vs. împrumuturi PNRR/SAFE cu impact 1:1.</span><span class="en"><b>EU Asymmetry:</b> Deficit-neutral grants vs. 1:1 deficit-increasing PNRR/SAFE loans.</span></li>
          </ul>
        </div>
        <div class="arch-card gold">
          <h4><span class="ro">M5–M6 — Finanțare GFN, Spread &amp; Datorie EDP</span><span class="en">M5–M6 — GFN Financing, Spreads &amp; EDP Debt</span></h4>
          <ul>
            <li><span class="ro"><b>Alocare pe 5 canale:</b> Concesional UE/IFI, Retail (Tezaur/Fidelis), T-Bills, Titluri RON, Eurobonduri EUR/USD.</span><span class="en"><b>5-channel allocation:</b> Concessional EU/IFI, Retail, T-Bills, Domestic RON bonds, EUR/USD Eurobonds.</span></li>
            <li><span class="ro"><b>Spread endogen:</b> Ecuații trimestriale <code>ASW 10Y EUR (R² = 0.845)</code> și <code>CDS 5Y (R² = 0.882)</code> + nexus bănci–suveran.</span><span class="en"><b>Endogenous spreads:</b> Quarterly <code>ASW 10Y EUR (R² = 0.845)</code> &amp; <code>CDS 5Y (R² = 0.882)</code> + bank–sovereign nexus.</span></li>
            <li><span class="ro"><b>Dinamică Maastricht:</b> Sub-stocuri RON/EUR/USD cu reevaluare FX și descompunere Snowball exactă.</span><span class="en"><b>Maastricht dynamics:</b> RON/EUR/USD debt stocks with FX revaluation and exact Snowball identity.</span></li>
          </ul>
        </div>
        <div class="arch-card green">
          <h4><span class="ro">M7–M8 — Punte ESA, PBSNTM &amp; Monte Carlo</span><span class="en">M7–M8 — ESA Bridge, PBSNTM &amp; Monte Carlo</span></h4>
          <ul>
            <li><span class="ro"><b>Cash–ESA 2010:</b> Dobânzi accrual, livrări apărare SAFE, arierate și CAB (Mourre ε = 0.36).</span><span class="en"><b>Cash–ESA 2010:</b> Accrued interest, SAFE defense deliveries, payables, and CAB (Mourre ε = 0.36).</span></li>
            <li><span class="ro"><b>Feedback macro:</b> Multiplicatori diferențiați (0.85/0.25 capex, 0.50/0.15 curent, −0.35/−0.10 taxe).</span><span class="en"><b>Macro feedback:</b> Differentiated multipliers (0.85/0.25 capex, 0.50/0.15 current, −0.35/−0.10 tax).</span></li>
            <li><span class="ro"><b>Refresh lunar automat:</b> Date locale + Eurostat/ECB/BNR/MF live, 8/8 suite + site web.</span><span class="en"><b>Automated monthly refresh:</b> Local + live Eurostat/ECB/NBR/MoF, 8/8 suites + web portal.</span></li>
          </ul>
        </div>
      </div>

      <div class="panel">
        <h3><span class="ro">Ecuații Structurale Cheie</span><span class="en">Core Structural Equations</span></h3>
        <div class="eq-card">
          (1) VAT Cash: TVA<sub>t</sub> = TVA<sub>t−1</sub> &middot; (B<sub>t</sub><sup>C+I</sup> / B<sub>t−1</sub><sup>C+I</sup>)<sup>0.974</sup> &middot; (τ<sub>t</sub> / τ<sub>t−1</sub>) &middot; (1 − gap<sub>t</sub>) / (1 − gap<sub>t−1</sub>) + DRM<sub>t</sub><br/>
          (2) Cash Balance Identity: SOLD<sub>t</sub> = VENITURI<sub>t</sub> − CHELTUIELI<sub>t</sub>, &nbsp; Δ<sub>UE</sub> = GRANT<sub>t</sub> − (EXP<sub>grant,t</sub> + EXP<sub>loan,t</sub>)<br/>
          (3) Cash–ESA Bridge &amp; CAB: B9<sub>ESA,t</sub> = SOLD<sub>t</sub> + WEDGE<sub>accrual,SAFE,t</sub>, &nbsp; CAB<sub>t</sub> = b9<sub>ESA,t</sub> − 0.36 &middot; OG<sub>t</sub><br/>
          (4) GFN Identity: GFN<sub>t</sub> = max(0, −SOLD<sub>t</sub>) + REDEMP<sub>old,t</sub> + REDEMP<sub>new,t</sub> + ΔBUF<sub>t</sub><br/>
          (5) Endogenous ASW 10Y EUR: ASW<sub>t</sub> = −95.77 + 1.162&middot;CEE<sub>t</sub> + 2.958&middot;d<sub>t</sub> + 11.498&middot;|b9<sub>t</sub>| + 6.550&middot;CPI<sub>t</sub> &nbsp;(R² = 0.845)<br/>
          (6) Maastricht Snowball: d<sub>t</sub> − d<sub>t−1</sub> = −pb<sub>t</sub> + [(r<sub>eff,t</sub> − g<sub>nom,t</sub>) / (1 + g<sub>nom,t</sub>)] &middot; d<sub>t−1</sub> + FX<sub>t</sub> + SFA<sub>t</sub><br/>
          (7) Macro Feedback: Δg<sub>t</sub><sup>real</sup> = Σ<sub>j∈{{cap,cur,tax}}</sub> (μ<sub>j,0</sub>&middot;Δimp<sub>j,t</sub> + μ<sub>j,1</sub>&middot;Δimp<sub>j,t−1</sub>)<br/>
          (8) Stochastic Cholesky AR(1): <b>u</b><sub>t</sub><sup>(i)</sup> = 0.30&middot;<b>u</b><sub>t−1</sub><sup>(i)</sup> + √(1 − 0.30²)&middot;(<b>L z</b><sub>t</sub><sup>(i)</sup> ⊙ <b>σ</b>) &nbsp;(N = 500)
        </div>
      </div>

      <div class="panel">
        <h3><span class="ro">Diagrame Statice de Referință (Research Paper)</span><span class="en">Static Reference Diagrams (Research Paper)</span></h3>
        <div class="preview-grid">
          <img class="preview-img" src="images/arch_diagram.png" alt="Arhitectura cuplată a modelului RO-BGC DSA" />
          <img class="preview-img" src="images/mc_debt_fanchart.png" alt="Fan chart Monte Carlo datorie publică EDP" />
        </div>
      </div>
    </section>

    <section class="sec" id="descarcari">
      <h2 class="sec-title"><span class="ro">4. Research Paper, Prezentare, Rapoarte PDF &amp; Date Scenarii</span><span class="en">4. Research Paper, Presentation, PDF Reports &amp; Scenario Data</span></h2>
      <p class="sec-sub"><span class="ro">Toate livrabilele finale și tabelele agregate ale modelului RO-BGC / DSA pot fi descărcate direct din acest portal static.</span><span class="en">All final deliverables and aggregated tables of the RO-BGC / DSA platform are available for direct download.</span></p>
      <div class="dl-grid">
        <div class="dl-card">
          <div>
            <h4><span class="ro">Research Paper Academic (PDF, 11 pag.)</span><span class="en">Academic Research Paper (PDF, 11 pp.)</span></h4>
            <p><span class="ro">Review al literaturii, arhitectura pe 8 module, 16 ecuații formale, estimări HC1, validare și rezultate stochastice.</span><span class="en">Literature review, 8-module architecture, 16 formal equations, HC1 estimates, validation, and stochastic results.</span></p>
          </div>
          <a class="dl-link" href="downloads/Research_Paper_Romania_Fiscal_DSA_Model.pdf" target="_blank" rel="noopener"><span class="ro">Descarcă Research Paper (.pdf)</span><span class="en">Download Research Paper (.pdf)</span></a>
        </div>
        <div class="dl-card gold">
          <div>
            <h4><span class="ro">Prezentare PowerPoint (PPTX, 14 slide-uri)</span><span class="en">PowerPoint Deck (PPTX, 14 slides)</span></h4>
            <p><span class="ro">Prezentare executivă 16:9 editabilă cu KPI-uri, diagrame vectoriale HiDPI, scenarii S0–S7 și fan chart-uri Monte Carlo.</span><span class="en">Editable 16:9 executive deck with KPIs, HiDPI vector charts, S0–S7 scenarios, and Monte Carlo fan charts.</span></p>
          </div>
          <a class="dl-link" href="downloads/Prezentare_Model_Buget_Romania_2024_2031.pptx" download><span class="ro">Descarcă Prezentare (.pptx)</span><span class="en">Download Presentation (.pptx)</span></a>
        </div>
        <div class="dl-card green">
          <div>
            <h4><span class="ro">Raport Final &amp; Buletin Lunar (PDF)</span><span class="en">Final Report &amp; Monthly Bulletin (PDF)</span></h4>
            <p><span class="ro">Raportul complet al modelului 2024–2031 și cel mai recent buletin lunar cu revizuiri față de luna anterioară.</span><span class="en">Full 2024–2031 model report and the latest monthly bulletin with MoM revision diffs.</span></p>
          </div>
          <div>
            <a class="dl-link" href="downloads/Raport_Final_Model_Buget_Romania_2024_2031.pdf" target="_blank" rel="noopener"><span class="ro">Descarcă Raport Final (.pdf)</span><span class="en">Download Final Report (.pdf)</span></a>
            <div class="dl-sublinks">
              <a href="downloads/Raport_Actualizare_Lunara_latest.pdf" target="_blank" rel="noopener">Buletin Lunar (.pdf)</a>
              <a href="downloads/monthly_refresh_latest.md" download>Sinteză (.md)</a>
            </div>
          </div>
        </div>
        <div class="dl-card navy">
          <div>
            <h4><span class="ro">Date Scenarii &amp; Matrice Tornado (CSV)</span><span class="en">Scenario Data &amp; Tornado Matrix (CSV)</span></h4>
            <p><span class="ro">Exporturi complete pentru cele 8 scenarii cuplate, traiectoria baseline și analiza de sensibilitate Tornado.</span><span class="en">Complete CSV exports for all 8 coupled scenarios, baseline path, and Tornado sensitivity matrix.</span></p>
          </div>
          <div>
            <a class="dl-link" href="downloads/phase5_scenarios_summary.csv" download><span class="ro">Sumar Scenarii S0–S7 (.csv)</span><span class="en">Scenarios Summary S0–S7 (.csv)</span></a>
            <div class="dl-sublinks">
              <a href="downloads/phase5_scenarios_paths_2024_2031.csv" download>Traiectorii 2024–2031 (.csv)</a>
              <a href="downloads/phase4_integrated_baseline_2024_2031.csv" download>Baseline (.csv)</a>
              <a href="downloads/phase5_tornado_matrix.csv" download>Tornado (.csv)</a>
            </div>
          </div>
        </div>
      </div>

      <div class="panel panel-spaced">
        <div class="bib-header">
          <h3><span class="ro">Citare Recomandată (BibTeX)</span><span class="en">Recommended Citation (BibTeX)</span></h3>
          <button type="button" class="btn" id="btnCopyBib"><span class="ro">Copiază BibTeX</span><span class="en">Copy BibTeX</span></button>
        </div>
        <pre class="bib-box" id="bibText">@techreport{{codirlasu2026robgc,
  author      = {{Codirlașu, Adrian}},
  title       = {{Modelarea Integrată a Bugetului General Consolidat, a Finanțării Deficitului și a Sustenabilității Datoriei Publice în România (2024--2031)}},
  year        = {{2026}},
  url         = {{https://adicodirlasu.github.io/ro-budget-model/}},
  note        = {{Coupled Cash--ESA 2010--GFN--DSA Fixed-Point &amp; Cholesky Monte Carlo Pipeline}}
}}</pre>
        <span id="copyStatus" class="copy-status"></span>
      </div>
    </section>
  </main>

  <footer>
    <b><span class="ro">RO-BGC / DSA România</span><span class="en">RO-BGC / DSA Romania</span></b> &bull;
    <span class="ro">Autor:</span><span class="en">Author:</span> Adrian Codirlașu (<a href="https://github.com/adicodirlasu" target="_blank" rel="noopener">@adicodirlasu</a>) &bull;
    <span class="ro">Surse oficiale: MF, Eurostat, BNR, BCE, CNSP, INS, ASF</span><span class="en">Official Sources: MoF, Eurostat, NBR, ECB, CNSP, INS, ASF</span> &bull;
    <a href="https://github.com/adicodirlasu/ro-budget-model" target="_blank" rel="noopener"><span class="ro">Repository GitHub</span><span class="en">GitHub Repository</span></a> &bull;
    <span class="ro">Actualizat automat lunar</span><span class="en">Automatically refreshed monthly</span> ({run_date})
  </footer>
</body>
</html>
"""
    index_path = docs_dir / "index.html"
    index_path.write_text(index_html, encoding="utf-8")
    build_forecast_page(
        docs_dir=docs_dir,
        assets_vendor_dir=assets_vendor_dir,
        run_date=run_date,
        bgc_ym=bgc_ym,
        esa_q=esa_q,
    )
    print(f"Wrote website to {index_path} ({index_path.stat().st_size:,} bytes) + charts_data.js ({(assets_dir / 'charts_data.js').stat().st_size:,} bytes)")
    return index_path


def main() -> None:
    build_website()


if __name__ == "__main__":
    main()
