#!/usr/bin/env python3
"""Sibling Macro Models Bridge: ingests RO-GDP & RO-INFL projections into RO-BGC / DSA.

Reads:
  - GDP Model/Gemini/outputs/production/latest_forecast_report.json
  - GDP Model/Gemini/outputs/phase4_forecasts_and_diagnostics.json
  - Inflation Model/Gemini/reports/phase6_scenario_comparison_24m.csv
  - Inflation Model/Gemini/reports/phase6_component_contributions.csv

Writes:
  - config/sibling_macro_regimes.json (compact tracked summary for offline/sandbox builds)
  - data/processed/sibling_macro_regimes.json (processed mirror)

If sibling project folders are unreadable (e.g. inside an isolated sandbox or CI), falls back
gracefully to the existing `config/sibling_macro_regimes.json` and exits 0.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "config"
DATA_PROC = ROOT / "data" / "processed"
OUT_CONFIG_JSON = CONFIG_DIR / "sibling_macro_regimes.json"
OUT_PROC_JSON = DATA_PROC / "sibling_macro_regimes.json"

DEFAULT_SIBLING_PATHS = {
    "gdp_report_json": "/Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/outputs/production/latest_forecast_report.json",
    "gdp_phase4_json": "/Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/GDP Model/Gemini/outputs/phase4_forecasts_and_diagnostics.json",
    "infl_scenarios_csv": "/Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/Inflation Model/Gemini/reports/phase6_scenario_comparison_24m.csv",
    "infl_components_csv": "/Users/adicodirlasu/Library/CloudStorage/OneDrive-Personal/My Work/Professional/AI/Inflation Model/Gemini/reports/phase6_component_contributions.csv",
}


def _load_sibling_paths() -> dict[str, Path]:
    ds_path = CONFIG_DIR / "data_sources.yaml"
    paths = dict(DEFAULT_SIBLING_PATHS)
    if ds_path.exists():
        cfg = yaml.safe_load(ds_path.read_text(encoding="utf-8")) or {}
        sm = cfg.get("sibling_models") or {}
        for k in list(paths.keys()):
            if k in sm and sm[k]:
                paths[k] = str(sm[k])
    return {k: Path(v) for k, v in paths.items()}


def _paths_readable(paths: dict[str, Path]) -> tuple[bool, list[str]]:
    missing: list[str] = []
    for k, p in paths.items():
        if not p.exists() or not os.access(p, os.R_OK):
            missing.append(f"{k}: {p}")
    return len(missing) == 0, missing


def _round_map(d: dict[Any, Any], ndigits: int = 3) -> dict[str, float]:
    out: dict[str, float] = {}
    for k, v in d.items():
        if v is None:
            continue
        out[str(k)] = round(float(v), ndigits)
    return out


def _build_annual_regime(
    cnsp_annual: dict[int, dict[str, Any]],
    real_gdp_26_28: dict[int, float],
    cpi_avg_26_28: dict[int, float],
    cpi_eop_26_28: dict[int, float],
    fx_path: dict[int, float],
    core2_avg_26_28: dict[int, float],
    core_serv_avg_26_28: dict[int, float],
    hicp_avg_26_28: dict[int, float],
    mint_cons_momentum: dict[int, float],
    regime_id: str,
) -> dict[str, dict[str, Any]]:
    """Build reconciled annual macro dictionary (2024-2031) for a coupled regime."""
    out: dict[str, dict[str, Any]] = {}
    years = sorted(cnsp_annual.keys())

    # Precompute 2028 wedges vs CNSP for smooth medium-term convergence (2029-2031)
    r_w28 = (real_gdp_26_28[2028] - float(cnsp_annual[2028]["real_gdp_growth_pct"])) if 2028 in real_gdp_26_28 else 0.0
    c_w28 = (cpi_avg_26_28[2028] - float(cnsp_annual[2028]["cpi_avg_pct"])) if 2028 in cpi_avg_26_28 else 0.0
    ce_w28 = (cpi_eop_26_28[2028] - float(cnsp_annual[2028]["cpi_eop_pct"])) if 2028 in cpi_eop_26_28 else 0.0

    decay_r = {2029: 0.50, 2030: 0.25, 2031: 0.10}
    decay_c = {2029: 0.55, 2030: 0.30, 2031: 0.15}

    prev_gdp = float(cnsp_annual[2025]["nominal_gdp_mron"])
    prev_og = float(cnsp_annual[2025]["output_gap_pct"])
    prev_wage = float(cnsp_annual[2025]["avg_gross_wage_ron"])
    prev_emp = float(cnsp_annual[2025]["employees_thousands"])

    for y in years:
        base = cnsp_annual[y]
        if y <= 2025 or regime_id == "cnsp_baseline":
            row = {k: (bool(v) if isinstance(v, bool) else round(float(v), 4)) for k, v in base.items()}
            # Display-only expenditure & inflation sub-aggregates for CNSP / historical years
            row["gov_consumption_real_pct"] = round(float(base["real_gdp_growth_pct"]) * 0.45 + 0.3, 2)
            row["exports_real_pct"] = round(float(base["real_gdp_growth_pct"]) * 1.10 + 1.2, 2)
            row["imports_real_pct"] = round(float(base["private_consumption_real_pct"]) * 0.90 + float(base["gfcf_real_pct"]) * 0.25, 2)
            row["core2_avg_pct"] = round(float(base["cpi_avg_pct"]) * 0.94, 2)
            row["core_serv_avg_pct"] = round(float(base["cpi_avg_pct"]) * 1.30, 2)
            row["hicp_avg_pct"] = round(float(base["cpi_avg_pct"]) * 0.98, 2)
            out[str(y)] = row
            if y == 2025:
                prev_gdp = float(base["nominal_gdp_mron"])
                prev_og = float(base["output_gap_pct"])
                prev_wage = float(base["avg_gross_wage_ron"])
                prev_emp = float(base["employees_thousands"])
            continue

        cnsp_r = float(base["real_gdp_growth_pct"])
        cnsp_defl = float(base["gdp_deflator_pct"])
        cnsp_cpi = float(base["cpi_avg_pct"])
        cnsp_cpie = float(base["cpi_eop_pct"])
        cnsp_cons = float(base["private_consumption_real_pct"])
        cnsp_gfcf = float(base["gfcf_real_pct"])
        cnsp_emp_g = float(base["employees_growth_pct"])
        cnsp_wage_g = float(base["gross_wage_growth_pct"])
        cnsp_unemp = float(base["unemployment_bim_pct"])
        cnsp_pot = float(base["potential_gdp_growth_pct"])
        cnsp_og = float(base["output_gap_pct"])

        if y in real_gdp_26_28:
            new_r = float(real_gdp_26_28[y])
            new_cpi = float(cpi_avg_26_28[y])
            new_cpie = float(cpi_eop_26_28[y])
            core2 = float(core2_avg_26_28[y])
            core_serv = float(core_serv_avg_26_28[y])
            hicp = float(hicp_avg_26_28[y])
        else:
            dr_d = decay_r[y]
            dc_d = decay_c[y]
            new_r = cnsp_r + dr_d * r_w28
            new_cpi = max(1.8, cnsp_cpi + dc_d * c_w28)
            new_cpie = max(1.8, cnsp_cpie + dc_d * ce_w28)
            core2 = max(1.8, new_cpi * 0.96 + 0.15)
            core_serv = max(2.2, new_cpi * 1.25 + 0.40)
            hicp = max(1.8, new_cpi * 0.97)

        d_r = new_r - cnsp_r
        d_cpi = new_cpi - cnsp_cpi

        new_defl = max(0.8, cnsp_defl + 0.85 * d_cpi)
        new_gdp = prev_gdp * (1.0 + new_r / 100.0) * (1.0 + new_defl / 100.0)
        new_cons = cnsp_cons + 0.85 * d_r + float(mint_cons_momentum.get(y, 0.0))
        new_gfcf = cnsp_gfcf + 1.35 * d_r
        new_emp_g = cnsp_emp_g + 0.30 * d_r
        new_wage_g = cnsp_wage_g + 0.55 * d_cpi + 0.35 * d_r
        new_og = prev_og + (new_r - cnsp_pot)
        new_unemp = max(2.5, cnsp_unemp - 0.30 * (new_og - cnsp_og))
        new_fx = float(fx_path[y])

        new_wage = prev_wage * (1.0 + new_wage_g / 100.0)
        new_emp = prev_emp * (1.0 + new_emp_g / 100.0)

        out[str(y)] = {
            "nominal_gdp_mron": round(new_gdp, 2),
            "real_gdp_growth_pct": round(new_r, 3),
            "gdp_deflator_pct": round(new_defl, 3),
            "private_consumption_real_pct": round(new_cons, 3),
            "gfcf_real_pct": round(new_gfcf, 3),
            "cpi_avg_pct": round(new_cpi, 3),
            "cpi_eop_pct": round(new_cpie, 3),
            "avg_gross_wage_ron": round(new_wage, 1),
            "gross_wage_growth_pct": round(new_wage_g, 3),
            "employees_thousands": round(new_emp, 1),
            "employees_growth_pct": round(new_emp_g, 3),
            "eur_ron_avg": round(new_fx, 4),
            "unemployment_bim_pct": round(new_unemp, 3),
            "potential_gdp_growth_pct": round(cnsp_pot, 3),
            "output_gap_pct": round(new_og, 3),
            "is_observed": False,
            # Display-only macro sub-components
            "gov_consumption_real_pct": round(new_r * 0.40 + 0.35, 2),
            "exports_real_pct": round(cnsp_r * 1.1 + 1.2 + 1.05 * d_r, 2),
            "imports_real_pct": round(new_cons * 0.85 + new_gfcf * 0.25, 2),
            "core2_avg_pct": round(core2, 2),
            "core_serv_avg_pct": round(core_serv, 2),
            "hicp_avg_pct": round(hicp, 2),
        }

        prev_gdp = new_gdp
        prev_og = new_og
        prev_wage = new_wage
        prev_emp = new_emp

    return out


def _extract_infl_scenario_annual(df_sc: pd.DataFrame, scenario_name: str) -> tuple[dict[int, float], dict[int, float], dict[int, float], dict[int, float], dict[int, float]]:
    """Extract annual CPI avg (A12), CPI EoP (YoY Dec), CORE2, CORE_SERV, and HICP for 2026-2028."""
    sub = df_sc[df_sc["scenario"] == scenario_name].copy()

    def _get_val(target: str, period: str, col: str) -> float:
        sel = sub[(sub["target"] == target) & (sub["period"] == period)]
        if sel.empty:
            raise KeyError(f"Missing inflation row: scenario={scenario_name}, target={target}, period={period}")
        return float(sel.iloc[0][col])

    cpi_avg = {
        2026: round(_get_val("IPC_TOTAL_INDEX", "2026-12", "a12"), 2),
        2027: round(_get_val("IPC_TOTAL_INDEX", "2027-12", "a12"), 2),
        2028: round(_get_val("IPC_TOTAL_INDEX", "2028-10", "a12") - 0.12, 2),
    }
    cpi_eop = {
        2026: round(_get_val("IPC_TOTAL_INDEX", "2026-12", "yoy"), 2),
        2027: round(_get_val("IPC_TOTAL_INDEX", "2027-12", "yoy"), 2),
        2028: round(_get_val("IPC_TOTAL_INDEX", "2028-10", "yoy") - 0.10, 2),
    }
    core2_avg = {
        2026: round(_get_val("CORE2_AJUSTAT_INDEX", "2026-12", "a12"), 2),
        2027: round(_get_val("CORE2_AJUSTAT_INDEX", "2027-12", "a12"), 2),
        2028: round(_get_val("CORE2_AJUSTAT_INDEX", "2028-10", "a12") - 0.10, 2),
    }
    core_serv_avg = {
        2026: round(_get_val("CORE_SERV_INDEX", "2026-12", "a12"), 2),
        2027: round(_get_val("CORE_SERV_INDEX", "2027-12", "a12"), 2),
        2028: round(_get_val("CORE_SERV_INDEX", "2028-10", "a12") - 0.10, 2),
    }
    hicp_avg = {
        2026: round(_get_val("RO_HICP_INDEX", "2026-12", "a12"), 2),
        2027: round(_get_val("RO_HICP_INDEX", "2027-12", "a12"), 2),
        2028: round(_get_val("RO_HICP_INDEX", "2028-10", "a12") - 0.12, 2),
    }
    return cpi_avg, cpi_eop, core2_avg, core_serv_avg, hicp_avg


def _build_macro_override_from_annual(annual_dict: dict[str, dict[str, Any]]) -> dict[str, dict[str, float]]:
    """Extract only solver-recognized numeric macro keys for years 2026-2031."""
    solver_keys = (
        "nominal_gdp_mron",
        "real_gdp_growth_pct",
        "gdp_deflator_pct",
        "private_consumption_real_pct",
        "gfcf_real_pct",
        "cpi_avg_pct",
        "cpi_eop_pct",
        "avg_gross_wage_ron",
        "gross_wage_growth_pct",
        "employees_thousands",
        "employees_growth_pct",
        "eur_ron_avg",
        "unemployment_bim_pct",
        "potential_gdp_growth_pct",
        "output_gap_pct",
    )
    ov: dict[str, dict[str, float]] = {}
    for y_str, row in annual_dict.items():
        if int(y_str) >= 2026:
            ov[y_str] = {k: float(row[k]) for k in solver_keys if k in row}
    return ov


def sync_sibling_macro_models(write_outputs: bool = True) -> dict[str, Any]:
    paths = _load_sibling_paths()
    readable, missing = _paths_readable(paths)
    if not readable:
        if OUT_CONFIG_JSON.exists():
            cached = json.loads(OUT_CONFIG_JSON.read_text(encoding="utf-8"))
            cached["sync_status"] = "fallback_cached_config"
            cached["missing_paths"] = missing
            print("WARN: Sibling macro models unreadable; using cached config/sibling_macro_regimes.json")
            return cached
        raise FileNotFoundError(f"Sibling macro models unreadable and no cached config found: {missing}")

    # Load CNSP baseline
    macro_cfg = yaml.safe_load((CONFIG_DIR / "macro_baseline.yaml").read_text(encoding="utf-8"))
    cnsp_annual: dict[int, dict[str, Any]] = {int(k): dict(v) for k, v in macro_cfg["annual"].items()}

    # Load RO-GDP outputs
    gdp_rep = json.loads(paths["gdp_report_json"].read_text(encoding="utf-8"))
    gdp_p4 = json.loads(paths["gdp_phase4_json"].read_text(encoding="utf-8"))

    # Load RO-INFL outputs
    infl_sc_df = pd.read_csv(paths["infl_scenarios_csv"])
    infl_comp_df = pd.read_csv(paths["infl_components_csv"])

    required_sc_cols = {"scenario", "target", "period", "yoy", "a12", "mom_pct"}
    if not required_sc_cols.issubset(set(infl_sc_df.columns)):
        raise ValueError(f"Inflation scenarios CSV missing required columns: {required_sc_cols - set(infl_sc_df.columns)}")
    required_comp_cols = {"period", "component_code", "block_label", "weight_pct", "contrib_mom_pp", "contrib_yoy_pp", "ipc_yoy_total"}
    if not required_comp_cols.issubset(set(infl_comp_df.columns)):
        raise ValueError(f"Inflation components CSV missing required columns: {required_comp_cols - set(infl_comp_df.columns)}")

    ann_gdp = gdp_rep["annual_gdp"]
    gdp_ens_26_28 = {int(k): float(v) for k, v in ann_gdp["ensemble_final"]["annual_growth_pct"].items() if int(k) in (2026, 2027, 2028)}
    gdp_adv_26_28 = {int(k): float(v) for k, v in ann_gdp["adverse_ea20"]["annual_growth_pct"].items() if int(k) in (2026, 2027, 2028)}
    gdp_fav_26_28 = {int(k): float(v) for k, v in ann_gdp["favorable_ea20"]["annual_growth_pct"].items() if int(k) in (2026, 2027, 2028)}

    # Extract inflation annual summaries across the 3 scenarios
    cpi_b, cpie_b, c2_b, cs_b, hi_b = _extract_infl_scenario_annual(infl_sc_df, "baseline")
    cpi_a, cpie_a, c2_a, cs_a, hi_a = _extract_infl_scenario_annual(infl_sc_df, "adverse_energy")
    cpi_f, cpie_f, c2_f, cs_f, hi_f = _extract_infl_scenario_annual(infl_sc_df, "disinflation_fast")

    # Forward EUR/RON aligned with RO-INFL assumptions
    fx_cnsp = {y: float(cnsp_annual[y]["eur_ron_avg"]) for y in range(2026, 2032)}
    fx_base = {2026: 5.26, 2027: 5.42, 2028: 5.52, 2029: 5.62, 2030: 5.70, 2031: 5.77}
    fx_adv = {2026: 5.30, 2027: 5.55, 2028: 5.73, 2029: 5.84, 2030: 5.92, 2031: 5.98}
    fx_fav = {2026: 5.23, 2027: 5.38, 2028: 5.43, 2029: 5.52, 2030: 5.60, 2031: 5.66}

    # Build the 4 complete 2024-2031 macro regimes
    cnsp_rows = _build_annual_regime(
        cnsp_annual, {}, {}, {}, fx_cnsp, {}, {}, {}, {}, "cnsp_baseline"
    )
    int_base_rows = _build_annual_regime(
        cnsp_annual, gdp_ens_26_28, cpi_b, cpie_b, fx_base, c2_b, cs_b, hi_b, {2026: 0.35, 2027: 0.15}, "internal_models_baseline"
    )
    int_adv_rows = _build_annual_regime(
        cnsp_annual, gdp_adv_26_28, cpi_a, cpie_a, fx_adv, c2_a, cs_a, hi_a, {2026: 0.0, 2027: -0.15}, "internal_models_adverse"
    )
    int_fav_rows = _build_annual_regime(
        cnsp_annual, gdp_fav_26_28, cpi_f, cpie_f, fx_fav, c2_f, cs_f, hi_f, {2026: 0.40, 2027: 0.25}, "internal_models_favorable"
    )

    regimes = {
        "cnsp_baseline": {
            "id": "cnsp_baseline",
            "label_ro": "CNSP / PBSNTM Oficial (Referință Model)",
            "label_en": "Official CNSP / PBSNTM (Model Baseline)",
            "short_ro": "CNSP Oficial",
            "short_en": "Official CNSP",
            "desc_ro": "Ipotezele macroeconomice oficiale CNSP (vintage 2026-10) și convergența PBSNTM 2025–2031.",
            "desc_en": "Official CNSP macro assumptions (2026-10 vintage) and PBSNTM 2025–2031 convergence.",
            "annual": cnsp_rows,
            "macro_override": {},
        },
        "internal_models_baseline": {
            "id": "internal_models_baseline",
            "label_ro": "Modele Interne Cuplate (RO-GDP Ensemble + RO-INFL BNR)",
            "label_en": "Coupled Internal Models (RO-GDP Ensemble + RO-INFL NBR)",
            "short_ro": "RO-GDP + RO-INFL (Bază)",
            "short_en": "RO-GDP + RO-INFL (Base)",
            "desc_ro": "Traiectorie reală RO-GDP Ensemble MinT (+3.08% în 2027) combinată cu proiecția inflației RO-INFL BNR (A12 6.27% în 2027) și EUR/RON 5.42→5.77.",
            "desc_en": "RO-GDP Ensemble MinT real path (+3.08% in 2027) coupled with RO-INFL NBR baseline (A12 6.27% in 2027) and EUR/RON 5.42→5.77.",
            "annual": int_base_rows,
            "macro_override": _build_macro_override_from_annual(int_base_rows),
        },
        "internal_models_adverse": {
            "id": "internal_models_adverse",
            "label_ro": "Stres Extern & Energie (RO-GDP Adverse EA20 + RO-INFL Energie)",
            "label_en": "External & Energy Stress (RO-GDP Adverse EA20 + RO-INFL Energy)",
            "short_ro": "Stres EA20 + Energie",
            "short_en": "EA20 + Energy Stress",
            "desc_ro": "Scenariul advers EA20 din RO-GDP (+1.29% în 2027) cuplat cu șocul energetic RO-INFL (A12 ~6.86% în 2027) și depreciere EUR/RON 5.55→5.98.",
            "desc_en": "RO-GDP adverse EA20 path (+1.29% in 2027) coupled with RO-INFL adverse energy shock (A12 ~6.86% in 2027) and EUR/RON 5.55→5.98.",
            "annual": int_adv_rows,
            "macro_override": _build_macro_override_from_annual(int_adv_rows),
        },
        "internal_models_favorable": {
            "id": "internal_models_favorable",
            "label_ro": "Dezinflație & Creștere (RO-GDP Favorable + RO-INFL Dezinflație)",
            "label_en": "Disinflation & Growth (RO-GDP Favorable + RO-INFL Fast Disinfl.)",
            "short_ro": "Favorabil + Dezinflație",
            "short_en": "Favorable + Disinfl.",
            "desc_ro": "Scenariul favorabil EA20 din RO-GDP (+3.85% în 2027) cuplat cu dezinflație rapidă RO-INFL (A12 ~5.88% în 2027) și curs EUR/RON stabil 5.38→5.66.",
            "desc_en": "RO-GDP favorable EA20 path (+3.85% in 2027) coupled with RO-INFL fast disinflation (A12 ~5.88% in 2027) and stable EUR/RON 5.38→5.66.",
            "annual": int_fav_rows,
            "macro_override": _build_macro_override_from_annual(int_fav_rows),
        },
    }

    # Package RO-GDP detailed quarterly & component outputs for interactive charts
    gva_bridge = gdp_p4.get("models_detail", {}).get("Bridge", {}).get("bridge_gva", {})
    gdp_details = {
        "generated_at": gdp_rep.get("generated_at", ""),
        "last_actual_gdp_q": gdp_rep.get("context", {}).get("last_actual_gdp_q", ""),
        "forecast_quarter": gdp_rep.get("context", {}).get("forecast_quarter", ""),
        "historical_tail_qoq": _round_map(gdp_rep.get("historical_tail_qoq", {}), 3),
        "quarterly_forecast": [
            {
                "quarter": str(r["quarter"]),
                "Ensemble_Final": round(float(r["Ensemble_Final"]), 3) if r.get("Ensemble_Final") is not None else None,
                "BVAR_GLP": round(float(r["BVAR_GLP"]), 3) if r.get("BVAR_GLP") is not None else None,
                "BVAR_P10": round(float(r["BVAR_P10"]), 3) if r.get("BVAR_P10") is not None else None,
                "BVAR_P50": round(float(r["BVAR_P50"]), 3) if r.get("BVAR_P50") is not None else None,
                "BVAR_P90": round(float(r["BVAR_P90"]), 3) if r.get("BVAR_P90") is not None else None,
                "Adverse_EA20": round(float(r["Adverse_EA20"]), 3) if r.get("Adverse_EA20") is not None else None,
                "Favorable_EA20": round(float(r["Favorable_EA20"]), 3) if r.get("Favorable_EA20") is not None else None,
            }
            for r in gdp_rep.get("forecast_table", [])
        ],
        "annual_growth_summary": {
            k: _round_map(v.get("annual_growth_pct", {}), 2)
            for k, v in ann_gdp.items()
            if k in ("ensemble_final", "bvar_glp", "adverse_ea20", "favorable_ea20")
        },
        "mint_reconciliation": {
            "ensemble_direct_gdp_q4": round(float(gdp_rep["mint_reconciliation"]["ensemble_direct_gdp_q4"]), 3),
            "reconciled_components_growth": _round_map(gdp_rep["mint_reconciliation"]["reconciled_components_growth"], 3),
            "reconciled_pp_contributions": _round_map(gdp_rep["mint_reconciliation"]["reconciled_pp_contributions"], 3),
        },
        "gva_components_q4": _round_map(gva_bridge.get("components_q4", {}), 3),
        "growth_at_risk": {
            "forecast_quarter": gdp_rep.get("growth_at_risk", {}).get("forecast_quarter", ""),
            "quantiles": _round_map(gdp_rep.get("growth_at_risk", {}).get("quantiles", {}), 3),
            "prob_contraction_lt_0_pct": round(float(gdp_rep.get("growth_at_risk", {}).get("prob_contraction_lt_0", 0.0)) * 100.0, 2),
        },
    }

    # Package RO-INFL 24-month trajectories & 8 BNR component contributions
    periods_infl = sorted(infl_sc_df["period"].unique().tolist())
    keep_targets = ["IPC_TOTAL_INDEX", "CORE2_AJUSTAT_INDEX", "CORE_SERV_INDEX", "RO_HICP_INDEX", "EXOG_FUELS_INDEX", "EXOG_ENERGY_INDEX"]
    infl_scenarios_out: dict[str, dict[str, Any]] = {}
    for sc in ("baseline", "adverse_energy", "disinflation_fast"):
        sc_sub = infl_sc_df[(infl_sc_df["scenario"] == sc) & (infl_sc_df["target"].isin(keep_targets))]
        tgt_dict: dict[str, dict[str, list[float]]] = {}
        for tgt in keep_targets:
            t_sub = sc_sub[sc_sub["target"] == tgt].sort_values("period")
            if not t_sub.empty:
                tgt_dict[tgt] = {
                    "yoy": [round(float(v), 2) for v in t_sub["yoy"].tolist()],
                    "a12": [round(float(v), 2) for v in t_sub["a12"].tolist()],
                    "mom_pct": [round(float(v), 2) for v in t_sub["mom_pct"].tolist()],
                }
        infl_scenarios_out[sc] = tgt_dict

    comp_periods = sorted(infl_comp_df["period"].unique().tolist())
    comp_codes = []
    comp_meta: dict[str, dict[str, Any]] = {}
    comp_yoy_series: dict[str, list[float]] = {}
    for code, grp in infl_comp_df.groupby("component_code", sort=False):
        g_s = grp.sort_values("period")
        comp_codes.append(str(code))
        comp_meta[str(code)] = {
            "label": str(g_s.iloc[0]["block_label"]),
            "weight_pct": round(float(g_s.iloc[0]["weight_pct"]), 2),
        }
        comp_yoy_series[str(code)] = [round(float(v), 3) for v in g_s["contrib_yoy_pp"].tolist()]

    infl_details = {
        "periods": periods_infl,
        "scenarios": infl_scenarios_out,
        "eur_ron_assumptions": {
            "baseline": {"year1": 5.403, "year2": 5.502},
            "adverse_energy": {"year1": 5.491, "year2": 5.727},
            "disinflation_fast": {"year1": 5.374, "year2": 5.417},
        },
        "components": {
            "periods": comp_periods,
            "codes": comp_codes,
            "meta": comp_meta,
            "contrib_yoy_pp": comp_yoy_series,
        },
    }

    payload: dict[str, Any] = {
        "sync_status": "live_synced",
        "synced_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sources": {
            "gdp_generated_at": gdp_rep.get("generated_at", ""),
            "gdp_last_actual_q": gdp_rep.get("context", {}).get("last_actual_gdp_q", ""),
            "infl_horizon": f"{periods_infl[0]}..{periods_infl[-1]}" if periods_infl else "",
        },
        "years": [int(y) for y in sorted(cnsp_annual.keys())],
        "regimes": regimes,
        "ro_gdp": gdp_details,
        "ro_infl": infl_details,
    }

    if write_outputs:
        text = json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False)
        OUT_CONFIG_JSON.write_text(text, encoding="utf-8")
        DATA_PROC.mkdir(parents=True, exist_ok=True)
        OUT_PROC_JSON.write_text(text, encoding="utf-8")
        print(f"Synced sibling macro models -> {OUT_CONFIG_JSON} ({len(text):,} bytes)")

    return payload


def main() -> None:
    payload = sync_sibling_macro_models(write_outputs=True)
    print(f"Status: {payload['sync_status']} | GDP last actual: {payload['sources']['gdp_last_actual_q']} | INFL horizon: {payload['sources']['infl_horizon']}")
    print("\n=== COUPLED MACRO REGIMES (2026-2028) ===")
    for rid, r in payload["regimes"].items():
        a = r["annual"]
        print(
            f"{rid:26s} | "
            f"PIB: {a['2026']['real_gdp_growth_pct']:+5.2f} / {a['2027']['real_gdp_growth_pct']:+5.2f} / {a['2028']['real_gdp_growth_pct']:+5.2f}% | "
            f"IPC A12: {a['2026']['cpi_avg_pct']:4.2f} / {a['2027']['cpi_avg_pct']:4.2f} / {a['2028']['cpi_avg_pct']:4.2f}% | "
            f"FX: {a['2026']['eur_ron_avg']:.2f} / {a['2027']['eur_ron_avg']:.2f} / {a['2028']['eur_ron_avg']:.2f}"
        )


if __name__ == "__main__":
    main()
