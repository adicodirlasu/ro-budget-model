"""Module 5: Deficit Financing, Gross Financing Needs (GFN), Endogenous Spreads,
Sovereign-Bank Nexus, and Endogenous Cash Debt-Service Interest.

Links BGC Cash Balance (`SOLD`) and EU Loan execution (`PNRR_LOAN`, `SAFE_LOAN`) to a
5-instrument sovereign funding strategy, tracks maturing issuance cohorts, prices yields
from calibrated spread equations, tracks bank/Pillar II absorption, and returns
endogenous cash interest (`DOBANZI_ENDOGENOUS_MRON`) for fixed-point coupling with Module 3.
"""

from __future__ import annotations

from typing import Any
import pandas as pd


def _resolve_year_override(ov: dict[str, Any], key: str, year: int, default: float = 0.0) -> float:
    if key not in ov or ov[key] is None:
        return default
    val = ov[key]
    if isinstance(val, dict):
        return float(val.get(year, val.get(str(year), default)))
    return float(val)


def solve_financing_and_interest(
    bgc_df: pd.DataFrame,
    esa_df: pd.DataFrame,
    macro_df: pd.DataFrame,
    debt_pct_prev_iter: dict[int, float] | None,
    fin_cfg: dict[str, Any],
    cal_cfg: dict[str, Any],
    scenario_overrides: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Solve GFN, 5-instrument issuance, sovereign yields/spreads, nexus, and endogenous interest.

    Args:
        bgc_df: Annual BGC DataFrame (`year`, `SOLD`, `UE_PNRR_LOAN_EXP`, `SAFE_LOAN_EXP`, `DOBANZI`).
        esa_df: Output of `compute_esa_bridge_and_rules` (`year`, `ESA_B9_PCT_GDP`).
        macro_df: Macro DataFrame (`year`, `nominal_gdp_mron`, `cpi_avg_pct`, `eur_ron_avg`,
            `employees_growth_pct`, `gross_wage_growth_pct`).
        debt_pct_prev_iter: Optional `{year: EDP_GD_PCT_GDP}` from previous fixed-point iteration.
        fin_cfg: Parsed `config/financing_and_debt.yaml`.
        cal_cfg: Parsed `config/calibrated_parameters.yaml`.
        scenario_overrides: Optional shock dict:
            - `spread_shock_bps`: float or `{year: bps}` added to sovereign ASW spread
            - `buffer_change_override_mron`: `{year: mRON}` overriding baseline buffer change
            - `retail_override_mron`: `{year: mRON}`
            - `eurobond_share_override`: float overriding Eurobond residual market share

    Returns:
        DataFrame covering `[2026..end_year]` with GFN, redemptions, yields, 5 issuance channels,
        endogenous cash interest, treasury buffer, and bank-sovereign nexus metrics.
    """
    ov = scenario_overrides or {}
    init_cfg = fin_cfg["initial_debt_and_buffer"]
    mf_cfg = fin_cfg["mf_existing_debt_service_snapshot"]
    inst_cfg = fin_cfg["financing_instruments"]
    mkt_cfg = fin_cfg["market_benchmarks"]
    nexus_cfg = fin_cfg["sovereign_bank_nexus_and_pillar2"]

    sp_eq = cal_cfg["financing_and_markets"]["spread_equation_eur_10y_asw_bps"]["coefs"]
    cds_eq = cal_cfg["financing_and_markets"]["spread_equation_cds_5y_bps"]["coefs"]

    b_map = bgc_df.set_index("year").to_dict(orient="index")
    e_map = esa_df.set_index("year").to_dict(orient="index")
    m_map = macro_df.set_index("year").to_dict(orient="index")
    years = sorted([int(y) for y in b_map.keys() if int(y) >= 2026])

    mats = {k: int(v) for k, v in inst_cfg["maturities_years"].items()}
    post_snap_2026 = float(mf_cfg["aug2026_post_snapshot_share_2026"])
    intrayear_w = float(inst_cfg["intrayear_coupon_weight"])
    res_shares = dict(inst_cfg["market_residual_shares"])
    if "eurobond_share_override" in ov and ov["eurobond_share_override"] is not None:
        eb_tot = float(ov["eurobond_share_override"])
        dom_tot = max(0.05, 1.0 - eb_tot)
        tb_share = res_shares["DOMESTIC_RON_TBILLS"]
        res_shares = {
            "DOMESTIC_RON_TBILLS": tb_share,
            "DOMESTIC_RON_BONDS": max(0.0, dom_tot - tb_share),
            "EUROBONDS_EUR": eb_tot * 0.80,
            "EUROBONDS_USD": eb_tot * 0.20,
        }

    # Cohort tracker: list of dicts {issue_year, maturity_year, currency, principal_mron_orig_fx, fx_at_issue, rate_pct, inst}
    cohorts: list[dict[str, Any]] = []

    buffer_stock = float(init_cfg["treasury_buffer_2025_mron"])
    bank_assets_prev = float(nexus_cfg["bank_assets_2025_mron"])
    banks_ex_p2_gg = float(nexus_cfg["banks_ex_p2_gg_holdings_2026_q3_mron"])
    p2_share = float(nexus_cfg["domestic_absorption_weights"]["pillar2_share_of_transfers_in_gov_bonds"])
    p2_transfers = float(nexus_cfg["domestic_absorption_weights"]["pillar2_transfers_base_2025_mron"])
    banks_absorb_share = float(nexus_cfg["domestic_absorption_weights"]["banks_residual_domestic_bond_share"])

    debt_approx = float(init_cfg["debt_2025_mron"])
    rows: list[dict[str, Any]] = []

    for idx, y in enumerate(years):
        brow = b_map[y]
        erow = e_map[y]
        mrow = m_map[y]
        gdp = float(mrow["nominal_gdp_mron"])
        gdp_prev = float(m_map.get(y - 1, {}).get("nominal_gdp_mron", gdp / 1.07))
        cpi = float(mrow["cpi_avg_pct"])
        eur_ron = float(mrow["eur_ron_avg"])
        sold = float(brow["SOLD"])

        # 1. Existing MF debt service adjusted for FX drift vs MF Aug 2026 assumption
        snap_fx = float(mf_cfg["snapshot_eur_ron"].get(y, mf_cfg["snapshot_eur_ron"].get(str(y), eur_ron)))
        fx_ratio = eur_ron / snap_fx

        red_ex_int = float(mf_cfg["principal_internal_mron"].get(y, mf_cfg["principal_internal_mron"].get(str(y))))
        red_ex_ext = float(mf_cfg["principal_external_mron"].get(y, mf_cfg["principal_external_mron"].get(str(y)))) * fx_ratio
        int_ex_int = float(mf_cfg["interest_internal_mron"].get(y, mf_cfg["interest_internal_mron"].get(str(y))))
        int_ex_ext = float(mf_cfg["interest_external_mron"].get(y, mf_cfg["interest_external_mron"].get(str(y)))) * fx_ratio

        # 2. Maturing new cohorts issued in 2026..y-1 (adjusted for current FX if EUR/USD)
        red_new_ron = 0.0
        red_new_eur = 0.0
        red_new_usd = 0.0
        int_prior_cohorts = 0.0
        for c in cohorts:
            if y <= c["maturity_year"]:
                c_fx_mult = (eur_ron / c["fx_at_issue"]) if c["currency"] in ("EUR", "USD") else 1.0
                val_curr = c["principal_mron_orig_fx"] * c_fx_mult
                int_prior_cohorts += val_curr * (c["rate_pct"] / 100.0)
                if y == c["maturity_year"]:
                    if c["currency"] == "RON":
                        red_new_ron += val_curr
                    elif c["currency"] == "EUR":
                        red_new_eur += val_curr
                    else:
                        red_new_usd += val_curr

        red_new_total = red_new_ron + red_new_eur + red_new_usd
        red_total = red_ex_int + red_ex_ext + red_new_total

        # 3. Treasury buffer & GFN identity: GFN = -SOLD + REDEMPTIONS_TOTAL + BUFFER_CHANGE
        buf_ov = ov.get("buffer_change_override_mron") or {}
        if y in buf_ov or str(y) in buf_ov:
            buf_chg = float(buf_ov.get(y, buf_ov.get(str(y), 0.0)))
        else:
            buf_chg = float(init_cfg["buffer_change_baseline_mron"].get(y, init_cfg["buffer_change_baseline_mron"].get(str(y), 0.0)))
        buffer_stock = max(0.0, buffer_stock + buf_chg)

        raw_gfn = -sold + red_total + buf_chg
        gfn = max(0.0, raw_gfn)
        buffer_months_gfn = (buffer_stock / gfn * 12.0) if gfn > 0 else 12.0

        # 4. Endogenous Sovereign Spreads & Yield Curve
        debt_pct = float((debt_pct_prev_iter or {}).get(y, (debt_approx - sold + buf_chg) / gdp * 100.0))
        deficit_mag = max(0.0, -float(erow["ESA_B9_PCT_GDP"]))
        peer_cds = float(mkt_cfg["peer_cee_cds_5y_bps"].get(y, mkt_cfg["peer_cee_cds_5y_bps"].get(str(y))))
        eur_irs_10y = float(mkt_cfg["eur_irs_10y_pct"].get(y, mkt_cfg["eur_irs_10y_pct"].get(str(y))))
        usd_sofr_10y = float(mkt_cfg["usd_sofr_10y_pct"].get(y, mkt_cfg["usd_sofr_10y_pct"].get(str(y))))

        sp_shock = _resolve_year_override(ov, "spread_shock_bps", y, 0.0)
        asw_10y_bps = (
            float(sp_eq["const"])
            + float(mkt_cfg["asw_10y_intercept_align_bps"])
            + float(sp_eq["PEER_CEE_CDS_5Y_AVG"]) * peer_cds
            + float(sp_eq["DEBT_FILL"]) * debt_pct
            + float(sp_eq["DEFICIT_MAG_PCT"]) * deficit_mag
            + float(sp_eq["RO_CPI_YOY"]) * cpi
            + sp_shock
        )
        asw_10y_bps = max(50.0, asw_10y_bps)

        cds_5y_bps = (
            float(cds_eq["const"])
            + float(mkt_cfg["cds_5y_intercept_align_bps"])
            + float(cds_eq["PEER_CEE_CDS_5Y_AVG"]) * peer_cds
            + float(cds_eq["DEBT_FILL"]) * debt_pct
            + float(cds_eq["DEFICIT_MAG_PCT"]) * deficit_mag
            + 0.85 * sp_shock
        )
        cds_5y_bps = max(35.0, cds_5y_bps)

        y_eur_10y = eur_irs_10y + asw_10y_bps / 100.0
        y_usd_10y = usd_sofr_10y + (float(mkt_cfg["usd_sofr_spread_multiplier"]) * asw_10y_bps) / 100.0
        ron_eur_diff = float(mkt_cfg["ron_eur_base_diff_bps"]) + float(mkt_cfg["ron_cpi_differential_slope_bps_per_pp"]) * max(0.0, cpi - 3.5)
        y_ron_10y = y_eur_10y + ron_eur_diff / 100.0
        y_ron_tbill = max(2.5, y_ron_10y - float(mkt_cfg["ron_tbill_discount_vs_10y_bps"]) / 100.0)
        y_concessional = eur_irs_10y + float(inst_cfg["concessional_spread_over_irs_bps"]) / 100.0
        y_retail = y_ron_10y + float(inst_cfg["retail_spread_over_ron_curve_bps"]) / 100.0

        # 5. Allocate GFN across the 5 financing channels (exact sum == gfn)
        conc_need = float(brow.get("UE_PNRR_LOAN_EXP", 0.0)) + float(brow.get("SAFE_LOAN_EXP", 0.0))
        iss_conc = min(conc_need, gfn)
        rem_after_conc = gfn - iss_conc

        ret_ov = ov.get("retail_override_mron") or {}
        if y in ret_ov or str(y) in ret_ov:
            ret_target = float(ret_ov.get(y, ret_ov.get(str(y))))
        else:
            ret_target = float(inst_cfg["retail_baseline_mron"].get(y, inst_cfg["retail_baseline_mron"].get(str(y))))
        ret_target = min(ret_target, float(inst_cfg["retail_hard_cap_mron"]))
        iss_retail = min(ret_target, rem_after_conc)

        mkt_rem = rem_after_conc - iss_retail
        iss_tbill = mkt_rem * float(res_shares["DOMESTIC_RON_TBILLS"])
        iss_bond_ron = mkt_rem * float(res_shares["DOMESTIC_RON_BONDS"])
        iss_eb_eur = mkt_rem * float(res_shares["EUROBONDS_EUR"])
        iss_eb_usd = mkt_rem * float(res_shares["EUROBONDS_USD"])

        # Adjust residual rounding to ensure exact float sum == gfn
        iss_sum = iss_conc + iss_retail + iss_tbill + iss_bond_ron + iss_eb_eur + iss_eb_usd
        iss_bond_ron += (gfn - iss_sum)

        # 6. Register net incremental cohorts for future redemptions & coupon payments
        # Note: in 2026, Jan-Aug (~66%) is already embedded in the Aug 2026 MF snapshot.
        cohort_scale = post_snap_2026 if y == 2026 else 1.0
        year_new_specs = [
            ("CONCESSIONAL_EU_LOANS", "EUR", iss_conc * cohort_scale, y_concessional),
            ("RETAIL_TEZAUR_FIDELIS", "RON", iss_retail * cohort_scale, y_retail),
            ("DOMESTIC_RON_TBILLS", "RON", iss_tbill * cohort_scale, y_ron_tbill),
            ("DOMESTIC_RON_BONDS", "RON", iss_bond_ron * cohort_scale, y_ron_10y),
            ("EUROBONDS_EUR", "EUR", iss_eb_eur * cohort_scale, y_eur_10y),
            ("EUROBONDS_USD", "USD", iss_eb_usd * cohort_scale, y_usd_10y),
        ]
        int_current_year = 0.0
        for inst_name, curr, amt, rate_pct in year_new_specs:
            int_current_year += amt * (rate_pct / 100.0) * intrayear_w
            if amt > 0.0:
                cohorts.append(
                    {
                        "inst": inst_name,
                        "issue_year": y,
                        "maturity_year": y + mats[inst_name],
                        "currency": curr,
                        "principal_mron_orig_fx": amt,
                        "fx_at_issue": eur_ron,
                        "rate_pct": rate_pct,
                    }
                )

        dobanzi_endog = int_ex_int + int_ex_ext + int_prior_cohorts + int_current_year

        # 7. Sovereign-Bank Nexus & Pillar II institutional absorption
        if y == 2026:
            bank_assets_t = float(nexus_cfg["bank_assets_2026_q3_mron"])
        else:
            bank_assets_t = bank_assets_prev * (gdp / gdp_prev)
        bank_assets_prev = bank_assets_t

        emp_g = float(mrow.get("employees_growth_pct", 0.5)) / 100.0
        wage_g = float(mrow.get("gross_wage_growth_pct", 5.0)) / 100.0
        p2_transfers = p2_transfers * (1.0 + emp_g) * (1.0 + wage_g)
        p2_net_demand = p2_transfers * p2_share

        # Net market RON bond+tbill issuance after domestic redemptions & Pillar II demand
        net_dom_mkt_ron = (iss_tbill + iss_bond_ron) - (red_ex_int * 0.80 + red_new_ron)
        if y >= 2027:
            banks_net_add = (net_dom_mkt_ron - p2_net_demand) * banks_absorb_share
            banks_ex_p2_gg = max(0.0, banks_ex_p2_gg + banks_net_add)
        banks_ex_p2_pct_assets = banks_ex_p2_gg / bank_assets_t * 100.0

        eurobond_total_mron = iss_eb_eur + iss_eb_usd
        eurobond_total_eur_bln = eurobond_total_mron / eur_ron / 1000.0

        # Track net currency issuance flows (gross iss - redemptions) for debt_dsa.py
        red_ron_total = red_ex_int + red_new_ron
        red_eur_total = red_ex_ext * 0.85 + red_new_eur
        red_usd_total = red_ex_ext * 0.15 + red_new_usd
        net_iss_ron = (iss_retail + iss_tbill + iss_bond_ron) - red_ron_total
        net_iss_eur = (iss_conc + iss_eb_eur) - red_eur_total
        net_iss_usd = iss_eb_usd - red_usd_total
        debt_approx = debt_approx - sold + buf_chg

        rows.append(
            {
                "year": y,
                "SOLD_CASH_MRON": sold,
                "BUFFER_CHANGE_MRON": buf_chg,
                "TREASURY_BUFFER_END_MRON": buffer_stock,
                "BUFFER_MONTHS_GFN": buffer_months_gfn,
                "REDEMPTIONS_EXISTING_MRON": red_ex_int + red_ex_ext,
                "REDEMPTIONS_NEW_COHORTS_MRON": red_new_total,
                "REDEMPTIONS_TOTAL_MRON": red_total,
                "GFN_MRON": gfn,
                "GFN_PCT_GDP": gfn / gdp * 100.0,
                "ISS_CONCESSIONAL_EU_MRON": iss_conc,
                "ISS_RETAIL_MRON": iss_retail,
                "ISS_DOM_RON_TBILLS_MRON": iss_tbill,
                "ISS_DOM_RON_BONDS_MRON": iss_bond_ron,
                "ISS_EUROBONDS_EUR_MRON": iss_eb_eur,
                "ISS_EUROBONDS_USD_MRON": iss_eb_usd,
                "EUROBOND_TOTAL_EUR_BLN": eurobond_total_eur_bln,
                "ISS_SUM_DIFF_MRON": gfn - (iss_conc + iss_retail + iss_tbill + iss_bond_ron + iss_eb_eur + iss_eb_usd),
                "NET_ISS_RON_MRON": net_iss_ron,
                "NET_ISS_EUR_MRON": net_iss_eur,
                "NET_ISS_USD_MRON": net_iss_usd,
                "ASW_10Y_EUR_BPS": asw_10y_bps,
                "CDS_5Y_BPS": cds_5y_bps,
                "RO_YIELD_EUR_10Y_PCT": y_eur_10y,
                "RO_YIELD_USD_10Y_PCT": y_usd_10y,
                "RO_YIELD_RON_10Y_PCT": y_ron_10y,
                "RO_YIELD_RON_TBILL_PCT": y_ron_tbill,
                "CONCESSIONAL_EUR_RATE_PCT": y_concessional,
                "INT_EXISTING_MRON": int_ex_int + int_ex_ext,
                "INT_NEW_COHORTS_MRON": int_prior_cohorts + int_current_year,
                "DOBANZI_ENDOGENOUS_MRON": dobanzi_endog,
                "DOBANZI_ENDOGENOUS_PCT_GDP": dobanzi_endog / gdp * 100.0,
                "PILLAR2_NET_DEMAND_MRON": p2_net_demand,
                "BANK_ASSETS_MRON": bank_assets_t,
                "BANKS_EX_P2_GG_HOLDINGS_MRON": banks_ex_p2_gg,
                "BANKS_EX_P2_PCT_ASSETS": banks_ex_p2_pct_assets,
            }
        )

    return pd.DataFrame(rows)
