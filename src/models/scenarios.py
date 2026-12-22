"""Module 8A: Deterministic Scenario Engine & Tornado Sensitivity Matrix.

Runs 8 coupled Phase 4 scenarios (with full macro-fiscal feedback and endogenous interest/spreads),
including 3 distinct fiscal consolidation pathways calibrated to reach Romania's PBSNTM target of
-2.80% of GDP ESA 2010 balance in 2031, plus an 8-lever +/- Tornado sensitivity matrix.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pandas as pd

from .bgc_engine import _macro_cfg_to_df
from .integrated_solver import load_phase4_inputs, run_integrated_model

ROOT = Path(__file__).resolve().parents[2]
DATA_PROC = ROOT / "data" / "processed"


def _build_macro_shock_override(
    raw_macro_df: pd.DataFrame,
    d_real_gdp_pp: dict[int, float] | None = None,
    d_cpi_pp: dict[int, float] | None = None,
    fx_mult: dict[int, float] | None = None,
) -> dict[int, dict[str, float]]:
    """Construct internally consistent macro_override dict with compounded GDP, gap, consumption, and FX."""
    df = raw_macro_df.sort_values("year").set_index("year")
    dr = d_real_gdp_pp or {}
    dc = d_cpi_pp or {}
    fm = fx_mult or {}

    ov: dict[int, dict[str, float]] = {}
    prev_gdp = float(df.loc[2025, "nominal_gdp_mron"])
    prev_raw_gdp = float(df.loc[2025, "nominal_gdp_mron"])
    prev_og = float(df.loc[2025, "output_gap_pct"])

    for y in range(2026, 2032):
        raw_gdp_y = float(df.loc[y, "nominal_gdp_mron"])
        raw_ratio = raw_gdp_y / prev_raw_gdp

        r_sh = float(dr.get(y, 0.0))
        c_sh = float(dc.get(y, 0.0))
        fx_m = float(fm.get(y, 1.0))

        base_r = float(df.loc[y, "real_gdp_growth_pct"])
        base_defl = float(df.loc[y, "gdp_deflator_pct"])
        base_cpi = float(df.loc[y, "cpi_avg_pct"])
        base_cons = float(df.loc[y, "private_consumption_real_pct"])
        base_gfcf = float(df.loc[y, "gfcf_real_pct"])
        base_pot = float(df.loc[y, "potential_gdp_growth_pct"])
        base_emp = float(df.loc[y, "employees_growth_pct"])
        base_wage = float(df.loc[y, "gross_wage_growth_pct"])
        base_fx = float(df.loc[y, "eur_ron_avg"])

        new_r = base_r + r_sh
        new_og = prev_og + (new_r - base_pot)
        new_cpi = max(0.5, base_cpi + c_sh)
        new_defl = max(0.5, base_defl + 0.85 * c_sh)

        if abs(r_sh) < 1e-8 and abs(c_sh) < 1e-8 and abs(prev_gdp - prev_raw_gdp) < 1e-6:
            new_gdp = raw_gdp_y
            new_og = float(df.loc[y, "output_gap_pct"])
        else:
            new_gdp = prev_gdp * raw_ratio * (1.0 + r_sh / 100.0) * (1.0 + (0.85 * c_sh) / 100.0)

        ov[y] = {
            "real_gdp_growth_pct": new_r,
            "gdp_deflator_pct": new_defl,
            "cpi_avg_pct": new_cpi,
            "nominal_gdp_mron": new_gdp,
            "private_consumption_real_pct": base_cons + 1.05 * r_sh,
            "gfcf_real_pct": base_gfcf + 1.60 * r_sh,
            "employees_growth_pct": base_emp + 0.35 * r_sh,
            "gross_wage_growth_pct": base_wage + 0.65 * c_sh + 0.30 * r_sh,
            "output_gap_pct": new_og,
            "eur_ron_avg": base_fx * fx_m,
        }
        prev_gdp = new_gdp
        prev_raw_gdp = raw_gdp_y
        prev_og = new_og

    return ov


def build_scenario_catalog(inp: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Define the 8 deterministic scenarios covering baseline, 3 consolidation paths, and 4 shocks."""
    raw_macro = _macro_cfg_to_df(inp["macro_cfg"])
    y27_31 = range(2027, 2032)

    catalog: dict[str, dict[str, Any]] = {
        "S0_Baseline": {
            "label_ro": "Baseline Cuplat (PBSNTM Capped + Politici Curente)",
            "overrides": {},
        },
        # S1: Balanced consolidation reaching ESA B.9 2031 ~ -2.80% GDP
        "S1_PBSNTM_Mixt_28": {
            "label_ro": "Consolidare Mixtă PBSNTM (-2.8% PIB ESA în 2031)",
            "overrides": {
                "vat_standard_pp": {y: 1.0 for y in y27_31},
                "vat_gap_reduction_pp": {2027: 0.7, 2028: 0.7, 2029: 0.6},
                "keep_imca_2027": True,
                "public_employment_growth_override_pct": {y: -0.6 for y in y27_31},
                "public_wage_growth_override_pct": {y: 3.6 for y in y27_31},
                "bunuri_real_growth_override_pct": {2027: -0.2, 2028: -0.2, 2029: 0.0, 2030: 0.0, 2031: 0.0},
            },
        },
        # S2: Purely revenue-led consolidation reaching ~ -2.80% GDP
        "S2_Consolidare_Venituri": {
            "label_ro": "Consolidare pe Venituri (TVA +2pp, Profit +0.5pp, Dividende, Gap TVA)",
            "overrides": {
                "vat_standard_pp": {y: 2.0 for y in y27_31},
                "vat_gap_reduction_pp": {2027: 0.7, 2028: 0.7, 2029: 0.6},
                "cit_rate_pp": {y: 0.5 for y in y27_31},
                "keep_imca_2027": True,
                "dividend_rate_pp": {y: 1.5 for y in y27_31},
            },
        },
        # S3: Purely expenditure-led consolidation reaching ~ -2.80% GDP
        "S3_Consolidare_Cheltuieli": {
            "label_ro": "Consolidare pe Cheltuieli (Personal, Bunuri, Indexare Pensii -1pp)",
            "overrides": {
                "public_employment_growth_override_pct": {y: -0.9 for y in y27_31},
                "public_wage_growth_override_pct": {y: 3.4 for y in y27_31},
                "bunuri_real_growth_override_pct": {y: -0.5 for y in y27_31},
                "vpr_growth_override_pct": {2027: 3.6, 2028: 3.1, 2029: 3.1, 2030: 3.0, 2031: 2.8},
            },
        },
        # S4: Fiscal slippage (full L360 pension indexation + public wage drift)
        "S4_Derapaj_L360_Social": {
            "label_ro": "Derapaj Fiscal (Pensii L360 Integral + Salarii Publice +6.5%)",
            "overrides": {
                "pension_mode": "statutory_l360",
                "public_employment_growth_override_pct": {y: 0.2 for y in y27_31},
                "public_wage_growth_override_pct": {2027: 6.5, 2028: 6.5, 2029: 6.0, 2030: 5.5, 2031: 5.0},
            },
        },
        # S5: Stagflation & mild recession
        "S5_Stagflatie_Recesiune": {
            "label_ro": "Stagflație / Recesiune (-2pp PIB 2027, +2.5pp IPC, +5% FX, +100bps)",
            "overrides": {
                "macro_override": _build_macro_shock_override(
                    raw_macro,
                    d_real_gdp_pp={2027: -2.0, 2028: -1.0, 2029: -0.3},
                    d_cpi_pp={2027: 2.5, 2028: 1.5, 2029: 0.5},
                    fx_mult={y: 1.05 for y in y27_31},
                ),
                "spread_shock_bps": {y: 100.0 for y in y27_31},
            },
        },
        # S6: Sovereign rating downgrade ("fallen angel" market stress)
        "S6_Downgrade_Junk": {
            "label_ro": "Downgrade Suveran (+225bps Spread, +10% EUR/RON, Șoc Retail)",
            "overrides": {
                "spread_shock_bps": {y: 225.0 for y in y27_31},
                "macro_override": _build_macro_shock_override(
                    raw_macro,
                    d_real_gdp_pp={2027: -0.8, 2028: -0.4},
                    d_cpi_pp={2027: 1.0, 2028: 0.5},
                    fx_mult={y: 1.10 for y in y27_31},
                ),
                "retail_override_mron": {y: 26000.0 for y in y27_31},
            },
        },
        # S7: Severe EU absorption shortfall (-25%)
        "S7_EU_Absorbtie_Minus_25": {
            "label_ro": "Absorbție Redusă Fonduri UE (-25% Coeziune & PNRR)",
            "overrides": {
                "eu_cohesion_mult": 0.75,
                "pnrr_grant_mult": 0.75,
                "pnrr_loan_mult": 0.75,
            },
        },
    }
    return catalog


