"""Module 3: Structural BGC Cash Expenditure Projection.

Projects the 12 mutually exclusive cash expenditure lines that sum identically to `CHELTUIELI`:
  1. `PERSONAL`: driven by public headcount growth * public average wage growth
  2. `BUNURI_SERVICII`: driven by CPI inflation * real volume/efficiency factor
  3. `DOBANZI`: exogenous provisional schedule in Phase 3, or endogenous `interest_override` from Module 5/6
  4. `SUBVENTII`: energy-cap unwind + baseline subsidies trajectory
  5. `ASISTENTA_SOCIALA`: decomposed into `PENSII_TOTAL` (68% share; VPR indexation switch `capped_pbsntm`
     vs `statutory_l360` * demographic 65+ cohort growth * recalculation carryover) + `ALTE_PRESTATII_SOCIALE` (32%)
  6. `CAPITAL`: national-budget capex trajectory
  7-10. EU Expenditures from `eu_df`: `UE_FEN_EXP`, `UE_PNRR_GRANT_EXP`, `UE_PNRR_LOAN_EXP`, `SAFE_LOAN_EXP`
  11-12. `ALTE_TRANSFERURI`, `ALTE_CHELTUIELI_NET`
"""

from __future__ import annotations

from typing import Any
import pandas as pd


def _cfg_year_val(mapping: dict[Any, float], year: int, default: float = 0.0) -> float:
    return float(mapping.get(year, mapping.get(str(year), default)))


def _override_year_val(overrides: dict[str, Any], key: str, year: int) -> float | None:
    if key not in overrides or overrides[key] is None:
        return None
    val = overrides[key]
    if isinstance(val, dict):
        if year in val:
            return float(val[year])
        if str(year) in val:
            return float(val[str(year)])
        return None
    return float(val)


