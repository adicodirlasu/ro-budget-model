"""Module 4: EU Funds & Supranational Financing Flows (Cohesion, PNRR Grants, PNRR Loans, SAFE).

Strict accounting rules enforced:
- EU Grants (Cohesion/Modernization & PNRR Grant): reimbursed portion enters BOTH revenues
  (`UE_COHESION_GRANT_REV`, `UE_PNRR_GRANT_REV`) and expenditures; national cofinancing and
  reimbursement lags impact only expenditures (`UE_NATIONAL_COFIN_AND_LAG`).
- EU Concessional Loans (PNRR Loan & SAFE Loan): expenditures ONLY (`UE_PNRR_LOAN_EXP`,
  `SAFE_LOAN_EXP`), zero entry in BGC revenues => 1:1 deficit impact.
"""

from __future__ import annotations

from typing import Any
import pandas as pd


def _resolve_year_override(override: Any, year: int, default: float = 1.0) -> float:
    """Resolve scalar or year-keyed override value."""
    if override is None:
        return default
    if isinstance(override, dict):
        return float(override.get(year, override.get(str(year), default)))
    return float(override)


def project_eu_funds(
    years: list[int],
    eu_cfg: dict[str, Any],
    macro_df: pd.DataFrame,
    policy_overrides: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Project annual EU funds revenues, expenditures, and net BGC deficit impact.

    Args:
        years: Ordered list of calendar years to include.
        eu_cfg: Parsed dictionary from `config/eu_funds.yaml`.
        macro_df: Macro DataFrame indexed or containing `year` and `nominal_gdp_mron`.
        policy_overrides: Optional shock multipliers or additive shocks for scenario testing:
            - `eu_cohesion_mult`: scalar or {year: mult} scaling Cohesion FEN rev & exp
            - `pnrr_grant_mult`: scalar or {year: mult} scaling PNRR grant rev & exp
            - `pnrr_loan_mult`: scalar or {year: mult} scaling PNRR loan expenditure
            - `safe_loan_mult`: scalar or {year: mult} scaling SAFE defense loan expenditure
            - `eu_reimbursement_rate_override`: optional {year: float} overriding cohesion rev/exp ratio
            - `eu_grant_matched_shock_mron`: optional {year: float} adding matched 100% grant exp+rev
            - `eu_loan_shock_mron`: optional {year: float} adding loan-funded expenditure (0 rev)

    Returns:
        DataFrame indexed by `year` (with `year` column) containing all EU revenue/expenditure flows.
    """
    overrides = policy_overrides or {}
    sched = eu_cfg.get("annual_schedule_mron", {})
    gdp_map = (
        macro_df.set_index("year")["nominal_gdp_mron"].to_dict()
        if "year" in macro_df.columns
        else macro_df["nominal_gdp_mron"].to_dict()
    )

    rows: list[dict[str, float | int]] = []
    for y in years:
        entry = sched.get(y) or sched.get(str(y))
        if entry is None:
            raise KeyError(f"Missing EU schedule entry for year {y} in config/eu_funds.yaml")

        m_coh = _resolve_year_override(overrides.get("eu_cohesion_mult"), y, 1.0)
        m_pgr = _resolve_year_override(overrides.get("pnrr_grant_mult"), y, 1.0)
        m_pln = _resolve_year_override(overrides.get("pnrr_loan_mult"), y, 1.0)
        m_safe = _resolve_year_override(overrides.get("safe_loan_mult"), y, 1.0)
        matched_shock = _resolve_year_override(overrides.get("eu_grant_matched_shock_mron"), y, 0.0)
        loan_shock = _resolve_year_override(overrides.get("eu_loan_shock_mron"), y, 0.0)

        coh_exp = float(entry["cohesion_fen_exp"]) * m_coh + matched_shock
        if "eu_reimbursement_rate_override" in overrides:
            reimb = _resolve_year_override(overrides.get("eu_reimbursement_rate_override"), y, 0.80)
            coh_rev = coh_exp * reimb
        else:
            coh_rev = float(entry["cohesion_eu_rev"]) * m_coh + matched_shock

        pnrr_gr_exp = float(entry["pnrr_grant_exp"]) * m_pgr
        pnrr_gr_rev = float(entry["pnrr_grant_rev"]) * m_pgr
        pnrr_ln_exp = float(entry["pnrr_loan_exp"]) * m_pln + loan_shock
        safe_ln_exp = float(entry["safe_loan_exp"]) * m_safe
        non_eu_cap_don_rev = float(entry["non_eu_cap_don_rev"])

        eu_total_grant_rev = coh_rev + pnrr_gr_rev
        eu_grant_exp_total = coh_exp + pnrr_gr_exp
        eu_nat_cofin_lag = eu_grant_exp_total - eu_total_grant_rev
        eu_loan_exp_total = pnrr_ln_exp + safe_ln_exp
        eu_total_exp = eu_grant_exp_total + eu_loan_exp_total
        # Positive means net surplus contribution; negative means net deficit widening
        eu_net_deficit_impact = eu_total_grant_rev - eu_total_exp

        gdp = float(gdp_map[y])
        rows.append(
            {
                "year": int(y),
                "UE_COHESION_GRANT_REV": coh_rev,
                "UE_PNRR_GRANT_REV": pnrr_gr_rev,
                "NON_EU_CAP_DON_REV": non_eu_cap_don_rev,
                "UE_TOTAL_GRANT_REV": eu_total_grant_rev,
                "UE_FEN_EXP": coh_exp,
                "UE_PNRR_GRANT_EXP": pnrr_gr_exp,
                "UE_PNRR_LOAN_EXP": pnrr_ln_exp,
                "SAFE_LOAN_EXP": safe_ln_exp,
                "UE_GRANT_EXP_TOTAL": eu_grant_exp_total,
                "UE_NATIONAL_COFIN_AND_LAG": eu_nat_cofin_lag,
                "UE_LOAN_EXP_TOTAL": eu_loan_exp_total,
                "UE_TOTAL_EXP": eu_total_exp,
                "UE_NET_DEFICIT_IMPACT": eu_net_deficit_impact,
                "UE_TOTAL_GRANT_REV_PCT_GDP": eu_total_grant_rev / gdp * 100.0,
                "UE_TOTAL_EXP_PCT_GDP": eu_total_exp / gdp * 100.0,
                "UE_NET_DEFICIT_IMPACT_PCT_GDP": eu_net_deficit_impact / gdp * 100.0,
            }
        )

    return pd.DataFrame(rows)
