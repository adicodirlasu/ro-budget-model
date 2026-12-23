"""Module 2: Structural BGC Cash Revenue Projection.

Projects the 10 mutually exclusive revenue streams that sum identically to `VENITURI`:
  - Core tax lines (`VEN_FISCALE`): `TVA`, `ACCIZE`, `IMPOZIT_PROFIT`, `IMPOZIT_VENIT`,
    `PROPRIETATE`, `ALTE_FISCALE`
  - Social contributions: `CONTRIBUTII`
  - Non-tax revenues: `VEN_NEFISCALE`
  - EU & Capital/Donations: `UE_COHESION_GRANT_REV`, `UE_PNRR_GRANT_REV`, `NON_EU_CAP_DON_REV`

Incorporates calibrated structural elasticities (`config/calibrated_parameters.yaml`),
macroeconomic tax bases (`config/macro_baseline.yaml`), and discrete statutory tax packages
(2025-2026 VAT rate hikes, dividend tax hikes, facility removals, IMCA sunset in 2027).
"""

from __future__ import annotations

from typing import Any
import pandas as pd


def _get_year_override(overrides: dict[str, Any], key: str, year: int, default: float = 0.0) -> float:
    """Resolve scalar or {year: val} policy override; returns default if absent."""
    if key not in overrides or overrides[key] is None:
        return default
    val = overrides[key]
    if isinstance(val, dict):
        return float(val.get(year, val.get(str(year), default)))
    return float(val)


def _effective_vat_rate(
    year: int,
    tax_cfg: dict[str, Any],
    vat_std_delta_pp: float = 0.0,
    vat_red_delta_pp: float = 0.0,
) -> float:
    """Compute effective statutory VAT rate accounting for 2025 mid-year hike & reduced-rate consolidation."""
    vat_cfg = tax_cfg.get("vat", {})
    std_2024 = float(vat_cfg.get("standard_rate_2024", 0.19))
    std_2025_h1 = float(vat_cfg.get("standard_rate_2025_h1", 0.19))
    std_2025_aug = float(vat_cfg.get("standard_rate_2025_from_aug", 0.21))
    std_2026 = float(vat_cfg.get("standard_rate_2026", 0.21))
    std_2027 = float(vat_cfg.get("standard_rate_2027", 0.21))

    # Effective weighted basket: pre-Aug 2025 (~65% standard, ~35% reduced avg ~8.5%);
    # post-Aug 2025 reduced rates consolidated from 5%/9% -> 11% and housing/HoReCa shifted (~68% std, ~32% at 11%).
    red_pre = 0.085
    red_post = float(vat_cfg.get("reduced_rate_from_aug_2025", 0.11))

    if year <= 2024:
        base_rate = 0.65 * std_2024 + 0.35 * red_pre
    elif year == 2025:
        h1_rate = 0.65 * std_2025_h1 + 0.35 * red_pre
        aug_rate = 0.68 * std_2025_aug + 0.32 * red_post
        base_rate = (7.0 / 12.0) * h1_rate + (5.0 / 12.0) * aug_rate
    elif year == 2026:
        base_rate = 0.68 * std_2026 + 0.32 * red_post
    else:
        base_rate = 0.68 * std_2027 + 0.32 * red_post

    return max(0.01, base_rate + 0.68 * (vat_std_delta_pp / 100.0) + 0.32 * (vat_red_delta_pp / 100.0))