def run_all_scenarios(
    inp: dict[str, Any] | None = None,
    base_res: dict[str, Any] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Execute all 8 coupled scenarios and return (long_paths_df, compact_summary_df)."""
    inp = inp or load_phase4_inputs()
    catalog = build_scenario_catalog(inp)

    if base_res is None:
        base_res = run_integrated_model(2024, 2031, scenario_overrides=None, enable_macro_feedback=True, inputs=inp)
    base_panel = base_res["panel"]

    path_frames: list[pd.DataFrame] = []
    summary_rows: list[dict[str, Any]] = []

    for scen_id, meta in catalog.items():
        if scen_id == "S0_Baseline":
            res = base_res
        else:
            res = run_integrated_model(
                start_year=2024,
                end_year=2031,
                scenario_overrides=copy.deepcopy(meta["overrides"]),
                enable_macro_feedback=True,
                inputs=inp,
                _baseline_ref=base_panel,
            )
        p = res["panel"].copy()
        p.insert(0, "scenario_id", scen_id)
        p.insert(1, "scenario_label", meta["label_ro"])
        p["converged"] = bool(res["converged"])
        p["iterations"] = int(res["iterations"])
        path_frames.append(p)

        pi = p.set_index("year")
        cum_def_26_31 = float(p[p["year"] >= 2026]["ESA_B9_MRON"].sum()) / 1000.0
        summary_rows.append(
            {
                "scenario_id": scen_id,
                "scenario_label": meta["label_ro"],
                "converged": bool(res["converged"]),
                "iterations": int(res["iterations"]),
                "SOLD_CASH_2027_PCT_GDP": float(pi.loc[2027, "SOLD_PCT_GDP"]),
                "SOLD_CASH_2031_PCT_GDP": float(pi.loc[2031, "SOLD_PCT_GDP"]),
                "ESA_B9_2027_PCT_GDP": float(pi.loc[2027, "ESA_B9_PCT_GDP"]),
                "ESA_B9_2031_PCT_GDP": float(pi.loc[2031, "ESA_B9_PCT_GDP"]),
                "CAB_2031_PCT_GDP": float(pi.loc[2031, "CAB_PCT_GDP"]),
                "EDP_DEBT_2027_PCT_GDP": float(pi.loc[2027, "EDP_DEBT_PCT_GDP"]),
                "EDP_DEBT_2031_PCT_GDP": float(pi.loc[2031, "EDP_DEBT_PCT_GDP"]),
                "GFN_2028_PCT_GDP": float(pi.loc[2028, "GFN_PCT_GDP"]),
                "GFN_2031_PCT_GDP": float(pi.loc[2031, "GFN_PCT_GDP"]),
                "DOBANZI_2031_MLD": float(pi.loc[2031, "DOBANZI"]) / 1000.0,
                "ASW_10Y_2028_BPS": float(pi.loc[2028, "ASW_10Y_EUR_BPS"]),
                "REAL_GDP_AVG_27_31_PCT": float(p[p["year"] >= 2027]["real_gdp_growth_pct"].mean()),
                "CUMUL_ESA_DEFICIT_26_31_MLD": cum_def_26_31,
                "BANKS_EX_P2_2031_PCT": float(pi.loc[2031, "BANKS_EX_P2_PCT_ASSETS"]),
            }
        )

    return pd.concat(path_frames, ignore_index=True), pd.DataFrame(summary_rows)


def compute_tornado_sensitivities(
    inp: dict[str, Any] | None = None,
    base_res: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Compute +/- single-factor Tornado sensitivity deltas at horizon 2031 across 8 fiscal/macro levers."""
    inp = inp or load_phase4_inputs()
    raw_macro = _macro_cfg_to_df(inp["macro_cfg"])
    if base_res is None:
        base_res = run_integrated_model(2024, 2031, scenario_overrides=None, enable_macro_feedback=True, inputs=inp)
    base_p = base_res["panel"]
    bi = base_p.set_index("year")
    base_esa31 = float(bi.loc[2031, "ESA_B9_PCT_GDP"])
    base_debt31 = float(bi.loc[2031, "EDP_DEBT_PCT_GDP"])
    base_gfn31 = float(bi.loc[2031, "GFN_PCT_GDP"])
    base_int31 = float(bi.loc[2031, "DOBANZI"]) / 1000.0
    y27_31 = range(2027, 2032)

    levers = [
        (
            "Creștere PIB real (±1 pp/an, 2027–31)",
            {"macro_override": _build_macro_shock_override(raw_macro, d_real_gdp_pp={y: -1.0 for y in y27_31})},
            {"macro_override": _build_macro_shock_override(raw_macro, d_real_gdp_pp={y: +1.0 for y in y27_31})},
        ),
        (
            "Spread suveran ASW (±100 bps, 2027–31)",
            {"spread_shock_bps": {y: +100.0 for y in y27_31}},
            {"spread_shock_bps": {y: -100.0 for y in y27_31}},
        ),
        (
            "Curs EUR/RON (±5%, 2027–31)",
            {"macro_override": _build_macro_shock_override(raw_macro, fx_mult={y: 1.05 for y in y27_31})},
            {"macro_override": _build_macro_shock_override(raw_macro, fx_mult={y: 0.95 for y in y27_31})},
        ),
        (
            "Cotă standard TVA (±1 pp din 2027)",
            {"vat_standard_pp": {y: -1.0 for y in y27_31}},
            {"vat_standard_pp": {y: +1.0 for y in y27_31}},
        ),
        (
            "Conformare / Gap TVA (±1 pp/an, 2027–29)",
            {"vat_gap_reduction_pp": {2027: -1.0, 2028: -1.0, 2029: -1.0}},
            {"vat_gap_reduction_pp": {2027: +1.0, 2028: +1.0, 2029: +1.0}},
        ),
        (
            "Salariu mediu sector public (±1 pp/an, 2027–31)",
            {"public_wage_growth_override_pct": {2027: 5.5, 2028: 5.8, 2029: 5.8, 2030: 5.5, 2031: 5.3}},
            {"public_wage_growth_override_pct": {2027: 3.5, 2028: 3.8, 2029: 3.8, 2030: 3.5, 2031: 3.3}},
        ),
        (
            "Pensii (Indexare L360 vs Plafonare -1 pp/an)",
            {"pension_mode": "statutory_l360"},
            {"vpr_growth_override_pct": {2027: 3.6, 2028: 3.0, 2029: 3.0, 2030: 2.8, 2031: 2.5}},
        ),
        (
            "Absorbție Fonduri UE (±20% cu feedback macro)",
            {"eu_cohesion_mult": 0.80, "pnrr_grant_mult": 0.80, "pnrr_loan_mult": 0.80},
            {"eu_cohesion_mult": 1.20, "pnrr_grant_mult": 1.20, "pnrr_loan_mult": 1.20},
        ),
    ]

    rows = []
    for label, ov_down, ov_up in levers:
        r_down = run_integrated_model(2024, 2031, ov_down, enable_macro_feedback=True, inputs=inp, _baseline_ref=base_p)["panel"].set_index("year")
        r_up = run_integrated_model(2024, 2031, ov_up, enable_macro_feedback=True, inputs=inp, _baseline_ref=base_p)["panel"].set_index("year")

        d_esa_down = float(r_down.loc[2031, "ESA_B9_PCT_GDP"]) - base_esa31
        d_esa_up = float(r_up.loc[2031, "ESA_B9_PCT_GDP"]) - base_esa31
        d_debt_down = float(r_down.loc[2031, "EDP_DEBT_PCT_GDP"]) - base_debt31
        d_debt_up = float(r_up.loc[2031, "EDP_DEBT_PCT_GDP"]) - base_debt31
        d_gfn_down = float(r_down.loc[2031, "GFN_PCT_GDP"]) - base_gfn31
        d_gfn_up = float(r_up.loc[2031, "GFN_PCT_GDP"]) - base_gfn31
        d_int_down = float(r_down.loc[2031, "DOBANZI"]) / 1000.0 - base_int31
        d_int_up = float(r_up.loc[2031, "DOBANZI"]) / 1000.0 - base_int31

        rows.append(
            {
                "lever": label,
                "delta_esa_2031_adverse_pp": d_esa_down,
                "delta_esa_2031_favorable_pp": d_esa_up,
                "delta_debt_2031_adverse_pp": d_debt_down,
                "delta_debt_2031_favorable_pp": d_debt_up,
                "delta_gfn_2031_adverse_pp": d_gfn_down,
                "delta_gfn_2031_favorable_pp": d_gfn_up,
                "delta_dobanzi_2031_adverse_mld": d_int_down,
                "delta_dobanzi_2031_favorable_mld": d_int_up,
                "debt_swing_pp": abs(d_debt_down - d_debt_up),
                "esa_swing_pp": abs(d_esa_up - d_esa_down),
            }
        )

    return pd.DataFrame(rows).sort_values("debt_swing_pp", ascending=False).reset_index(drop=True)


def main() -> None:
    inp = load_phase4_inputs()
    base_res = run_integrated_model(2024, 2031, scenario_overrides=None, enable_macro_feedback=True, inputs=inp)
    paths_df, sum_df = run_all_scenarios(inp=inp, base_res=base_res)
    tornado_df = compute_tornado_sensitivities(inp=inp, base_res=base_res)

    paths_df.to_csv(DATA_PROC / "phase5_scenarios_paths_2024_2031.csv", index=False)
    sum_df.to_csv(DATA_PROC / "phase5_scenarios_summary.csv", index=False)
    tornado_df.to_csv(DATA_PROC / "phase5_tornado_matrix.csv", index=False)

    print("=== 8 COUPLED SCENARIOS SUMMARY (2024-2031) ===")
    print(sum_df[["scenario_id", "converged", "ESA_B9_2027_PCT_GDP", "ESA_B9_2031_PCT_GDP", "EDP_DEBT_2031_PCT_GDP", "GFN_2031_PCT_GDP", "DOBANZI_2031_MLD", "ASW_10Y_2028_BPS"]].round(2).to_string(index=False))

    print("\n=== TORNADO SENSITIVITY MATRIX (HORIZON 2031) ===")
    print(tornado_df[["lever", "delta_esa_2031_adverse_pp", "delta_esa_2031_favorable_pp", "delta_debt_2031_adverse_pp", "delta_debt_2031_favorable_pp", "debt_swing_pp"]].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
