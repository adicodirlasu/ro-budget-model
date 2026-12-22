"""Module 7: Cash-ESA Bridge (Table 2A/3B) & EU PBSNTM/EDP Net Expenditure Rule.

Reconciles BGC cash balances (`SOLD`) to ESA 2010 General Government Net Lending/Borrowing
(`ESA_B9_MRON`) and accrued interest (`ESA_D41_MRON`), computes structural balances (CAB / SPB),
and tracks compliance with EC Regulation (EU) 2024/1263 net nationally financed primary
expenditure ceilings (`PBSNTM_aprobat_2025-01` & `EDP_revizuit_2025-07`) and control account limits.
"""

from __future__ import annotations

from typing import Any
import pandas as pd


def compute_esa_bridge_and_rules(
    bgc_df: pd.DataFrame,
    macro_df: pd.DataFrame,
    fin_cfg: dict[str, Any],
    cal_cfg: dict[str, Any],
    pbsntm_df: pd.DataFrame,
    ec_net_exp_df: pd.DataFrame,
    edp_hist_df: pd.DataFrame,
    debt_prev_map: dict[int, float] | None = None,
    drm_scenario_delta_map: dict[int, float] | None = None,
    scenario_overrides: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Compute ESA 2010 B.9 bridge, CAB, and PBSNTM/EDP Net Expenditure compliance metrics.

    Args:
        bgc_df: Annual BGC DataFrame (`year`, `VENITURI`, `CHELTUIELI`, `SOLD`, `DOBANZI`, EU columns).
        macro_df: Macro DataFrame (`year`, `nominal_gdp_mron`, `output_gap_pct`).
        fin_cfg: Parsed `config/financing_and_debt.yaml`.
        cal_cfg: Parsed `config/calibrated_parameters.yaml`.
        pbsntm_df: Parsed `data/processed/pbsntm_edp_ceilings.csv`.
        ec_net_exp_df: Parsed `data/processed/net_expenditure_ec_pbsntm.csv`.
        edp_hist_df: Parsed `data/processed/edp_annual_deficit_debt.csv`.
        debt_prev_map: Optional `{year: opening_debt_t_minus_1_mron}` for accrued interest scaling.
        drm_scenario_delta_map: Optional `{year: extra_discretionary_tax_mron}` relative to baseline.
        scenario_overrides: Optional overrides (`cash_esa_wedge_override_pct_gdp`, `drm_override_mron`).

    Returns:
        DataFrame indexed smoothly by `year` with ESA bridge, CAB, and Net Expenditure Rule metrics.
    """
    ov = scenario_overrides or {}
    bridge_cfg = fin_cfg["cash_esa_bridge"]
    hist_exact = bridge_cfg["historical_exact"]
    mourre_semi = float(cal_cfg["revenues"]["mourre_semi_elasticity"]["ec_official_benchmark"])

    m_map = macro_df.set_index("year").to_dict(orient="index")
    edp_map = edp_hist_df.set_index("An").to_dict(orient="index")

    # Ceilings lookup from pbsntm_edp_ceilings.csv
    ceil_pbsntm = (
        pbsntm_df[(pbsntm_df["vintage"] == "PBSNTM_aprobat_2025-01") & (pbsntm_df["indicator"] == "max_crestere_neta_anuala_pct")]
        .set_index("year")["value"]
        .to_dict()
    )
    ceil_edp = (
        pbsntm_df[(pbsntm_df["vintage"] == "EDP_revizuit_2025-07") & (pbsntm_df["indicator"] == "max_crestere_neta_anuala_pct")]
        .set_index("year")["value"]
        .to_dict()
    )
    # 2031 EDP falls back to PBSNTM 2031 (3.8%) if not listed in 2025-2030 EDP vintage
    if 2031 not in ceil_edp and 2031 in ceil_pbsntm:
        ceil_edp[2031] = ceil_pbsntm[2031]

    # Precompute 2023 EC net expenditure anchor from net_expenditure_ec_pbsntm / 2024 level
    ec_2024 = ec_net_exp_df[ec_net_exp_df["year"] == 2024].set_index("indicator")["value"].to_dict()
    ec_2025 = ec_net_exp_df[ec_net_exp_df["year"] == 2025].set_index("indicator")["value"].to_dict()

    accrued_pct = float(bridge_cfg["accrued_interest_wedge_pct_debt"])
    safe_lag = float(bridge_cfg["safe_delivery_timing_lag_factor"])
    payables_pct_gdp = float(bridge_cfg["baseline_payables_other_pct_gdp"])
    drm_base_map = {int(k): float(v) for k, v in bridge_cfg["drm_baseline_incremental_mron"].items()}
    ann_thresh = float(bridge_cfg["control_account_annual_threshold_pct_gdp"])
    cum_thresh = float(bridge_cfg["control_account_cumulative_threshold_pct_gdp"])

    # Approximate previous debt fallback if debt_prev_map not supplied on iteration 0
    default_prev_debt = float(fin_cfg["initial_debt_and_buffer"]["debt_2025_mron"])
    b_sorted = bgc_df.sort_values("year").reset_index(drop=True)

    rows: list[dict[str, Any]] = []
    prev_net_primary_before_drm: float | None = None
    cum_dev_pbsntm_mron = 0.0
    cum_dev_edp_mron = 0.0

    # Anchor 2023 ESA net primary before DRM from 2024 level & PBSNTM 2024 growth (+14.3%)
    net_2024_official_mron = float(ec_2024.get("national_net_primary_before_drm", 683.0)) * 1000.0
    prev_debt_approx = default_prev_debt
    esa_coverage_offset_2025 = 43939.0

    for _, brow in b_sorted.iterrows():
        y = int(brow["year"])
        gdp = float(m_map[y]["nominal_gdp_mron"])
        og_pct = float(m_map[y]["output_gap_pct"])
        cash_rev = float(brow["VENITURI"])
        cash_exp = float(brow["CHELTUIELI"])
        cash_sold = float(brow["SOLD"])
        cash_int = float(brow["DOBANZI"])

        # Step 1: Cash-ESA Bridge
        hx = hist_exact.get(y) or hist_exact.get(str(y))
        if hx is not None and "wedge_override" not in ov:
            esa_b9 = float(hx["ESA_B9_MRON"])
            esa_d41 = float(hx["ESA_D41_MRON"])
            accrued_int_adj = -(esa_d41 - cash_int)
            total_wedge = esa_b9 - cash_sold
            eu_safe_timing_adj = 0.0
            payables_adj = total_wedge - accrued_int_adj
        elif y in edp_map and y < 2026:
            esa_b9 = float(edp_map[y]["EDP_B9_MRON"])
            esa_d41 = float(edp_map[y]["EDP_D41PAY_MRON"])
            accrued_int_adj = -(esa_d41 - cash_int)
            total_wedge = esa_b9 - cash_sold
            eu_safe_timing_adj = 0.0
            payables_adj = total_wedge - accrued_int_adj
        else:
            d_open = float((debt_prev_map or {}).get(y, prev_debt_approx))
            accrued_int_delta = d_open * accrued_pct
            esa_d41 = cash_int + accrued_int_delta
            accrued_int_adj = -accrued_int_delta

            safe_exp = float(brow.get("SAFE_LOAN_EXP", 0.0))
            eu_safe_timing_adj = safe_lag * safe_exp
            payables_adj = (payables_pct_gdp / 100.0) * gdp

            if "cash_esa_wedge_override_pct_gdp" in ov and ov["cash_esa_wedge_override_pct_gdp"] is not None:
                ov_w = ov["cash_esa_wedge_override_pct_gdp"]
                w_pct = float(ov_w.get(y, ov_w.get(str(y), -0.35))) if isinstance(ov_w, dict) else float(ov_w)
                total_wedge = (w_pct / 100.0) * gdp
                payables_adj = total_wedge - accrued_int_adj - eu_safe_timing_adj
            else:
                total_wedge = accrued_int_adj + eu_safe_timing_adj + payables_adj

            esa_b9 = cash_sold + total_wedge

        prev_debt_approx = prev_debt_approx - esa_b9

        # Harmonize ESA TE & TR symmetrically (revenue timing ~0.35 * payables, expenditure captures accrual & rest)
        if y == 2024:
            esa_te = float(ec_2024.get("expenditure_total", 762.9)) * 1000.0
            esa_tr = esa_te + esa_b9
        elif y == 2025:
            esa_te = float(ec_2025.get("expenditure_total", 837.4)) * 1000.0
            esa_tr = esa_te + esa_b9
        else:
            # ESA expenditure adjusts cash expenditure for accrued interest + SAFE/delivery + net payables
            esa_te = cash_exp - total_wedge * 0.85
            esa_tr = esa_te + esa_b9

        esa_b9_pct = esa_b9 / gdp * 100.0
        esa_prim_b9 = esa_b9 + esa_d41
        esa_prim_pct = esa_prim_b9 / gdp * 100.0
        cab_pct = esa_b9_pct - mourre_semi * og_pct
        spb_pct = cab_pct + (esa_d41 / gdp * 100.0)

        # Step 2: EC PBSNTM Net Nationally Financed Primary Expenditure
        # Maintain exact continuity across 2024-2025 EC realized S.13 base and 2026+ BGC-ESA projection
        # by anchoring 2026+ growth on consistent primary ex-EU-grants + ESA accrual adjustment.
        if y == 2024:
            eu_funded_mron = float(ec_2024.get("eu_transfer_funded", 29.3)) * 1000.0
            nat_cofin_mron = float(ec_2024.get("national_cofinancing", 8.1)) * 1000.0
            cyc_unemp_mron = float(ec_2024.get("cyclical_unemployment", -0.1)) * 1000.0
            one_offs_mron = float(ec_2024.get("one_offs_excluding_eu", 0.0)) * 1000.0
            net_primary_before_drm = net_2024_official_mron
        elif y == 2025:
            eu_funded_mron = float(ec_2025.get("eu_transfer_funded", 57.8)) * 1000.0
            nat_cofin_mron = float(ec_2025.get("national_cofinancing", 9.9)) * 1000.0
            cyc_unemp_mron = float(ec_2025.get("cyclical_unemployment", 0.0)) * 1000.0
            one_offs_mron = float(ec_2025.get("one_offs_excluding_eu", 3.5)) * 1000.0
            net_primary_before_drm = float(ec_2025.get("national_net_primary_before_drm", 711.9)) * 1000.0
            # Store exact 2025 consistent cash-primary base (ex EU grants & ex Dobanzi) to bridge seamlessly into 2026+
            cash_prim_ex_eu_grants_2025 = cash_exp - cash_int - (float(brow["UE_FEN_EXP"]) + float(brow["UE_PNRR_GRANT_EXP"]))
            esa_coverage_offset_2025 = net_primary_before_drm - cash_prim_ex_eu_grants_2025
        else:
            # Excluded under Reg (EU) 2024/1263: interest, EU grant programs + national cofinancing on grants;
            # INCLUDED: PNRR loans & SAFE loans. Add consistent S.13 institutional coverage offset from 2025.
            eu_funded_mron = float(brow["UE_COHESION_GRANT_REV"]) + float(brow["UE_PNRR_GRANT_REV"])
            nat_cofin_mron = max(0.0, float(brow["UE_FEN_EXP"]) + float(brow["UE_PNRR_GRANT_EXP"]) - eu_funded_mron)
            cyc_unemp_mron = max(-1000.0, -0.0005 * og_pct * gdp) if og_pct < -2.0 else 0.0
            one_offs_mron = 0.0
            cash_prim_ex_eu_grants_t = cash_exp - cash_int - (float(brow["UE_FEN_EXP"]) + float(brow["UE_PNRR_GRANT_EXP"])) - (payables_adj + eu_safe_timing_adj)
            net_primary_before_drm = cash_prim_ex_eu_grants_t + esa_coverage_offset_2025 - cyc_unemp_mron

        # Incremental DRM (baseline enacted + scenario discretionary tax increments)
        drm_ov = ov.get("drm_override_mron") or {}
        if y in drm_ov or str(y) in drm_ov:
            drm_inc = float(drm_ov.get(y, drm_ov.get(str(y), 0.0)))
        else:
            drm_inc = drm_base_map.get(y, 0.0) + float((drm_scenario_delta_map or {}).get(y, 0.0))

        ceil_pbs_pct = float(ceil_pbsntm.get(y, 3.8))
        ceil_edp_pct = float(ceil_edp.get(y, ceil_pbs_pct))

        if prev_net_primary_before_drm is None:
            # 2024 PBSNTM published values
            change_before_drm = float("nan")
            change_after_drm = float("nan")
            net_exp_growth_pct = 14.3
            ann_dev_pbs_mron = 0.0
            ann_dev_edp_mron = 0.0
        else:
            change_before_drm = net_primary_before_drm - prev_net_primary_before_drm
            change_after_drm = change_before_drm - drm_inc
            net_exp_growth_pct = (change_after_drm / prev_net_primary_before_drm) * 100.0
            allowed_pbs_mron = (ceil_pbs_pct / 100.0) * prev_net_primary_before_drm
            allowed_edp_mron = (ceil_edp_pct / 100.0) * prev_net_primary_before_drm
            # Positive deviation => spending ABOVE ceiling (breach pressure); negative => buffer / compliant
            ann_dev_pbs_mron = change_after_drm - allowed_pbs_mron
            ann_dev_edp_mron = change_after_drm - allowed_edp_mron
            cum_dev_pbsntm_mron += ann_dev_pbs_mron
            cum_dev_edp_mron += ann_dev_edp_mron

        prev_net_primary_before_drm = net_primary_before_drm

        ann_dev_pbs_pct_gdp = ann_dev_pbs_mron / gdp * 100.0
        cum_dev_pbs_pct_gdp = cum_dev_pbsntm_mron / gdp * 100.0
        ann_dev_edp_pct_gdp = ann_dev_edp_mron / gdp * 100.0
        cum_dev_edp_pct_gdp = cum_dev_edp_mron / gdp * 100.0

        rows.append(
            {
                "year": y,
                "CASH_SOLD_MRON": cash_sold,
                "ACCRUED_INT_ADJ_MRON": accrued_int_adj,
                "EU_SAFE_TIMING_ADJ_MRON": eu_safe_timing_adj,
                "PAYABLES_OTHER_ADJ_MRON": payables_adj,
                "CASH_TO_ESA_WEDGE_MRON": total_wedge,
                "CASH_TO_ESA_WEDGE_PCT_GDP": total_wedge / gdp * 100.0,
                "ESA_D41_MRON": esa_d41,
                "ESA_D41_PCT_GDP": esa_d41 / gdp * 100.0,
                "ESA_TE_MRON": esa_te,
                "ESA_TR_MRON": esa_tr,
                "ESA_B9_MRON": esa_b9,
                "ESA_B9_PCT_GDP": esa_b9_pct,
                "ESA_PRIMARY_B9_MRON": esa_prim_b9,
                "ESA_PRIMARY_B9_PCT_GDP": esa_prim_pct,
                "CAB_PCT_GDP": cab_pct,
                "SPB_PCT_GDP": spb_pct,
                "EU_TRANSFER_FUNDED_MRON": eu_funded_mron,
                "NAT_COFINANCING_MRON": nat_cofin_mron,
                "NET_PRIMARY_BEFORE_DRM_MRON": net_primary_before_drm,
                "DRM_INCREMENTAL_MRON": drm_inc,
                "NET_EXP_GROWTH_PCT": net_exp_growth_pct,
                "CEILING_PBSNTM_PCT": ceil_pbs_pct,
                "CEILING_EDP_PCT": ceil_edp_pct,
                "ANNUAL_DEV_PBSNTM_MRON": ann_dev_pbs_mron,
                "CUMUL_DEV_PBSNTM_MRON": cum_dev_pbsntm_mron,
                "ANNUAL_DEV_PBSNTM_PCT_GDP": ann_dev_pbs_pct_gdp,
                "CUMUL_DEV_PBSNTM_PCT_GDP": cum_dev_pbs_pct_gdp,
                "ANNUAL_DEV_EDP_MRON": ann_dev_edp_mron,
                "CUMUL_DEV_EDP_MRON": cum_dev_edp_mron,
                "ANNUAL_DEV_EDP_PCT_GDP": ann_dev_edp_pct_gdp,
                "CUMUL_DEV_EDP_PCT_GDP": cum_dev_edp_pct_gdp,
                "FLAG_CTRL_ACCT_ANNUAL_BREACH": bool(y >= 2025 and ann_dev_edp_pct_gdp > ann_thresh),
                "FLAG_CTRL_ACCT_CUMUL_BREACH": bool(y >= 2025 and cum_dev_edp_pct_gdp > cum_thresh),
            }
        )

    return pd.DataFrame(rows)
