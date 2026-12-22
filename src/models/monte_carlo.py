"""Module 8B: Stochastic Monte Carlo Fiscal & Debt Fan-Chart Engine (Cholesky 5-Factor).

Generates N correlated multi-year macro-financial shock paths (2026-2031) from the calibrated
5x5 correlation matrix in `config/calibrated_parameters.yaml`:
    [d_REAL_GDP_YOY, d_CPI_YOY, d_EURRON_PCT, d_RO_YIELD_RON_10Y, d_RO_CDS_5Y_BPS]
and simulates each trajectory through the full coupled Phase 4 fixed-point engine to derive
fan-chart percentiles (P10/P25/P50/P75/P90) and sovereign tail-risk probabilities.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .bgc_engine import _macro_cfg_to_df
from .integrated_solver import load_phase4_inputs, run_integrated_model
from .scenarios import _build_macro_shock_override, build_scenario_catalog

ROOT = Path(__file__).resolve().parents[2]
DATA_PROC = ROOT / "data" / "processed"

MC_VARS = [
    "d_REAL_GDP_YOY",
    "d_CPI_YOY",
    "d_EURRON_PCT",
    "d_RO_YIELD_RON_10Y",
    "d_RO_CDS_5Y_BPS",
]

# Calibrated annual innovation standard deviations (realistic macro-financial dispersion)
# and AR(1) persistence across 2026-2031
SIGMA_ANNUAL = np.array([1.85, 1.65, 2.30, 0.65, 60.0], dtype=float)
AR1_RHO = 0.30


def _build_cholesky_matrix(cal_cfg: dict[str, Any]) -> np.ndarray:
    """Construct exact 5x5 Cholesky lower-triangular matrix from calibrated correlations."""
    corr_dict = cal_cfg["monte_carlo_cholesky"]["correlations"]
    corr = np.array([[float(corr_dict[vi][vj]) for vj in MC_VARS] for vi in MC_VARS], dtype=float)
    # Enforce exact symmetry before Cholesky decomposition
    corr = 0.5 * (corr + corr.T)
    return np.linalg.cholesky(corr)


def _merge_dict_add(base: dict[int, float] | Any, delta: dict[int, float]) -> dict[int, float]:
    out = dict(delta)
    if isinstance(base, dict):
        for y, v in delta.items():
            out[y] = v + float(base.get(y, base.get(str(y), 0.0)))
    elif base is not None:
        for y in out:
            out[y] += float(base)
    return out


def run_monte_carlo_simulation(
    scenario_overrides: dict[str, Any] | None = None,
    n_sims: int = 500,
    seed: int = 2026,
    inp: dict[str, Any] | None = None,
    label: str = "S0_Baseline",
) -> dict[str, Any]:
    """Run N stochastic correlated simulations around a deterministic baseline or consolidation path.

    Args:
        scenario_overrides: Base policy overrides (e.g. `{}` for Baseline or S1 package).
        n_sims: Number of Monte Carlo trajectories (`default=500`).
        seed: RNG seed (`default=2026`) for strict reproducibility.
        inp: Optional pre-loaded Phase 4 inputs.
        label: Scenario identifier tag.

    Returns:
        Dictionary containing:
          - `fanchart_df`: DataFrame indexed by `(year, metric)` with `p10, p25, p50, p75, p90, mean, std`
          - `risk_metrics`: Tail-risk probabilities (`P(Debt_2031 > 60%)`, `P(Debt_2031 > 70%)`, etc.)
          - `n_sims`, `n_converged`, `label`
    """
    inp = inp or load_phase4_inputs()
    ov_base = copy.deepcopy(scenario_overrides or {})
    raw_macro = _macro_cfg_to_df(inp["macro_cfg"], ov_base.get("macro_override"))

    # First obtain exact coupled deterministic reference to extract pre-shock baseline interest warm-start
    det_res = run_integrated_model(
        start_year=2024,
        end_year=2031,
        scenario_overrides=ov_base,
        enable_macro_feedback=True,
        inputs=inp,
    )
    det_panel = det_res["panel"].set_index("year")
    warm_int = {int(y): float(det_panel.loc[y, "DOBANZI"]) for y in range(2026, 2032)}
    warm_debt_pct = {int(y): float(det_panel.loc[y, "EDP_DEBT_PCT_GDP"]) for y in range(2026, 2032)}
    warm_debt_open = {int(y): float(det_panel.loc[y - 1, "EDP_DEBT_MRON"]) for y in range(2026, 2032)}

    # Build L and draw N x 6 x 5 standardized normals (2026..2031)
    L = _build_cholesky_matrix(inp["cal_cfg"])
    rng = np.random.default_rng(seed)
    z = rng.standard_normal(size=(n_sims, 6, 5))

    years_fc = [2026, 2027, 2028, 2029, 2030, 2031]
    scale_by_y = np.array([0.35, 1.0, 1.0, 1.0, 1.0, 1.0])  # 2026 has only Nov-Dec residual uncertainty
    innov_scale = np.sqrt(1.0 - AR1_RHO**2)

    metrics = ["EDP_DEBT_PCT_GDP", "ESA_B9_PCT_GDP", "GFN_PCT_GDP", "DOBANZI_PCT_GDP", "ASW_10Y_EUR_BPS"]
    store = {m: np.zeros((n_sims, len(years_fc)), dtype=float) for m in metrics}
    n_conv = 0

    for i in range(n_sims):
        u_prev = np.zeros(5, dtype=float)
        d_gdp = {}
        d_cpi = {}
        fx_mult = {}
        sp_delta = {}
        cur_fx_m = 1.0

        for idx_y, y in enumerate(years_fc):
            eps_corr = (L @ z[i, idx_y]) * SIGMA_ANNUAL * scale_by_y[idx_y]
            u_curr = AR1_RHO * u_prev + innov_scale * eps_corr
            u_prev = u_curr

            # Clamp extreme tail draws safely within economic bounds
            r_sh = float(np.clip(u_curr[0], -7.0, 7.0))
            c_sh = float(np.clip(u_curr[1], -4.0, 6.0))
            fx_pct = float(np.clip(u_curr[2], -5.0, 8.0))
            y10_sh = float(u_curr[3])
            cds_sh = float(u_curr[4])

            d_gdp[y] = r_sh
            d_cpi[y] = c_sh
            cur_fx_m = float(np.clip(cur_fx_m * (1.0 + fx_pct / 100.0), 0.85, 1.40))
            fx_mult[y] = cur_fx_m
            sp_delta[y] = float(np.clip(0.65 * cds_sh + 35.0 * y10_sh, -140.0, 320.0))

        sim_ov = copy.deepcopy(ov_base)
        sim_ov["macro_override"] = _build_macro_shock_override(raw_macro, d_real_gdp_pp=d_gdp, d_cpi_pp=d_cpi, fx_mult=fx_mult)
        sim_ov["spread_shock_bps"] = _merge_dict_add(ov_base.get("spread_shock_bps"), sp_delta)
        sim_ov["_warm_interest_init"] = warm_int
        sim_ov["_warm_debt_pct"] = warm_debt_pct
        sim_ov["_warm_debt_open"] = warm_debt_open

        # Run coupled fixed point (enable_macro_feedback=False since correlated macro shocks are already drawn jointly)
        res = run_integrated_model(
            start_year=2025,
            end_year=2031,
            scenario_overrides=sim_ov,
            enable_macro_feedback=False,
            max_iter=14,
            tol=10.0,
            omega=0.85,
            inputs=inp,
        )
        if res["converged"]:
            n_conv += 1
        p = res["panel"].set_index("year")
        for idx_y, y in enumerate(years_fc):
            gdp_y = float(p.loc[y, "nominal_gdp_mron"])
            store["EDP_DEBT_PCT_GDP"][i, idx_y] = float(p.loc[y, "EDP_DEBT_PCT_GDP"])
            store["ESA_B9_PCT_GDP"][i, idx_y] = float(p.loc[y, "ESA_B9_PCT_GDP"])
            store["GFN_PCT_GDP"][i, idx_y] = float(p.loc[y, "GFN_PCT_GDP"])
            store["DOBANZI_PCT_GDP"][i, idx_y] = float(p.loc[y, "DOBANZI"]) / gdp_y * 100.0
            store["ASW_10Y_EUR_BPS"][i, idx_y] = float(p.loc[y, "ASW_10Y_EUR_BPS"])

    # Aggregate percentile fan charts (prepend deterministic 2024-2025 actuals with P10=P50=P90)
    fc_rows: list[dict[str, Any]] = []
    for y in [2024, 2025]:
        for m in metrics:
            if m in det_panel.columns and pd.notna(det_panel.loc[y, m]):
                val = float(det_panel.loc[y, m])
            elif m == "DOBANZI_PCT_GDP":
                val = float(det_panel.loc[y, "DOBANZI"]) / float(det_panel.loc[y, "nominal_gdp_mron"]) * 100.0
            else:
                val = float("nan")
            fc_rows.append(
                {
                    "scenario_id": label,
                    "year": y,
                    "metric": m,
                    "p10": val,
                    "p25": val,
                    "p50": val,
                    "p75": val,
                    "p90": val,
                    "mean": val,
                    "std": 0.0,
                }
            )

    for idx_y, y in enumerate(years_fc):
        for m in metrics:
            arr = store[m][:, idx_y]
            q10, q25, q50, q75, q90 = np.percentile(arr, [10, 25, 50, 75, 90])
            fc_rows.append(
                {
                    "scenario_id": label,
                    "year": y,
                    "metric": m,
                    "p10": float(q10),
                    "p25": float(q25),
                    "p50": float(q50),
                    "p75": float(q75),
                    "p90": float(q90),
                    "mean": float(np.mean(arr)),
                    "std": float(np.std(arr, ddof=1)),
                }
            )

    debt_2031 = store["EDP_DEBT_PCT_GDP"][:, -1]
    esa_2031 = store["ESA_B9_PCT_GDP"][:, -1]
    gfn_max_27_31 = np.max(store["GFN_PCT_GDP"][:, 1:], axis=1)

    risk_metrics = {
        "n_sims": int(n_sims),
        "n_converged": int(n_conv),
        "prob_debt_2031_gt_60_pct": float(np.mean(debt_2031 > 60.0) * 100.0),
        "prob_debt_2031_gt_70_pct": float(np.mean(debt_2031 > 70.0) * 100.0),
        "prob_debt_2031_gt_75_pct": float(np.mean(debt_2031 > 75.0) * 100.0),
        "prob_esa_2031_ge_minus_3_0_pct": float(np.mean(esa_2031 >= -3.0) * 100.0),
        "prob_esa_2031_ge_minus_2_8_pct": float(np.mean(esa_2031 >= -2.8) * 100.0),
        "prob_max_gfn_27_31_gt_15_pct": float(np.mean(gfn_max_27_31 > 15.0) * 100.0),
        "debt_2031_p10_p50_p90": [round(float(x), 2) for x in np.percentile(debt_2031, [10, 50, 90])],
        "esa_2031_p10_p50_p90": [round(float(x), 2) for x in np.percentile(esa_2031, [10, 50, 90])],
    }

    return {
        "label": label,
        "fanchart_df": pd.DataFrame(fc_rows),
        "risk_metrics": risk_metrics,
        "n_sims": n_sims,
        "n_converged": n_conv,
    }


def main(n_sims: int = 500) -> None:
    inp = load_phase4_inputs()
    catalog = build_scenario_catalog(inp)

    mc_base = run_monte_carlo_simulation(
        scenario_overrides=catalog["S0_Baseline"]["overrides"],
        n_sims=n_sims,
        seed=2026,
        inp=inp,
        label="S0_Baseline",
    )
    mc_cons = run_monte_carlo_simulation(
        scenario_overrides=catalog["S1_PBSNTM_Mixt_28"]["overrides"],
        n_sims=n_sims,
        seed=2026,
        inp=inp,
        label="S1_PBSNTM_Mixt_28",
    )

    mc_base["fanchart_df"].to_csv(DATA_PROC / "phase5_mc_fancharts_baseline.csv", index=False)
    mc_cons["fanchart_df"].to_csv(DATA_PROC / "phase5_mc_fancharts_consolidation.csv", index=False)

    summary = {
        "n_sims": n_sims,
        "seed": 2026,
        "S0_Baseline_risk": mc_base["risk_metrics"],
        "S1_PBSNTM_Mixt_28_risk": mc_cons["risk_metrics"],
    }
    with (DATA_PROC / "phase5_summary.json").open("w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)

    print(f"MC Baseline converged: {mc_base['n_converged']}/{mc_base['n_sims']}")
    print("Baseline risk metrics:", mc_base["risk_metrics"])
    print(f"MC Consolidation converged: {mc_cons['n_converged']}/{mc_cons['n_sims']}")
    print("Consolidation risk metrics:", mc_cons["risk_metrics"])


if __name__ == "__main__":
    main()
