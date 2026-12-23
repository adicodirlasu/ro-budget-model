"""Integrated Fixed-Point Solver Coupling Phases 3 & 4 (BGC <-> ESA/PBSNTM <-> Financing <-> Debt/DSA <-> Macro Feedback).

Entry point:
    `run_integrated_model(start_year=2024, end_year=2031, scenario_overrides=None, enable_macro_feedback=True, max_iter=30, tol=1e-3)`
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from .bgc_engine import _macro_cfg_to_df, load_phase3_inputs, run_bgc_projection
from .debt_dsa import project_debt_dsa
from .esa_bridge_and_rules import compute_esa_bridge_and_rules
from .financing import solve_financing_and_interest

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "config"
DATA_PROC = ROOT / "data" / "processed"


def load_sibling_macro_regimes() -> dict[str, Any]:
    """Load sibling macro regimes JSON (RO-GDP + RO-INFL) from config/."""
    p = CONFIG_DIR / "sibling_macro_regimes.json"
    if not p.exists():
        return {"regimes": {}}
    return json.loads(p.read_text(encoding="utf-8"))


def load_phase4_inputs() -> dict[str, Any]:
    """Load Phase 3 + Phase 4 configurations and processed reference datasets."""
    inp = load_phase3_inputs()
    with (CONFIG_DIR / "financing_and_debt.yaml").open("r", encoding="utf-8") as fh:
        inp["fin_cfg"] = yaml.safe_load(fh)
    inp["edp_hist_df"] = pd.read_csv(DATA_PROC / "edp_annual_deficit_debt.csv")
    inp["pbsntm_df"] = pd.read_csv(DATA_PROC / "pbsntm_edp_ceilings.csv")
    inp["ec_net_exp_df"] = pd.read_csv(DATA_PROC / "net_expenditure_ec_pbsntm.csv")
    return inp


def _merge_integrated_panel(
    bgc_df: pd.DataFrame,
    esa_df: pd.DataFrame,
    fin_df: pd.DataFrame,
    debt_df: pd.DataFrame,
) -> pd.DataFrame:
    """Combine all annual outputs from Modules 2-7 into a unified panel keyed by year."""
    esa_cols = [c for c in esa_df.columns if c not in ("year", "CASH_SOLD_MRON")]
    fin_cols = [c for c in fin_df.columns if c not in ("year", "SOLD_CASH_MRON")]
    debt_cols = [c for c in debt_df.columns if c != "year"]

    panel = (
        bgc_df.merge(esa_df[["year"] + esa_cols], on="year", how="left")
        .merge(fin_df[["year"] + fin_cols], on="year", how="left")
        .merge(debt_df[["year"] + debt_cols], on="year", how="left")
        .sort_values("year")
        .reset_index(drop=True)
    )
    return panel


def _compute_static_drm_delta(
    scenario_overrides: dict[str, Any],
    base_panel: pd.DataFrame,
    inp: dict[str, Any],
) -> dict[int, float]:
    """Estimate first-round incremental discretionary tax delta vs baseline for PBSNTM net expenditure."""
    tax_keys = {
        "vat_standard_pp",
        "vat_reduced_pp",
        "vat_gap_reduction_pp",
        "cit_rate_pp",
        "cit_statutory_level_pp",
        "pit_rate_pp",
        "pit_statutory_level_pp",
        "dividend_rate_pp",
        "dividend_statutory_level_pp",
        "cas_cass_rate_level_pp",
        "keep_imca_2027",
        "excise_discretionary_pct",
        "excise_level_shift_pct",
        "property_nontax_level_pct",
        "social_contrib_policy_pct",
        "min_wage_hike_pct",
    }
    tax_ov = {k: v for k, v in scenario_overrides.items() if k in tax_keys}
    if "macro_override" in scenario_overrides:
        tax_ov["macro_override"] = scenario_overrides["macro_override"]
    if not any(k in tax_keys for k in tax_ov):
        return {}
    static_bgc = run_bgc_projection(start_year=2025, end_year=2031, scenario_overrides=tax_ov, base_year=2025, inputs=inp)
    b_map = base_panel.set_index("year")
    s_map = static_bgc.set_index("year")
    # Incremental year-on-year revenue change vs baseline (EUR-compliant DRM increment)
    deltas = {}
    prev_diff = 0.0
    for y in range(2026, 2032):
        rev_diff = (float(s_map.loc[y, "VEN_FISCALE"]) + float(s_map.loc[y, "CONTRIBUTII"])) - (
            float(b_map.loc[y, "VEN_FISCALE"]) + float(b_map.loc[y, "CONTRIBUTII"])
        )
        deltas[y] = rev_diff - prev_diff
        prev_diff = rev_diff
    return deltas


def _apply_macro_feedback(
    base_panel: pd.DataFrame,
    curr_bgc: pd.DataFrame,
    base_macro_ov: dict[int, dict[str, float]] | None,
    static_drm_delta: dict[int, float],
    fin_cfg: dict[str, Any],
    inp: dict[str, Any],
) -> dict[int, dict[str, float]]:
    """Compute shocked macro path given fiscal stance deviation vs unshocked Baseline."""
    mult = fin_cfg["macro_fiscal_multipliers"]
    m_cap_t, m_cap_t1 = float(mult["capex_and_eu_exp"]["t"]), float(mult["capex_and_eu_exp"]["t_plus_1"])
    m_cur_t, m_cur_t1 = float(mult["current_expenditure"]["t"]), float(mult["current_expenditure"]["t_plus_1"])
    m_tax_t, m_tax_t1 = float(mult["discretionary_tax_rev"]["t"]), float(mult["discretionary_tax_rev"]["t_plus_1"])
    okun = float(mult["okun_unemployment_slope"])
    phillips = float(mult["phillips_cpi_slope_from_gap"])

    # Baseline macro unshocked + user-supplied exogenous macro overrides
    raw_macro = _macro_cfg_to_df(inp["macro_cfg"], base_macro_ov).set_index("year")
    b_map = base_panel.set_index("year")
    c_map = curr_bgc.set_index("year")

    # Fiscal deviations expressed as % of base year nominal GDP
    imp_cap: dict[int, float] = {}
    imp_cur: dict[int, float] = {}
    imp_tax: dict[int, float] = {}
    for y in range(2026, 2032):
        gdp_b = float(b_map.loc[y, "nominal_gdp_mron"])
        cap_c = float(c_map.loc[y, "CAPITAL"]) + float(c_map.loc[y, "UE_TOTAL_EXP"])
        cap_b = float(b_map.loc[y, "CAPITAL"]) + float(b_map.loc[y, "UE_TOTAL_EXP"])
        cur_c = float(c_map.loc[y, "PERSONAL"]) + float(c_map.loc[y, "BUNURI_SERVICII"]) + float(c_map.loc[y, "SUBVENTII"]) + float(c_map.loc[y, "ASISTENTA_SOCIALA"]) + float(c_map.loc[y, "ALTE_TRANSFERURI"]) + float(c_map.loc[y, "ALTE_CHELTUIELI_NET"])
        cur_b = float(b_map.loc[y, "PERSONAL"]) + float(b_map.loc[y, "BUNURI_SERVICII"]) + float(b_map.loc[y, "SUBVENTII"]) + float(b_map.loc[y, "ASISTENTA_SOCIALA"]) + float(b_map.loc[y, "ALTE_TRANSFERURI"]) + float(b_map.loc[y, "ALTE_CHELTUIELI_NET"])

        imp_cap[y] = (cap_c - cap_b) / gdp_b * 100.0
        imp_cur[y] = (cur_c - cur_b) / gdp_b * 100.0
        # Use cumulative discretionary tax deviation (static DRM delta accumulated) so pure interest/macro shocks don't self-amplify
        cum_tax_diff = sum(static_drm_delta.get(yy, 0.0) for yy in range(2026, y + 1))
        imp_tax[y] = cum_tax_diff / gdp_b * 100.0

    out_ov: dict[int, dict[str, float]] = copy.deepcopy(base_macro_ov or {})
    prev_gdp = float(raw_macro.loc[2025, "nominal_gdp_mron"])
    prev_raw_gdp = float(raw_macro.loc[2025, "nominal_gdp_mron"])
    prev_og = float(raw_macro.loc[2025, "output_gap_pct"])

    # Convert impulse levels into year-on-year demand growth effects (change in impulse * mult)
    prev_cap, prev_cur, prev_tax = 0.0, 0.0, 0.0
    prev_d_cap, prev_d_cur, prev_d_tax = 0.0, 0.0, 0.0
    for y in range(2026, 2032):
        d_cap = imp_cap[y] - prev_cap
        d_cur = imp_cur[y] - prev_cur
        d_tax = imp_tax[y] - prev_tax

        gdp_eff_cap = m_cap_t * d_cap + m_cap_t1 * prev_d_cap
        gdp_eff_cur = m_cur_t * d_cur + m_cur_t1 * prev_d_cur
        gdp_eff_tax = m_tax_t * d_tax + m_tax_t1 * prev_d_tax
        d_real_gdp_pp = gdp_eff_cap + gdp_eff_cur + gdp_eff_tax

        raw_gdp_y = float(raw_macro.loc[y, "nominal_gdp_mron"])
        raw_nom_ratio = raw_gdp_y / prev_raw_gdp

        base_r = float(raw_macro.loc[y, "real_gdp_growth_pct"])
        base_defl = float(raw_macro.loc[y, "gdp_deflator_pct"])
        base_cpi = float(raw_macro.loc[y, "cpi_avg_pct"])
        base_cons = float(raw_macro.loc[y, "private_consumption_real_pct"])
        base_gfcf = float(raw_macro.loc[y, "gfcf_real_pct"])
        base_pot = float(raw_macro.loc[y, "potential_gdp_growth_pct"])
        base_unemp = float(raw_macro.loc[y, "unemployment_bim_pct"])

        new_r = base_r + d_real_gdp_pp
        new_og = prev_og + (new_r - base_pot)
        og_delta_vs_raw = new_og - float(raw_macro.loc[y, "output_gap_pct"])
        # Only propagate Phillips/Okun shifts when real GDP actually deviates from baseline
        if abs(d_real_gdp_pp) < 1e-8 and abs(prev_gdp - prev_raw_gdp) < 1e-6:
            new_og = float(raw_macro.loc[y, "output_gap_pct"])
            og_delta_vs_raw = 0.0
            new_cpi = base_cpi
            new_defl = base_defl
            new_gdp = raw_gdp_y
        else:
            d_defl_pp = phillips * og_delta_vs_raw
            new_cpi = max(0.5, base_cpi + d_defl_pp)
            new_defl = max(0.5, base_defl + d_defl_pp)
            new_gdp = prev_gdp * raw_nom_ratio * ((1.0 + d_real_gdp_pp / 100.0) / 1.0) * (1.0 + d_defl_pp / 100.0)
        new_cons = base_cons + (gdp_eff_cur + gdp_eff_tax) / 0.62
        new_gfcf = base_gfcf + gdp_eff_cap / 0.25
        new_unemp = max(2.0, base_unemp + okun * og_delta_vs_raw)

        y_dict = out_ov.setdefault(y, {})
        y_dict["real_gdp_growth_pct"] = new_r
        y_dict["gdp_deflator_pct"] = new_defl
        y_dict["cpi_avg_pct"] = new_cpi
        y_dict["nominal_gdp_mron"] = new_gdp
        y_dict["private_consumption_real_pct"] = new_cons
        y_dict["gfcf_real_pct"] = new_gfcf
        y_dict["output_gap_pct"] = new_og
        y_dict["unemployment_bim_pct"] = new_unemp

        prev_gdp = new_gdp
        prev_raw_gdp = raw_gdp_y
        prev_og = new_og
        prev_cap, prev_cur, prev_tax = imp_cap[y], imp_cur[y], imp_tax[y]
        prev_d_cap, prev_d_cur, prev_d_tax = d_cap, d_cur, d_tax

    return out_ov


def run_integrated_model(
    start_year: int = 2024,
    end_year: int = 2031,
    scenario_overrides: dict[str, Any] | None = None,
    enable_macro_feedback: bool = True,
    max_iter: int = 30,
    tol: float = 1e-3,
    omega: float = 0.65,
    inputs: dict[str, Any] | None = None,
    _baseline_ref: pd.DataFrame | None = None,
) -> dict[str, Any]:
    """Solve coupled fixed point: BGC Core <-> ESA/PBSNTM <-> Financing & Interest <-> EDP Debt <-> Macro Feedback.

    Returns:
        Dictionary with keys:
          - `panel`: Full merged annual DataFrame `[start_year .. end_year]`
          - `converged`: bool
          - `iterations`: int
          - `final_max_diff`: float (max mRON change across interest, debt, and GDP on last step)
    """
    inp = inputs or load_phase4_inputs()
    fin_cfg = inp["fin_cfg"]
    cal_cfg = inp["cal_cfg"]
    ov = copy.deepcopy(scenario_overrides or {})

    # Optional coupled sibling macro regime (cnsp_baseline | internal_models_baseline | internal_models_adverse | internal_models_favorable)
    macro_regime = str(ov.pop("macro_regime", "cnsp_baseline") or "cnsp_baseline")
    if macro_regime != "cnsp_baseline":
        regimes = load_sibling_macro_regimes().get("regimes") or {}
        if macro_regime not in regimes:
            raise KeyError(f"Unknown macro_regime: {macro_regime}")
        reg_macro_ov = copy.deepcopy(regimes[macro_regime].get("macro_override") or {})
        user_macro_ov = ov.get("macro_override") or {}
        merged_macro_ov: dict[int, dict[str, float]] = {}
        for y_k, vals in reg_macro_ov.items():
            merged_macro_ov[int(y_k)] = {mk: float(mv) for mk, mv in vals.items()}
        for y_k, vals in user_macro_ov.items():
            yi = int(y_k)
            merged_macro_ov.setdefault(yi, {})
            for mk, mv in vals.items():
                merged_macro_ov[yi][mk] = float(mv)
        ov["macro_override"] = merged_macro_ov

    # Determine whether this is a scenario with policy/shock changes needing baseline reference for macro feedback
    non_trivial_ov = any(k != "interest_override" for k in ov.keys())
    base_ref = _baseline_ref
    if enable_macro_feedback and non_trivial_ov and base_ref is None:
        ref_ov = {"macro_regime": macro_regime} if macro_regime != "cnsp_baseline" else None
        base_res = run_integrated_model(
            start_year=2024,
            end_year=end_year,
            scenario_overrides=ref_ov,
            enable_macro_feedback=False,
            max_iter=max_iter,
            tol=tol,
            inputs=inp,
        )
        base_ref = base_res["panel"]

    static_drm_delta = _compute_static_drm_delta(ov, base_ref, inp) if (base_ref is not None and ov) else {}
    base_macro_ov = copy.deepcopy(ov.get("macro_override"))
    # If caller gave exogenous FX/macro shock without recomputing nominal_gdp_mron, respect raw macro unless feedback updates it
    warm_int = ov.pop("_warm_interest_init", None)
    warm_debt_pct = ov.pop("_warm_debt_pct", None)
    warm_debt_open = ov.pop("_warm_debt_open", None)
    int_ov: dict[int, float] = copy.deepcopy(ov.get("interest_override") or warm_int or {})
    macro_ov: dict[int, dict[str, float]] | None = copy.deepcopy(base_macro_ov)

    debt_prev_map: dict[int, float] | None = copy.deepcopy(warm_debt_open)
    debt_pct_map: dict[int, float] | None = copy.deepcopy(warm_debt_pct)
    prev_int_vec: dict[int, float] = {}
    prev_debt_vec: dict[int, float] = {}
    prev_gdp_vec: dict[int, float] = {}

    converged = False
    max_diff = float("inf")
    n_iter = 0
    bgc_start = 2025 if start_year >= 2025 else start_year

    for it in range(1, max_iter + 1):
        n_iter = it
        iter_ov = copy.deepcopy(ov)
        if int_ov:
            iter_ov["interest_override"] = int_ov
        if macro_ov:
            iter_ov["macro_override"] = macro_ov

        # 1. Phase 3 BGC core
        bgc_df = run_bgc_projection(start_year=bgc_start, end_year=end_year, scenario_overrides=iter_ov, base_year=2025, inputs=inp)
        macro_df = _macro_cfg_to_df(inp["macro_cfg"], iter_ov.get("macro_override"))
        macro_df = macro_df[macro_df["year"].between(bgc_start, end_year)].reset_index(drop=True)

        # 2. Module 7 ESA bridge & PBSNTM
        esa_df = compute_esa_bridge_and_rules(
            bgc_df=bgc_df,
            macro_df=macro_df,
            fin_cfg=fin_cfg,
            cal_cfg=cal_cfg,
            pbsntm_df=inp["pbsntm_df"],
            ec_net_exp_df=inp["ec_net_exp_df"],
            edp_hist_df=inp["edp_hist_df"],
            debt_prev_map=debt_prev_map,
            drm_scenario_delta_map=static_drm_delta,
            scenario_overrides=iter_ov,
        )

        # 3. Module 5 Financing, Spreads & Endogenous Interest
        fin_df = solve_financing_and_interest(
            bgc_df=bgc_df,
            esa_df=esa_df,
            macro_df=macro_df,
            debt_pct_prev_iter=debt_pct_map,
            fin_cfg=fin_cfg,
            cal_cfg=cal_cfg,
            scenario_overrides=iter_ov,
        )

        # 4. Module 6 Debt & DSA
        debt_df = project_debt_dsa(
            bgc_df=bgc_df,
            esa_df=esa_df,
            fin_df=fin_df,
            macro_df=macro_df,
            fin_cfg=fin_cfg,
            edp_hist_df=inp["edp_hist_df"],
        )

        # Extract updated targets
        new_int_vec = {int(r["year"]): float(r["DOBANZI_ENDOGENOUS_MRON"]) for _, r in fin_df.iterrows()}
        new_debt_vec = {int(r["year"]): float(r["EDP_DEBT_MRON"]) for _, r in debt_df.iterrows()}
        new_debt_pct = {int(r["year"]): float(r["EDP_DEBT_PCT_GDP"]) for _, r in debt_df.iterrows()}
        new_debt_open = {}
        d_sorted = debt_df.sort_values("year")
        for idx_d in range(1, len(d_sorted)):
            new_debt_open[int(d_sorted.iloc[idx_d]["year"])] = float(d_sorted.iloc[idx_d - 1]["EDP_DEBT_MRON"])

        if enable_macro_feedback and base_ref is not None:
            new_macro_ov = _apply_macro_feedback(base_ref, bgc_df, base_macro_ov, static_drm_delta, fin_cfg, inp)
            new_gdp_vec = {int(y): float(vals["nominal_gdp_mron"]) for y, vals in new_macro_ov.items() if "nominal_gdp_mron" in vals}
        else:
            new_macro_ov = macro_ov
            new_gdp_vec = {int(r["year"]): float(r["nominal_gdp_mron"]) for _, r in macro_df.iterrows()}

        # Check convergence after iteration 1
        if it > 1:
            diffs = []
            for y in range(2026, end_year + 1):
                diffs.append(abs(new_int_vec[y] - prev_int_vec[y]))
                diffs.append(abs(new_debt_vec[y] - prev_debt_vec[y]))
                if y in new_gdp_vec and y in prev_gdp_vec:
                    diffs.append(abs(new_gdp_vec[y] - prev_gdp_vec[y]))
            max_diff = max(diffs) if diffs else 0.0
            if max_diff < tol:
                converged = True
                # Commit exact undamped final consistency pass when caller didn't force exogenous interest_override
                if "interest_override" not in ov:
                    int_ov = new_int_vec
                if enable_macro_feedback and base_ref is not None:
                    macro_ov = new_macro_ov
                debt_pct_map = new_debt_pct
                debt_prev_map = new_debt_open
                break

        # Damped relaxation for next iteration (preserve caller explicit interest_override only if explicitly provided)
        if "interest_override" not in ov:
            if not int_ov:
                int_ov = dict(new_int_vec)
            else:
                int_ov = {y: omega * new_int_vec[y] + (1.0 - omega) * int_ov[y] for y in new_int_vec}
        if enable_macro_feedback and base_ref is not None:
            if not macro_ov:
                macro_ov = new_macro_ov
            else:
                for y, d_vals in new_macro_ov.items():
                    prev_yd = macro_ov.setdefault(y, {})
                    for mk, mv in d_vals.items():
                        prev_yd[mk] = omega * mv + (1.0 - omega) * float(prev_yd.get(mk, mv))

        debt_pct_map = new_debt_pct
        debt_prev_map = new_debt_open
        prev_int_vec = new_int_vec
        prev_debt_vec = new_debt_vec
        prev_gdp_vec = new_gdp_vec

    # Final exact synchronized forward evaluation so panel columns are 100% self-consistent
    final_ov = copy.deepcopy(ov)
    if int_ov:
        final_ov["interest_override"] = int_ov
    if macro_ov:
        final_ov["macro_override"] = macro_ov

    bgc_df = run_bgc_projection(start_year=bgc_start, end_year=end_year, scenario_overrides=final_ov, base_year=2025, inputs=inp)
    macro_df = _macro_cfg_to_df(inp["macro_cfg"], final_ov.get("macro_override"))
    macro_df = macro_df[macro_df["year"].between(bgc_start, end_year)].reset_index(drop=True)
    esa_df = compute_esa_bridge_and_rules(
        bgc_df=bgc_df,
        macro_df=macro_df,
        fin_cfg=fin_cfg,
        cal_cfg=cal_cfg,
        pbsntm_df=inp["pbsntm_df"],
        ec_net_exp_df=inp["ec_net_exp_df"],
        edp_hist_df=inp["edp_hist_df"],
        debt_prev_map=debt_prev_map,
        drm_scenario_delta_map=static_drm_delta,
        scenario_overrides=final_ov,
    )
    fin_df = solve_financing_and_interest(
        bgc_df=bgc_df,
        esa_df=esa_df,
        macro_df=macro_df,
        debt_pct_prev_iter=debt_pct_map,
        fin_cfg=fin_cfg,
        cal_cfg=cal_cfg,
        scenario_overrides=final_ov,
    )
    debt_df = project_debt_dsa(
        bgc_df=bgc_df,
        esa_df=esa_df,
        fin_df=fin_df,
        macro_df=macro_df,
        fin_cfg=fin_cfg,
        edp_hist_df=inp["edp_hist_df"],
    )

    panel = _merge_integrated_panel(bgc_df, esa_df, fin_df, debt_df)
    panel = panel[panel["year"].between(start_year, end_year)].sort_values("year").reset_index(drop=True)

    return {
        "panel": panel,
        "converged": converged,
        "iterations": n_iter,
        "final_max_diff": max_diff,
    }


def main() -> None:
    inp = load_phase4_inputs()
    base_res = run_integrated_model(start_year=2024, end_year=2031, enable_macro_feedback=True, inputs=inp)
    bp = base_res["panel"]
    bp.to_csv(DATA_PROC / "phase4_integrated_baseline_2024_2031.csv", index=False)

    fin_debt_cols = [
        "year",
        "nominal_gdp_mron",
        "SOLD",
        "SOLD_PCT_GDP",
        "ESA_B9_MRON",
        "ESA_B9_PCT_GDP",
        "DOBANZI",
        "DOBANZI_ENDOGENOUS_MRON",
        "ESA_D41_MRON",
        "GFN_MRON",
        "GFN_PCT_GDP",
        "REDEMPTIONS_TOTAL_MRON",
        "BUFFER_CHANGE_MRON",
        "TREASURY_BUFFER_END_MRON",
        "BUFFER_MONTHS_GFN",
        "ISS_CONCESSIONAL_EU_MRON",
        "ISS_RETAIL_MRON",
        "ISS_DOM_RON_TBILLS_MRON",
        "ISS_DOM_RON_BONDS_MRON",
        "ISS_EUROBONDS_EUR_MRON",
        "ISS_EUROBONDS_USD_MRON",
        "EUROBOND_TOTAL_EUR_BLN",
        "ASW_10Y_EUR_BPS",
        "CDS_5Y_BPS",
        "RO_YIELD_EUR_10Y_PCT",
        "RO_YIELD_RON_10Y_PCT",
        "RO_YIELD_USD_10Y_PCT",
        "PILLAR2_NET_DEMAND_MRON",
        "BANKS_EX_P2_PCT_ASSETS",
        "EDP_DEBT_MRON",
        "EDP_DEBT_PCT_GDP",
        "DEBT_FX_SHARE_PCT",
        "DELTA_DEBT_PCT_GDP",
        "PB_CONTRIB_PP",
        "SNOWBALL_R_MINUS_G_PP",
        "FX_REVAL_CONTRIB_PP",
        "SFA_CONTRIB_PP",
        "DEBT_DECOMP_DIFF",
        "EFF_INT_RATE_PCT",
        "R_MINUS_G_PP",
        "DEBT_STABILIZING_PB_PCT_GDP",
        "FLAG_DEBT_GT_60",
        "FLAG_DEBT_GT_70",
        "FLAG_GFN_GT_15",
        "FLAG_NEXUS_GT_28_5",
    ]
    bp[bp["year"] >= 2026][fin_debt_cols].to_csv(DATA_PROC / "phase4_financing_and_debt_2026_2031.csv", index=False)

    pbs_cols = [
        "year",
        "SOLD_PCT_GDP",
        "CASH_TO_ESA_WEDGE_PCT_GDP",
        "ESA_B9_PCT_GDP",
        "CAB_PCT_GDP",
        "SPB_PCT_GDP",
        "NET_PRIMARY_BEFORE_DRM_MRON",
        "DRM_INCREMENTAL_MRON",
        "NET_EXP_GROWTH_PCT",
        "CEILING_PBSNTM_PCT",
        "CEILING_EDP_PCT",
        "ANNUAL_DEV_PBSNTM_PCT_GDP",
        "CUMUL_DEV_PBSNTM_PCT_GDP",
        "ANNUAL_DEV_EDP_PCT_GDP",
        "CUMUL_DEV_EDP_PCT_GDP",
        "FLAG_CTRL_ACCT_ANNUAL_BREACH",
        "FLAG_CTRL_ACCT_CUMUL_BREACH",
    ]
    bp[pbs_cols].to_csv(DATA_PROC / "phase4_pbsntm_compliance_2024_2031.csv", index=False)

    # Integrated stress scenarios
    raw_m = _macro_cfg_to_df(inp["macro_cfg"]).set_index("year")
    fx_shock_ov = {y: {"eur_ron_avg": float(raw_m.loc[y, "eur_ron_avg"]) * 1.10} for y in range(2027, 2032)}
    scenarios = {
        "baseline": base_res,
        "statutory_l360_pensions": run_integrated_model(
            2024, 2031, {"pension_mode": "statutory_l360"}, True, inputs=inp, _baseline_ref=bp
        ),
        "spread_shock_150bps": run_integrated_model(
            2024, 2031, {"spread_shock_bps": {y: 150.0 for y in range(2027, 2032)}}, True, inputs=inp, _baseline_ref=bp
        ),
        "fx_depreciation_10pct": run_integrated_model(
            2024, 2031, {"macro_override": fx_shock_ov}, True, inputs=inp, _baseline_ref=bp
        ),
        "eu_minus_20pct_no_feedback": run_integrated_model(
            2024, 2031, {"eu_cohesion_mult": 0.80, "pnrr_grant_mult": 0.80, "pnrr_loan_mult": 0.80}, False, inputs=inp
        ),
        "eu_minus_20pct_with_feedback": run_integrated_model(
            2024, 2031, {"eu_cohesion_mult": 0.80, "pnrr_grant_mult": 0.80, "pnrr_loan_mult": 0.80}, True, inputs=inp, _baseline_ref=bp
        ),
        "vat_plus_1pp_from_2027": run_integrated_model(
            2024, 2031, {"vat_standard_pp": {y: 1.0 for y in range(2027, 2032)}}, True, inputs=inp, _baseline_ref=bp
        ),
    }

    scen_summary = {}
    for sname, sres in scenarios.items():
        p = sres["panel"].set_index("year")
        scen_summary[sname] = {
            "converged": bool(sres["converged"]),
            "iterations": int(sres["iterations"]),
            "esa_b9_pct_gdp": {int(y): round(float(p.loc[y, "ESA_B9_PCT_GDP"]), 3) for y in range(2026, 2032)},
            "debt_pct_gdp": {int(y): round(float(p.loc[y, "EDP_DEBT_PCT_GDP"]), 3) for y in range(2026, 2032)},
            "gfn_pct_gdp": {int(y): round(float(p.loc[y, "GFN_PCT_GDP"]), 3) for y in range(2026, 2032)},
            "asw_10y_bps": {int(y): round(float(p.loc[y, "ASW_10Y_EUR_BPS"]), 1) for y in range(2026, 2032)},
            "dobanzi_mron": {int(y): round(float(p.loc[y, "DOBANZI"]), 1) for y in range(2026, 2032)},
            "real_gdp_growth_pct": {int(y): round(float(p.loc[y, "real_gdp_growth_pct"]), 3) for y in range(2026, 2032)},
        }

    summary = {
        "baseline_converged": bool(base_res["converged"]),
        "baseline_iterations": int(base_res["iterations"]),
        "max_identity_errors": {
            "iss_sum_diff_mron": float(bp[bp["year"] >= 2026]["ISS_SUM_DIFF_MRON"].abs().max()),
            "debt_decomp_diff_pp": float(bp[bp["year"] >= 2025]["DEBT_DECOMP_DIFF"].abs().max()),
            "interest_coupling_diff_mron": float((bp[bp["year"] >= 2026]["DOBANZI"] - bp[bp["year"] >= 2026]["DOBANZI_ENDOGENOUS_MRON"]).abs().max()),
        },
        "scenarios": scen_summary,
    }
    with (DATA_PROC / "phase4_summary.json").open("w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)

    print(f"Baseline converged={base_res['converged']} in {base_res['iterations']} iters (max_diff={base_res['final_max_diff']:.2e})")
    print("Max identity errors:", summary["max_identity_errors"])
    print("\n=== PHASE 4 COUPLED BASELINE (2024-2031) ===")
    disp_cols = ["year", "SOLD_PCT_GDP", "ESA_B9_PCT_GDP", "CAB_PCT_GDP", "DOBANZI", "GFN_PCT_GDP", "RO_YIELD_RON_10Y_PCT", "ASW_10Y_EUR_BPS", "BANKS_EX_P2_PCT_ASSETS", "EDP_DEBT_PCT_GDP", "R_MINUS_G_PP"]
    print(bp[disp_cols].round(2).to_string(index=False))

    print("\n=== SNOWBALL DECOMPOSITION (2025-2031, pp GDP) ===")
    sn_cols = ["year", "EDP_DEBT_PCT_GDP", "DELTA_DEBT_PCT_GDP", "PB_CONTRIB_PP", "SNOWBALL_R_MINUS_G_PP", "FX_REVAL_CONTRIB_PP", "SFA_CONTRIB_PP", "DEBT_DECOMP_DIFF"]
    print(bp[bp["year"] >= 2025][sn_cols].round(3).to_string(index=False))

    print("\n=== PBSNTM & EDP COMPLIANCE (2024-2031) ===")
    print(bp[["year", "NET_EXP_GROWTH_PCT", "CEILING_PBSNTM_PCT", "CEILING_EDP_PCT", "ANNUAL_DEV_EDP_PCT_GDP", "CUMUL_DEV_EDP_PCT_GDP", "FLAG_CTRL_ACCT_ANNUAL_BREACH", "FLAG_CTRL_ACCT_CUMUL_BREACH"]].round(3).to_string(index=False))

    print("\n=== SCENARIO COMPARISON: EDP DEBT 2031 (% GDP) & ESA B.9 2031 (% GDP) ===")
    for k, v in scen_summary.items():
        print(f"{k:30s}: Debt2031={v['debt_pct_gdp'][2031]:6.2f}% | ESA2031={v['esa_b9_pct_gdp'][2031]:6.2f}% | GFN2028={v['gfn_pct_gdp'][2028]:5.2f}% | ASW2028={v['asw_10y_bps'][2028]:5.1f} bps | Int2031={v['dobanzi_mron'][2031]/1000:5.1f} mld")


if __name__ == "__main__":
    main()