def project_revenues(
    base_year_vals: dict[str, float],
    macro_df: pd.DataFrame,
    eu_df: pd.DataFrame,
    tax_cfg: dict[str, Any],
    cal_cfg: dict[str, Any],
    policy_overrides: dict[str, Any] | None = None,
    base_year: int = 2025,
) -> pd.DataFrame:
    """Project BGC cash revenues year-by-year from `base_year` forward across `macro_df` years.

    Args:
        base_year_vals: Realized component values for `base_year` (must include TVA, ACCIZE,
            IMPOZIT_PROFIT, IMPOZIT_VENIT, PROPRIETATE, ALTE_FISCALE, CONTRIBUTII, VEN_NEFISCALE).
        macro_df: Macro scenario DataFrame with `year`, `nominal_gdp_mron`, `private_consumption_real_pct`,
            `cpi_avg_pct`, `employees_growth_pct`, `gross_wage_growth_pct`, plus `gdp_growth_lag1` or
            previous year row so t-1 GDP growth is computed deterministically.
        eu_df: Output DataFrame from `project_eu_funds`.
        tax_cfg: Parsed `config/tax_parameters.yaml`.
        cal_cfg: Parsed `config/calibrated_parameters.yaml`.
        policy_overrides: Optional scenario/sensitivity levers:
            - `vat_standard_pp`: float or {year: pp} (e.g., 1.0 for +1 pp standard VAT from 2026/2027)
            - `vat_gap_reduction_pp`: float or {year: pp} additional compliance narrowing (+rev)
            - `cit_rate_pp`: float or {year: pp} change to statutory CIT rate (baseline 16%)
            - `pit_rate_pp`: float or {year: pp} change to statutory PIT rate (baseline 10%)
            - `keep_imca_2027`: bool (default False; True retains 0.5% turnover min tax in 2027+)
            - `dividend_rate_pp`: float or {year: pp} change relative to baseline dividend rate
            - `excise_discretionary_pct`: {year: pct} extra excise policy change
            - `rev_elasticity_override`: dict mapping line -> elasticity override
        base_year: Anchor year whose realized BGC figures are in `base_year_vals`.

    Returns:
        DataFrame with all projected revenue lines, `VEN_FISCALE`, and `VENITURI` for years >= base_year.
    """
    overrides = policy_overrides or {}
    el_cfg = cal_cfg["revenues"]["elasticities_structural"]
    el_ov = overrides.get("rev_elasticity_override", {})

    eps_tva = float(el_ov.get("TVA", el_cfg["TVA"]["model_default"]))
    eps_contr = float(el_ov.get("CONTRIBUTII", el_cfg["CONTRIBUTII"]["model_default"]))
    eps_pit = float(el_ov.get("IMPOZIT_VENIT", el_cfg["IMPOZIT_VENIT"]["model_default"]))
    eps_cit = float(el_ov.get("IMPOZIT_PROFIT", el_cfg["IMPOZIT_PROFIT"]["model_default"]))
    eps_acc = float(el_ov.get("ACCIZE", el_cfg["ACCIZE"].get("model_default", el_cfg["ACCIZE"]["model_default_volume"])))
    eps_nef = float(el_ov.get("VEN_NEFISCALE", el_cfg["VEN_NEFISCALE"]["model_default"]))

    # Normalized distributed-lag weights from Phase 2 CIT lag regression (t=1.482, t-1=0.205)
    cit_betas = el_cfg["IMPOZIT_PROFIT"].get("lag_betas", {"t": 1.482, "t_minus_1": 0.205})
    b_t = float(cit_betas.get("t", 1.482))
    b_tm1 = float(cit_betas.get("t_minus_1", 0.205))
    w_cit_t = b_t / (b_t + b_tm1)
    w_cit_tm1 = b_tm1 / (b_t + b_tm1)

    m_df = macro_df.sort_values("year").copy()
    m_df["nom_gdp_growth"] = m_df["nominal_gdp_mron"].pct_change()
    # Provide fallback t-1 nominal GDP growth if base_year is first row
    first_gdp_g = ((1.0 + m_df["real_gdp_growth_pct"] / 100.0) * (1.0 + m_df["gdp_deflator_pct"] / 100.0) - 1.0)
    m_df["nom_gdp_growth"] = m_df["nom_gdp_growth"].fillna(first_gdp_g)
    m_df["nom_gdp_growth_lag1"] = m_df["nom_gdp_growth"].shift(1).fillna(first_gdp_g)

    eu_map = eu_df.set_index("year").to_dict(orient="index")
    m_map = m_df.set_index("year").to_dict(orient="index")
    proj_years = sorted([int(y) for y in m_map.keys() if int(y) >= base_year])

    # Baseline statutory compliance & discrete policy increments by year
    # Derived transparently from enacted Fiscal Packages (OUG 156/2024, L141/2025, 2026 Budget)
    vat_gap_baseline = float(tax_cfg.get("vat", {}).get("compliance_gap_baseline", 0.30))
    vat_gap_step_pp_default = {2025: 0.0, 2026: 1.8, 2027: 0.4, 2028: 0.0, 2029: 0.0, 2030: 0.0, 2031: 0.0}
    contr_policy_pct_default = {2025: 1.2, 2026: 2.3, 2027: 0.5, 2028: 0.0, 2029: 0.0, 2030: 0.0, 2031: 0.0}
    pit_policy_pct_default = {2025: 10.5, 2026: 3.4, 2027: 0.0, 2028: 0.0, 2029: 0.0, 2030: 0.0, 2031: 0.0}
    cit_policy_pct_default = {2025: 1.5, 2026: 1.2, 2027: -2.5, 2028: 0.0, 2029: 0.0, 2030: 0.0, 2031: 0.0}
    accize_policy_pct_default = {2025: -0.5, 2026: -4.5, 2027: 0.5, 2028: 0.5, 2029: 0.0, 2030: 0.0, 2031: 0.0}
    nef_policy_pct_default = {2025: 5.5, 2026: -9.5, 2027: 1.5, 2028: 0.0, 2029: 0.0, 2030: 0.0, 2031: 0.0}
    prop_policy_pct_default = {2025: 10.0, 2026: 28.0, 2027: 2.0, 2028: 0.0, 2029: 0.0, 2030: 0.0, 2031: 0.0}

    rows: list[dict[str, float | int]] = []
    prev: dict[str, float] = {}
    prev_vat_rate = _effective_vat_rate(base_year, tax_cfg, 0.0, 0.0)
    prev_gap = vat_gap_baseline
    prev_pit_lvl_pp = 0.0
    prev_cit_lvl_pp = 0.0
    prev_sc_lvl_pp = 0.0
    prev_div_lvl_pp = 0.0
    prev_exc_lvl_pct = 0.0
    prev_prop_lvl_pct = 0.0

    for y in proj_years:
        mrow = m_map[y]
        eurow = eu_map[y]
        gdp = float(mrow["nominal_gdp_mron"])

        if y == base_year:
            cur = {
                "TVA": float(base_year_vals["TVA"]),
                "ACCIZE": float(base_year_vals["ACCIZE"]),
                "IMPOZIT_PROFIT": float(base_year_vals["IMPOZIT_PROFIT"]),
                "IMPOZIT_VENIT": float(base_year_vals["IMPOZIT_VENIT"]),
                "PROPRIETATE": float(base_year_vals["PROPRIETATE"]),
                "ALTE_FISCALE": float(base_year_vals["ALTE_FISCALE"]),
                "CONTRIBUTII": float(base_year_vals["CONTRIBUTII"]),
                "VEN_NEFISCALE": float(base_year_vals["VEN_NEFISCALE"]),
            }
        else:
            mw_g = _get_year_override(overrides, "min_wage_hike_pct", y, 0.0) / 100.0
            c_real = float(mrow["private_consumption_real_pct"]) / 100.0 + 0.06 * mw_g
            gfcf_real = float(mrow.get("gfcf_real_pct", 0.0)) / 100.0
            cpi = float(mrow["cpi_avg_pct"]) / 100.0 + 0.08 * mw_g
            defl = float(mrow["gdp_deflator_pct"]) / 100.0
            nom_cons_g = (1.0 + c_real) * (1.0 + cpi) - 1.0
            nom_gfcf_g = (1.0 + gfcf_real) * (1.0 + defl) - 1.0
            vat_base_g = 0.75 * nom_cons_g + 0.25 * nom_gfcf_g

            emp_g = float(mrow["employees_growth_pct"]) / 100.0
            wage_g = float(mrow["gross_wage_growth_pct"]) / 100.0
            wage_bill_g = (1.0 + emp_g) * (1.0 + wage_g) - 1.0 + 0.21 * mw_g

            nom_gdp_g = float(mrow["nom_gdp_growth"])
            nom_gdp_g_lag1 = float(mrow["nom_gdp_growth_lag1"])

            # 1. TVA: calibrated domestic absorption base (0.75*HH_CONS + 0.25*GFCF) + VAT std/reduced rate + gap shift
            vat_pp = _get_year_override(overrides, "vat_standard_pp", y, 0.0)
            vat_red_pp = _get_year_override(overrides, "vat_reduced_pp", y, 0.0)
            cur_vat_rate = _effective_vat_rate(y, tax_cfg, vat_pp, vat_red_pp)
            rate_mult = cur_vat_rate / prev_vat_rate

            gap_step = vat_gap_step_pp_default.get(y, 0.0) + _get_year_override(overrides, "vat_gap_reduction_pp", y, 0.0)
            cur_gap = max(0.10, prev_gap - gap_step / 100.0)
            compliance_mult = (1.0 - cur_gap) / (1.0 - prev_gap)

            tva_val = prev["TVA"] * (1.0 + eps_tva * vat_base_g) * rate_mult * compliance_mult
            prev_vat_rate = cur_vat_rate
            prev_gap = cur_gap

            # 2. ACCIZE: volume elasticity on real consumption + statutory CPI indexation + policy adj + one-time level shift
            cur_exc_lvl_pct = _get_year_override(overrides, "excise_level_shift_pct", y, 0.0)
            exc_lvl_mult = (1.0 + cur_exc_lvl_pct / 100.0) / (1.0 + prev_exc_lvl_pct / 100.0)
            prev_exc_lvl_pct = cur_exc_lvl_pct
            acc_pol = (accize_policy_pct_default.get(y, 0.0) + _get_year_override(overrides, "excise_discretionary_pct", y, 0.0)) / 100.0
            acc_val = prev["ACCIZE"] * (1.0 + eps_acc * c_real) * (1.0 + cpi) * (1.0 + acc_pol) * exc_lvl_mult

            # 3. CONTRIBUTII: aggregate wage bill elasticity + base-broadening / CAS-CASS statutory level shift
            cur_sc_lvl_pp = _get_year_override(overrides, "cas_cass_rate_level_pp", y, 0.0)
            sc_lvl_mult = max(0.10, (0.35 + cur_sc_lvl_pp / 100.0) / (0.35 + prev_sc_lvl_pp / 100.0))
            prev_sc_lvl_pp = cur_sc_lvl_pp
            contr_pol = (contr_policy_pct_default.get(y, 0.0) + _get_year_override(overrides, "social_contrib_policy_pct", y, 0.0)) / 100.0
            contr_val = prev["CONTRIBUTII"] * (1.0 + eps_contr * wage_bill_g) * (1.0 + contr_pol) * sc_lvl_mult

            # 4. IMPOZIT_VENIT: wage bill elasticity + dividend/PIT policy multipliers + statutory level shifts
            pit_std = float(tax_cfg.get("income_and_corporate", {}).get("pit_standard_rate", 0.10))
            pit_pp = _get_year_override(overrides, "pit_rate_pp", y, 0.0)
            pit_rate_mult = (pit_std + pit_pp / 100.0) / pit_std if pit_pp != 0.0 else 1.0
            cur_pit_lvl_pp = _get_year_override(overrides, "pit_statutory_level_pp", y, 0.0)
            pit_lvl_mult = max(0.10, (0.10 + cur_pit_lvl_pp / 100.0) / (0.10 + prev_pit_lvl_pp / 100.0))
            prev_pit_lvl_pp = cur_pit_lvl_pp
            cur_div_lvl_pp = _get_year_override(overrides, "dividend_statutory_level_pp", y, 0.0)
            div_lvl_mult = 1.0 + 0.09 * ((0.16 + cur_div_lvl_pp / 100.0) / (0.16 + prev_div_lvl_pp / 100.0) - 1.0)
            prev_div_lvl_pp = cur_div_lvl_pp
            div_pp = _get_year_override(overrides, "dividend_rate_pp", y, 0.0)
            pit_pol = (pit_policy_pct_default.get(y, 0.0) + div_pp * 0.45) / 100.0
            pit_val = prev["IMPOZIT_VENIT"] * (1.0 + eps_pit * wage_bill_g) * (1.0 + pit_pol) * pit_rate_mult * pit_lvl_mult * div_lvl_mult

            # 5. IMPOZIT_PROFIT: distributed-lag GOS/GDP elasticity + IMCA sunset / CIT rate override + min wage ULC squeeze
            cit_std = float(tax_cfg.get("income_and_corporate", {}).get("cit_standard_rate", 0.16))
            cit_pp = _get_year_override(overrides, "cit_rate_pp", y, 0.0)
            cit_rate_mult = (cit_std + cit_pp / 100.0) / cit_std if cit_pp != 0.0 else 1.0
            cur_cit_lvl_pp = _get_year_override(overrides, "cit_statutory_level_pp", y, 0.0)
            cit_lvl_mult = max(0.10, (0.16 + cur_cit_lvl_pp / 100.0) / (0.16 + prev_cit_lvl_pp / 100.0))
            prev_cit_lvl_pp = cur_cit_lvl_pp
            cit_pol_pct = cit_policy_pct_default.get(y, 0.0)
            if y == 2027 and bool(overrides.get("keep_imca_2027", False)):
                cit_pol_pct = 0.0
            cit_base_g = w_cit_t * nom_gdp_g + w_cit_tm1 * nom_gdp_g_lag1
            cit_val = prev["IMPOZIT_PROFIT"] * (1.0 + eps_cit * cit_base_g) * (1.0 + cit_pol_pct / 100.0) * cit_rate_mult * cit_lvl_mult * (1.0 - 0.06 * mw_g)

            # 6. PROPRIETATE: CPI + 2026 local property tax revaluation jump + optional level shift
            cur_prop_lvl_pct = _get_year_override(overrides, "property_nontax_level_pct", y, 0.0)
            prop_lvl_mult = (1.0 + cur_prop_lvl_pct / 100.0) / (1.0 + prev_prop_lvl_pct / 100.0)
            prev_prop_lvl_pct = cur_prop_lvl_pct
            prop_pol = prop_policy_pct_default.get(y, 0.0) / 100.0
            prop_val = prev["PROPRIETATE"] * (1.0 + cpi) * (1.0 + prop_pol) * prop_lvl_mult

            # 7. ALTE_FISCALE: customs/gambling/resource taxes tracking nominal GDP * 0.85
            alte_fisc_val = prev["ALTE_FISCALE"] * (1.0 + 0.85 * nom_gdp_g)

            # 8. VEN_NEFISCALE: structural royalties/fees elasticity + SOE dividend normalization + optional level shift
            nef_pol = (nef_policy_pct_default.get(y, 0.0) + _get_year_override(overrides, "nontax_policy_pct", y, 0.0)) / 100.0
            nef_val = prev["VEN_NEFISCALE"] * (1.0 + eps_nef * nom_gdp_g) * (1.0 + nef_pol) * prop_lvl_mult

            cur = {
                "TVA": tva_val,
                "ACCIZE": acc_val,
                "IMPOZIT_PROFIT": cit_val,
                "IMPOZIT_VENIT": pit_val,
                "PROPRIETATE": prop_val,
                "ALTE_FISCALE": alte_fisc_val,
                "CONTRIBUTII": contr_val,
                "VEN_NEFISCALE": nef_val,
            }

        prev = dict(cur)

        ue_coh_rev = float(eurow["UE_COHESION_GRANT_REV"])
        ue_pnrr_rev = float(eurow["UE_PNRR_GRANT_REV"])
        non_eu_cap = float(eurow["NON_EU_CAP_DON_REV"])

        ven_fiscale = (
            cur["TVA"]
            + cur["ACCIZE"]
            + cur["IMPOZIT_PROFIT"]
            + cur["IMPOZIT_VENIT"]
            + cur["PROPRIETATE"]
            + cur["ALTE_FISCALE"]
        )
        venituri = (
            ven_fiscale
            + cur["CONTRIBUTII"]
            + cur["VEN_NEFISCALE"]
            + ue_coh_rev
            + ue_pnrr_rev
            + non_eu_cap
        )

        rows.append(
            {
                "year": y,
                "TVA": cur["TVA"],
                "ACCIZE": cur["ACCIZE"],
                "IMPOZIT_PROFIT": cur["IMPOZIT_PROFIT"],
                "IMPOZIT_VENIT": cur["IMPOZIT_VENIT"],
                "PROPRIETATE": cur["PROPRIETATE"],
                "ALTE_FISCALE": cur["ALTE_FISCALE"],
                "VEN_FISCALE": ven_fiscale,
                "CONTRIBUTII": cur["CONTRIBUTII"],
                "VEN_NEFISCALE": cur["VEN_NEFISCALE"],
                "UE_COHESION_GRANT_REV": ue_coh_rev,
                "UE_PNRR_GRANT_REV": ue_pnrr_rev,
                "NON_EU_CAP_DON_REV": non_eu_cap,
                "VENITURI": venituri,
                "VENITURI_PCT_GDP": venituri / gdp * 100.0,
                "VEN_FISCALE_PCT_GDP": ven_fiscale / gdp * 100.0,
                "TVA_PCT_GDP": cur["TVA"] / gdp * 100.0,
                "CONTRIBUTII_PCT_GDP": cur["CONTRIBUTII"] / gdp * 100.0,
            }
        )

    return pd.DataFrame(rows)