def project_expenditures(
    base_year_vals: dict[str, float],
    macro_df: pd.DataFrame,
    eu_df: pd.DataFrame,
    exp_cfg: dict[str, Any],
    demo_df: pd.DataFrame,
    interest_override: dict[int, float] | None = None,
    policy_overrides: dict[str, Any] | None = None,
    base_year: int = 2025,
) -> pd.DataFrame:
    """Project BGC cash expenditures year-by-year from `base_year` forward across `macro_df` years.

    Args:
        base_year_vals: Realized component values for `base_year` (PERSONAL, BUNURI_SERVICII, DOBANZI,
            SUBVENTII, ASISTENTA_SOCIALA, CAPITAL, ALTE_TRANSFERURI, ALTE_CHELTUIELI_NET).
        macro_df: Macro DataFrame containing `year`, `nominal_gdp_mron`, `cpi_avg_pct`.
        eu_df: Output DataFrame from `project_eu_funds`.
        exp_cfg: Parsed `config/expenditure_rules.yaml`.
        demo_df: Demographics DataFrame (`An`, `POP_65_PLUS`).
        interest_override: Optional `{year: interest_mron}` replacing provisional Phase 3 interest.
        policy_overrides: Optional policy scenario knobs:
            - `pension_mode`: `"capped_pbsntm"` (default) or `"statutory_l360"`
            - `vpr_growth_override_pct`: `{year: float}` or scalar overriding VPR annual growth
            - `public_wage_growth_override_pct`: `{year: float}` or scalar
            - `public_employment_growth_override_pct`: `{year: float}` or scalar
            - `capital_growth_override_pct`: `{year: float}` or scalar
            - `bunuri_real_growth_override_pct`: `{year: float}` or scalar
        base_year: Anchor year whose realized BGC figures are in `base_year_vals`.

    Returns:
        DataFrame with all projected expenditure lines and exact `CHELTUIELI` total.
    """
    overrides = policy_overrides or {}
    pension_mode = str(overrides.get("pension_mode", exp_cfg["asistenta_sociala"]["pension_mode"]))
    vpr_table = exp_cfg["asistenta_sociala"]["vpr_growth_pct"][pension_mode]
    pension_share = float(exp_cfg["metadata"].get("pension_share_of_social_base", 0.68))

    # Build demographic 65+ growth index
    d_df = demo_df.sort_values("An").copy()
    d_df["pop65_growth"] = d_df["POP_65_PLUS"].pct_change().fillna(0.0)
    pop65_g_map = d_df.set_index("An")["pop65_growth"].to_dict()

    m_map = macro_df.set_index("year").to_dict(orient="index")
    eu_map = eu_df.set_index("year").to_dict(orient="index")
    prov_interest = exp_cfg["interest_provisional_phase3"]["provisional_mron"]
    int_ov = interest_override or {}

    proj_years = sorted([int(y) for y in m_map.keys() if int(y) >= base_year])

    rows: list[dict[str, float | int | str]] = []
    prev: dict[str, float] = {}
    prev_other_soc_lvl = 0.0
    prev_bs_sub_lvl = 0.0
    prev_cap_lvl = 0.0

    for y in proj_years:
        mrow = m_map[y]
        eurow = eu_map[y]
        gdp = float(mrow["nominal_gdp_mron"])
        cpi = float(mrow["cpi_avg_pct"]) / 100.0

        # Resolve interest (explicit override takes precedence, else provisional Phase 3)
        if y in int_ov:
            dobanzi = float(int_ov[y])
        elif str(y) in int_ov:
            dobanzi = float(int_ov[str(y)])
        else:
            dobanzi = _cfg_year_val(prov_interest, y)

        if y == base_year:
            asist_base = float(base_year_vals["ASISTENTA_SOCIALA"])
            pensii = asist_base * pension_share
            alte_soc = asist_base * (1.0 - pension_share)
            cur = {
                "PERSONAL": float(base_year_vals["PERSONAL"]),
                "BUNURI_SERVICII": float(base_year_vals["BUNURI_SERVICII"]),
                "DOBANZI": float(base_year_vals["DOBANZI"]) if y not in int_ov else dobanzi,
                "SUBVENTII": float(base_year_vals["SUBVENTII"]),
                "PENSII_TOTAL": pensii,
                "ALTE_PRESTATII_SOCIALE": alte_soc,
                "ASISTENTA_SOCIALA": asist_base,
                "CAPITAL": float(base_year_vals["CAPITAL"]),
                "ALTE_TRANSFERURI": float(base_year_vals["ALTE_TRANSFERURI"]),
                "ALTE_CHELTUIELI_NET": float(base_year_vals["ALTE_CHELTUIELI_NET"]),
            }
        else:
            mw_g = (_override_year_val(overrides, "min_wage_hike_pct", y) or 0.0) / 100.0
            cpi_eff = cpi + 0.08 * mw_g

            # 1. PERSONAL = headcount growth * public wage growth * min-wage lower-grid compression (L153/2017)
            emp_g_ov = _override_year_val(overrides, "public_employment_growth_override_pct", y)
            emp_d = _override_year_val(overrides, "public_emp_delta_pp", y) or 0.0
            emp_g = ((emp_g_ov if emp_g_ov is not None else _cfg_year_val(exp_cfg["personal"]["public_employment_growth_pct"], y)) + emp_d) / 100.0
            wage_g_ov = _override_year_val(overrides, "public_wage_growth_override_pct", y)
            wage_d = _override_year_val(overrides, "public_wage_delta_pp", y) or 0.0
            wage_g = ((wage_g_ov if wage_g_ov is not None else _cfg_year_val(exp_cfg["personal"]["public_wage_growth_pct"], y)) + wage_d) / 100.0
            personal_val = prev["PERSONAL"] * (1.0 + emp_g) * (1.0 + wage_g) * (1.0 + 0.14 * mw_g)

            # 2. BUNURI_SERVICII = CPI * real volume/efficiency factor * optional one-time level shift
            cur_bs_sub_lvl = _override_year_val(overrides, "bunuri_subventii_level_pct", y) or 0.0
            bs_sub_mult = (1.0 + cur_bs_sub_lvl / 100.0) / (1.0 + prev_bs_sub_lvl / 100.0)
            prev_bs_sub_lvl = cur_bs_sub_lvl

            bs_real_ov = _override_year_val(overrides, "bunuri_real_growth_override_pct", y)
            bs_real = (bs_real_ov if bs_real_ov is not None else _cfg_year_val(exp_cfg["bunuri_servicii"]["real_volume_growth_pct"], y)) / 100.0
            bs_val = prev["BUNURI_SERVICII"] * (1.0 + cpi_eff) * (1.0 + bs_real) * bs_sub_mult

            # 3. SUBVENTII
            sub_g = _cfg_year_val(exp_cfg["subventii"]["annual_growth_pct"], y) / 100.0
            sub_val = prev["SUBVENTII"] * (1.0 + sub_g) * bs_sub_mult

            # 4. ASISTENTA_SOCIALA = PENSII_TOTAL + ALTE_PRESTATII_SOCIALE
            vpr_ov = _override_year_val(overrides, "vpr_growth_override_pct", y)
            vpr_d = _override_year_val(overrides, "vpr_delta_pp", y) or 0.0
            vpr_g = ((vpr_ov if vpr_ov is not None else _cfg_year_val(vpr_table, y)) + vpr_d) / 100.0
            carry_g = _cfg_year_val(exp_cfg["asistenta_sociala"]["pension_base_carryover_or_drift_pct"], y) / 100.0
            pop65_g = float(pop65_g_map.get(y, 0.0))
            # Dampen negative demographic fluctuation to net pensioner cohort stickiness (+0.3x positive / 0.5x dip)
            demo_factor = 1.0 + pop65_g * 0.5
            pensii_val = prev["PENSII_TOTAL"] * (1.0 + vpr_g) * demo_factor * (1.0 + carry_g)

            cur_other_soc_lvl = _override_year_val(overrides, "other_social_level_pct", y) or 0.0
            other_soc_mult = (1.0 + cur_other_soc_lvl / 100.0) / (1.0 + prev_other_soc_lvl / 100.0)
            prev_other_soc_lvl = cur_other_soc_lvl
            other_soc_real = _cfg_year_val(exp_cfg["asistenta_sociala"]["other_social_real_growth_pct"], y) / 100.0
            alte_soc_val = prev["ALTE_PRESTATII_SOCIALE"] * (1.0 + cpi_eff) * (1.0 + other_soc_real) * other_soc_mult
            asist_val = pensii_val + alte_soc_val

            # 5. CAPITAL (national budget capex)
            cur_cap_lvl = _override_year_val(overrides, "capital_level_pct", y) or 0.0
            cap_lvl_mult = (1.0 + cur_cap_lvl / 100.0) / (1.0 + prev_cap_lvl / 100.0)
            prev_cap_lvl = cur_cap_lvl
            cap_ov = _override_year_val(overrides, "capital_growth_override_pct", y)
            cap_g = (cap_ov if cap_ov is not None else _cfg_year_val(exp_cfg["capital"]["nominal_growth_pct"], y)) / 100.0
            cap_val = prev["CAPITAL"] * (1.0 + cap_g) * cap_lvl_mult

            # 6. ALTE_TRANSFERURI & ALTE_CHELTUIELI_NET
            tr_g = _cfg_year_val(exp_cfg["other_expenditures"]["alte_transferuri_growth_pct"], y) / 100.0
            ch_g = _cfg_year_val(exp_cfg["other_expenditures"]["alte_cheltuieli_net_growth_pct"], y) / 100.0
            alte_tr_val = prev["ALTE_TRANSFERURI"] * (1.0 + tr_g)
            alte_ch_val = prev["ALTE_CHELTUIELI_NET"] * (1.0 + ch_g)

            cur = {
                "PERSONAL": personal_val,
                "BUNURI_SERVICII": bs_val,
                "DOBANZI": dobanzi,
                "SUBVENTII": sub_val,
                "PENSII_TOTAL": pensii_val,
                "ALTE_PRESTATII_SOCIALE": alte_soc_val,
                "ASISTENTA_SOCIALA": asist_val,
                "CAPITAL": cap_val,
                "ALTE_TRANSFERURI": alte_tr_val,
                "ALTE_CHELTUIELI_NET": alte_ch_val,
            }

        prev = dict(cur)

        ue_fen = float(eurow["UE_FEN_EXP"])
        ue_pnrr_gr = float(eurow["UE_PNRR_GRANT_EXP"])
        ue_pnrr_ln = float(eurow["UE_PNRR_LOAN_EXP"])
        safe_ln = float(eurow["SAFE_LOAN_EXP"])

        cheltuieli = (
            cur["PERSONAL"]
            + cur["BUNURI_SERVICII"]
            + cur["DOBANZI"]
            + cur["SUBVENTII"]
            + cur["ASISTENTA_SOCIALA"]
            + cur["CAPITAL"]
            + ue_fen
            + ue_pnrr_gr
            + ue_pnrr_ln
            + safe_ln
            + cur["ALTE_TRANSFERURI"]
            + cur["ALTE_CHELTUIELI_NET"]
        )

        rows.append(
            {
                "year": y,
                "pension_mode": pension_mode,
                "PERSONAL": cur["PERSONAL"],
                "BUNURI_SERVICII": cur["BUNURI_SERVICII"],
                "DOBANZI": cur["DOBANZI"],
                "SUBVENTII": cur["SUBVENTII"],
                "PENSII_TOTAL": cur["PENSII_TOTAL"],
                "ALTE_PRESTATII_SOCIALE": cur["ALTE_PRESTATII_SOCIALE"],
                "ASISTENTA_SOCIALA": cur["ASISTENTA_SOCIALA"],
                "CAPITAL": cur["CAPITAL"],
                "UE_FEN_EXP": ue_fen,
                "UE_PNRR_GRANT_EXP": ue_pnrr_gr,
                "UE_PNRR_LOAN_EXP": ue_pnrr_ln,
                "SAFE_LOAN_EXP": safe_ln,
                "ALTE_TRANSFERURI": cur["ALTE_TRANSFERURI"],
                "ALTE_CHELTUIELI_NET": cur["ALTE_CHELTUIELI_NET"],
                "CHELTUIELI": cheltuieli,
                "CHELTUIELI_PCT_GDP": cheltuieli / gdp * 100.0,
                "PERSONAL_PCT_GDP": cur["PERSONAL"] / gdp * 100.0,
                "ASISTENTA_SOCIALA_PCT_GDP": cur["ASISTENTA_SOCIALA"] / gdp * 100.0,
                "DOBANZI_PCT_GDP": cur["DOBANZI"] / gdp * 100.0,
                "CAPITAL_AND_EU_PCT_GDP": (cur["CAPITAL"] + ue_fen + ue_pnrr_gr + ue_pnrr_ln + safe_ln) / gdp * 100.0,
            }
        )

    return pd.DataFrame(rows)
