"""Main BGC Accounting Core & Scenario Simulation Engine (Phase 3).

Combines Module 2 (Revenues), Module 3 (Expenditures), and Module 4 (EU Funds) into a
unified, zero-residual general consolidated budget (BGC) projection engine for Romania.

Key entry points:
- `run_bgc_projection(start_year=2026, end_year=2031, scenario_overrides=None)`
- `run_insample_validation()`
- `build_monthly_path_2026_2027(annual_df)`
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from .eu_funds import project_eu_funds
from .expenditures import project_expenditures
from .revenues import project_revenues

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "config"
DATA_PROC = ROOT / "data" / "processed"

CORE_REV_COLS = [
    "TVA",
    "ACCIZE",
    "IMPOZIT_PROFIT",
    "IMPOZIT_VENIT",
    "CONTRIBUTII",
    "VEN_NEFISCALE",
]
CORE_EXP_COLS = [
    "PERSONAL",
    "BUNURI_SERVICII",
    "DOBANZI",
    "SUBVENTII",
    "ASISTENTA_SOCIALA",
    "CAPITAL",
]


def _load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def _clean_label(txt: str) -> str:
    return " ".join(str(txt).replace("\n", " ").split()).strip()


def load_phase3_inputs() -> dict[str, Any]:
    """Load all configuration files and processed historical anchors."""
    macro_cfg = _load_yaml(CONFIG_DIR / "macro_baseline.yaml")
    tax_cfg = _load_yaml(CONFIG_DIR / "tax_parameters.yaml")
    cal_cfg = _load_yaml(CONFIG_DIR / "calibrated_parameters.yaml")
    exp_cfg = _load_yaml(CONFIG_DIR / "expenditure_rules.yaml")
    eu_cfg = _load_yaml(CONFIG_DIR / "eu_funds.yaml")

    bgc_annual = pd.read_csv(DATA_PROC / "bgc_annual_cash.csv")
    bgc_monthly = pd.read_csv(DATA_PROC / "bgc_monthly_cash.csv")
    bgc_details = pd.read_csv(DATA_PROC / "bgc_details_eu_and_extra.csv")
    bgc_details["Indicator_clean_norm"] = bgc_details["Indicator_clean"].map(_clean_label)
    demo_df = pd.read_csv(DATA_PROC / "demographics_cohorts_2022_2045.csv")
    nowcast_2026 = pd.read_csv(DATA_PROC / "nowcast_2026_from_10m.csv")
    master_panel = pd.read_csv(DATA_PROC / "master_annual_panel_2006_2025.csv")

    return {
        "macro_cfg": macro_cfg,
        "tax_cfg": tax_cfg,
        "cal_cfg": cal_cfg,
        "exp_cfg": exp_cfg,
        "eu_cfg": eu_cfg,
        "bgc_annual": bgc_annual,
        "bgc_monthly": bgc_monthly,
        "bgc_details": bgc_details,
        "demo_df": demo_df,
        "nowcast_2026": nowcast_2026,
        "master_panel": master_panel,
    }


def _macro_cfg_to_df(macro_cfg: dict[str, Any], macro_override: dict[int, dict[str, float]] | None = None) -> pd.DataFrame:
    """Convert `config/macro_baseline.yaml` annual dict into a sorted DataFrame with optional overrides."""
    rows = []
    ov = macro_override or {}
    for y_key, vals in macro_cfg["annual"].items():
        y = int(y_key)
        row = {"year": y, **{k: float(v) if not isinstance(v, bool) else v for k, v in vals.items()}}
        y_ov = ov.get(y) or ov.get(str(y))
        if isinstance(y_ov, dict):
            for k, v in y_ov.items():
                row[k] = float(v)
        rows.append(row)
    return pd.DataFrame(rows).sort_values("year").reset_index(drop=True)


def extract_realized_bgc_year(year: int, inputs: dict[str, Any] | None = None) -> dict[str, float]:
    """Reconcile a historical BGC year (e.g. 2024 or 2025) into the exact 10 rev + 12 exp canonical components."""
    inp = inputs or load_phase3_inputs()
    bgc_a = inp["bgc_annual"]
    det = inp["bgc_details"]
    eu_sched = inp["eu_cfg"]["annual_schedule_mron"]

    row_sel = bgc_a[bgc_a["An"] == year]
    if row_sel.empty:
        raise ValueError(f"Realized annual BGC row not found for year {year}")
    r = row_sel.iloc[0]

    d_sub = det[det["Luna"] == f"{year}-12"].set_index("Indicator_clean_norm")["Cumul_mil_RON"].to_dict()
    prop = float(d_sub.get("Impozite si taxe pe proprietate", 0.0))
    alte_fiscale = float(r["VEN_FISCALE"]) - (
        float(r["TVA"]) + float(r["ACCIZE"]) + float(r["IMPOZIT_PROFIT"]) + float(r["IMPOZIT_VENIT"]) + prop
    )

    fen_post = float(d_sub.get("Proiecte cu finantare din fonduri externe nerambursabile", 0.0))
    fen_1420 = float(
        d_sub.get(
            "Proiecte cu finantare din fonduri externe nerambursabile aferente cadrului financiar 2014-2020 si din fondul de modernizare",
            0.0,
        )
    )
    pnrr_gr_exp = float(
        d_sub.get("Proiecte cu finantare din sumele reprezentand asistenta financiara nerambursabila aferenta PNRR", 0.0)
    )
    pnrr_gr_rev = float(d_sub.get("Sume aferente asistentei financiare nerambursabile alocate pentru PNRR", 0.0))
    pnrr_ln_exp = float(
        d_sub.get("Proiecte cu finantare din sumele aferente componentei de imprumut a PNRR", 0.0)
    )
    alte_tr = float(d_sub.get("Alte transferuri", 0.0))
    alte_ch_raw = float(d_sub.get("Alte cheltuieli", 0.0))

    # EU cohesion revenue & residual cap/donations from exact realized non-core total
    non_core_rev = float(r["VENITURI"]) - (float(r["VEN_FISCALE"]) + float(r["CONTRIBUTII"]) + float(r["VEN_NEFISCALE"]))
    if year in eu_sched or str(year) in eu_sched:
        es = eu_sched.get(year) or eu_sched.get(str(year))
        coh_rev = float(es["cohesion_eu_rev"])
        non_eu_cap = non_core_rev - pnrr_gr_rev - coh_rev
    else:
        non_eu_cap = 1000.0
        coh_rev = non_core_rev - pnrr_gr_rev - non_eu_cap

    core6_exp = sum(float(r[c]) for c in CORE_EXP_COLS)
    rem_small_exp = float(r["CHELTUIELI"]) - (
        core6_exp + fen_post + fen_1420 + pnrr_gr_exp + pnrr_ln_exp + alte_tr + alte_ch_raw
    )

    return {
        "year": float(year),
        "TVA": float(r["TVA"]),
        "ACCIZE": float(r["ACCIZE"]),
        "IMPOZIT_PROFIT": float(r["IMPOZIT_PROFIT"]),
        "IMPOZIT_VENIT": float(r["IMPOZIT_VENIT"]),
        "PROPRIETATE": prop,
        "ALTE_FISCALE": alte_fiscale,
        "VEN_FISCALE": float(r["VEN_FISCALE"]),
        "CONTRIBUTII": float(r["CONTRIBUTII"]),
        "VEN_NEFISCALE": float(r["VEN_NEFISCALE"]),
        "UE_COHESION_GRANT_REV": coh_rev,
        "UE_PNRR_GRANT_REV": pnrr_gr_rev,
        "NON_EU_CAP_DON_REV": non_eu_cap,
        "VENITURI": float(r["VENITURI"]),
        "PERSONAL": float(r["PERSONAL"]),
        "BUNURI_SERVICII": float(r["BUNURI_SERVICII"]),
        "DOBANZI": float(r["DOBANZI"]),
        "SUBVENTII": float(r["SUBVENTII"]),
        "ASISTENTA_SOCIALA": float(r["ASISTENTA_SOCIALA"]),
        "CAPITAL": float(r["CAPITAL"]),
        "UE_FEN_EXP": fen_post + fen_1420,
        "UE_PNRR_GRANT_EXP": pnrr_gr_exp,
        "UE_PNRR_LOAN_EXP": pnrr_ln_exp,
        "SAFE_LOAN_EXP": 0.0,
        "ALTE_TRANSFERURI": alte_tr,
        "ALTE_CHELTUIELI_NET": alte_ch_raw + rem_small_exp,
        "CHELTUIELI": float(r["CHELTUIELI"]),
        "SOLD": float(r["SOLD"]),
    }


def _merge_and_check_identities(
    macro_df: pd.DataFrame,
    eu_df: pd.DataFrame,
    rev_df: pd.DataFrame,
    exp_df: pd.DataFrame,
) -> pd.DataFrame:
    """Merge module outputs and assert exact BGC vertical accounting identities."""
    merged = (
        macro_df[
            [
                "year",
                "nominal_gdp_mron",
                "real_gdp_growth_pct",
                "gdp_deflator_pct",
                "cpi_avg_pct",
                "eur_ron_avg",
                "output_gap_pct",
                "is_observed",
            ]
        ]
        .merge(rev_df, on="year", how="inner")
        .merge(
            exp_df.drop(columns=[c for c in ["UE_FEN_EXP", "UE_PNRR_GRANT_EXP", "UE_PNRR_LOAN_EXP", "SAFE_LOAN_EXP"] if c in exp_df.columns]),
            on="year",
            how="inner",
        )
        .merge(
            eu_df[
                [
                    "year",
                    "UE_TOTAL_GRANT_REV",
                    "UE_FEN_EXP",
                    "UE_PNRR_GRANT_EXP",
                    "UE_PNRR_LOAN_EXP",
                    "SAFE_LOAN_EXP",
                    "UE_GRANT_EXP_TOTAL",
                    "UE_NATIONAL_COFIN_AND_LAG",
                    "UE_LOAN_EXP_TOTAL",
                    "UE_TOTAL_EXP",
                    "UE_NET_DEFICIT_IMPACT",
                    "UE_TOTAL_GRANT_REV_PCT_GDP",
                    "UE_TOTAL_EXP_PCT_GDP",
                    "UE_NET_DEFICIT_IMPACT_PCT_GDP",
                ]
            ],
            on="year",
            how="inner",
        )
        .sort_values("year")
        .reset_index(drop=True)
    )

    merged["SOLD"] = merged["VENITURI"] - merged["CHELTUIELI"]
    merged["SOLD_PRIMAR"] = merged["SOLD"] + merged["DOBANZI"]
    merged["SOLD_PCT_GDP"] = merged["SOLD"] / merged["nominal_gdp_mron"] * 100.0
    merged["SOLD_PRIMAR_PCT_GDP"] = merged["SOLD_PRIMAR"] / merged["nominal_gdp_mron"] * 100.0

    # Accounting identity diagnostics (must all be ~0.0)
    rev_sum = (
        merged["TVA"]
        + merged["ACCIZE"]
        + merged["IMPOZIT_PROFIT"]
        + merged["IMPOZIT_VENIT"]
        + merged["PROPRIETATE"]
        + merged["ALTE_FISCALE"]
        + merged["CONTRIBUTII"]
        + merged["VEN_NEFISCALE"]
        + merged["UE_COHESION_GRANT_REV"]
        + merged["UE_PNRR_GRANT_REV"]
        + merged["NON_EU_CAP_DON_REV"]
    )
    exp_sum = (
        merged["PERSONAL"]
        + merged["BUNURI_SERVICII"]
        + merged["DOBANZI"]
        + merged["SUBVENTII"]
        + merged["ASISTENTA_SOCIALA"]
        + merged["CAPITAL"]
        + merged["UE_FEN_EXP"]
        + merged["UE_PNRR_GRANT_EXP"]
        + merged["UE_PNRR_LOAN_EXP"]
        + merged["SAFE_LOAN_EXP"]
        + merged["ALTE_TRANSFERURI"]
        + merged["ALTE_CHELTUIELI_NET"]
    )
    merged["REV_IDENTITY_DIFF"] = merged["VENITURI"] - rev_sum
    merged["EXP_IDENTITY_DIFF"] = merged["CHELTUIELI"] - exp_sum
    merged["SOLD_IDENTITY_DIFF"] = merged["SOLD"] - (merged["VENITURI"] - merged["CHELTUIELI"])

    return merged


def run_bgc_projection(
    start_year: int = 2026,
    end_year: int = 2031,
    scenario_overrides: dict[str, Any] | None = None,
    base_year: int = 2025,
    inputs: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Run BGC projection from `base_year` forward and return rows in `[start_year, end_year]`.

    Args:
        start_year: First year included in returned DataFrame (if < base_year, prepends exact realized years).
        end_year: Last year included in returned DataFrame (<= 2031 in baseline macro config).
        scenario_overrides: Optional dictionary passed to macro/EU/revenue/expenditure modules:
            - `macro_override`: {year: {col: val}}
            - `interest_override`: {year: dob_mron}
            - Any key accepted by `project_eu_funds`, `project_revenues`, `project_expenditures`.
        base_year: Projection anchor year (default 2025).
        inputs: Optional pre-loaded dict from `load_phase3_inputs()`.

    Returns:
        DataFrame with full annual BGC revenues, expenditures, balances, % of GDP, and identity checks.
    """
    inp = inputs or load_phase3_inputs()
    ov = scenario_overrides or {}

    macro_df = _macro_cfg_to_df(inp["macro_cfg"], ov.get("macro_override"))
    all_years = sorted([int(y) for y in macro_df["year"].tolist() if base_year <= int(y) <= end_year])

    eu_df = project_eu_funds(all_years, inp["eu_cfg"], macro_df, policy_overrides=ov)
    base_vals = extract_realized_bgc_year(base_year, inp)

    rev_df = project_revenues(
        base_year_vals=base_vals,
        macro_df=macro_df[macro_df["year"].isin([y for y in macro_df["year"] if y >= base_year - 1 and y <= end_year])],
        eu_df=eu_df,
        tax_cfg=inp["tax_cfg"],
        cal_cfg=inp["cal_cfg"],
        policy_overrides=ov,
        base_year=base_year,
    )
    exp_df = project_expenditures(
        base_year_vals=base_vals,
        macro_df=macro_df[macro_df["year"].isin(all_years)],
        eu_df=eu_df,
        exp_cfg=inp["exp_cfg"],
        demo_df=inp["demo_df"],
        interest_override=ov.get("interest_override"),
        policy_overrides=ov,
        base_year=base_year,
    )

    proj_merged = _merge_and_check_identities(macro_df[macro_df["year"].isin(all_years)], eu_df, rev_df, exp_df)

    # Prepend realized pre-base years (e.g. 2024 when start_year=2024, base_year=2025) with exact realized actuals
    if start_year < base_year:
        hist_years = [int(y) for y in macro_df["year"].tolist() if start_year <= int(y) < base_year]
        hist_eu = project_eu_funds(hist_years, inp["eu_cfg"], macro_df, policy_overrides=None)
        hist_rev_rows = []
        hist_exp_rows = []
        for hy in hist_years:
            rv = extract_realized_bgc_year(hy, inp)
            gdp = float(macro_df.loc[macro_df["year"] == hy, "nominal_gdp_mron"].iloc[0])
            hist_rev_rows.append(
                {
                    "year": hy,
                    "TVA": rv["TVA"],
                    "ACCIZE": rv["ACCIZE"],
                    "IMPOZIT_PROFIT": rv["IMPOZIT_PROFIT"],
                    "IMPOZIT_VENIT": rv["IMPOZIT_VENIT"],
                    "PROPRIETATE": rv["PROPRIETATE"],
                    "ALTE_FISCALE": rv["ALTE_FISCALE"],
                    "VEN_FISCALE": rv["VEN_FISCALE"],
                    "CONTRIBUTII": rv["CONTRIBUTII"],
                    "VEN_NEFISCALE": rv["VEN_NEFISCALE"],
                    "UE_COHESION_GRANT_REV": rv["UE_COHESION_GRANT_REV"],
                    "UE_PNRR_GRANT_REV": rv["UE_PNRR_GRANT_REV"],
                    "NON_EU_CAP_DON_REV": rv["NON_EU_CAP_DON_REV"],
                    "VENITURI": rv["VENITURI"],
                    "VENITURI_PCT_GDP": rv["VENITURI"] / gdp * 100.0,
                    "VEN_FISCALE_PCT_GDP": rv["VEN_FISCALE"] / gdp * 100.0,
                    "TVA_PCT_GDP": rv["TVA"] / gdp * 100.0,
                    "CONTRIBUTII_PCT_GDP": rv["CONTRIBUTII"] / gdp * 100.0,
                }
            )
            ps = float(inp["exp_cfg"]["metadata"].get("pension_share_of_social_base", 0.68))
            hist_exp_rows.append(
                {
                    "year": hy,
                    "pension_mode": str(ov.get("pension_mode", inp["exp_cfg"]["asistenta_sociala"]["pension_mode"])),
                    "PERSONAL": rv["PERSONAL"],
                    "BUNURI_SERVICII": rv["BUNURI_SERVICII"],
                    "DOBANZI": rv["DOBANZI"],
                    "SUBVENTII": rv["SUBVENTII"],
                    "PENSII_TOTAL": rv["ASISTENTA_SOCIALA"] * ps,
                    "ALTE_PRESTATII_SOCIALE": rv["ASISTENTA_SOCIALA"] * (1.0 - ps),
                    "ASISTENTA_SOCIALA": rv["ASISTENTA_SOCIALA"],
                    "CAPITAL": rv["CAPITAL"],
                    "UE_FEN_EXP": rv["UE_FEN_EXP"],
                    "UE_PNRR_GRANT_EXP": rv["UE_PNRR_GRANT_EXP"],
                    "UE_PNRR_LOAN_EXP": rv["UE_PNRR_LOAN_EXP"],
                    "SAFE_LOAN_EXP": rv["SAFE_LOAN_EXP"],
                    "ALTE_TRANSFERURI": rv["ALTE_TRANSFERURI"],
                    "ALTE_CHELTUIELI_NET": rv["ALTE_CHELTUIELI_NET"],
                    "CHELTUIELI": rv["CHELTUIELI"],
                    "CHELTUIELI_PCT_GDP": rv["CHELTUIELI"] / gdp * 100.0,
                    "PERSONAL_PCT_GDP": rv["PERSONAL"] / gdp * 100.0,
                    "ASISTENTA_SOCIALA_PCT_GDP": rv["ASISTENTA_SOCIALA"] / gdp * 100.0,
                    "DOBANZI_PCT_GDP": rv["DOBANZI"] / gdp * 100.0,
                    "CAPITAL_AND_EU_PCT_GDP": (rv["CAPITAL"] + rv["UE_FEN_EXP"] + rv["UE_PNRR_GRANT_EXP"] + rv["UE_PNRR_LOAN_EXP"] + rv["SAFE_LOAN_EXP"])
                    / gdp
                    * 100.0,
                }
            )
        hist_merged = _merge_and_check_identities(
            macro_df[macro_df["year"].isin(hist_years)],
            hist_eu,
            pd.DataFrame(hist_rev_rows),
            pd.DataFrame(hist_exp_rows),
        )
        proj_merged = pd.concat([hist_merged, proj_merged], ignore_index=True)

    return proj_merged[proj_merged["year"].between(start_year, end_year)].sort_values("year").reset_index(drop=True)


def run_insample_validation(inputs: dict[str, Any] | None = None) -> pd.DataFrame:
    """Validate 2024->2025 1-step-ahead structural forecast against realized 2025 BGC cash outturn."""
    inp = inputs or load_phase3_inputs()
    # Run structural model starting from 2024 base to predict 2025 (with realized 2025 interest & EU flows)
    actual_2025 = extract_realized_bgc_year(2025, inp)
    pred_df = run_bgc_projection(
        start_year=2025,
        end_year=2025,
        scenario_overrides={"interest_override": {2025: actual_2025["DOBANZI"]}},
        base_year=2024,
        inputs=inp,
    )
    pred_2025 = pred_df.iloc[0]
    gdp_2025 = float(pred_2025["nominal_gdp_mron"])

    lines = [
        "TVA",
        "ACCIZE",
        "IMPOZIT_PROFIT",
        "IMPOZIT_VENIT",
        "PROPRIETATE",
        "ALTE_FISCALE",
        "VEN_FISCALE",
        "CONTRIBUTII",
        "VEN_NEFISCALE",
        "UE_COHESION_GRANT_REV",
        "UE_PNRR_GRANT_REV",
        "VENITURI",
        "PERSONAL",
        "BUNURI_SERVICII",
        "DOBANZI",
        "SUBVENTII",
        "ASISTENTA_SOCIALA",
        "CAPITAL",
        "UE_FEN_EXP",
        "UE_PNRR_GRANT_EXP",
        "UE_PNRR_LOAN_EXP",
        "ALTE_TRANSFERURI",
        "ALTE_CHELTUIELI_NET",
        "CHELTUIELI",
        "SOLD",
    ]
    rows = []
    for line in lines:
        act = float(actual_2025[line])
        fct = float(pred_2025[line])
        err = fct - act
        err_pct = (err / abs(act) * 100.0) if act != 0 else 0.0
        rows.append(
            {
                "line": line,
                "actual_2025_mron": act,
                "forecast_2025_from_2024_mron": fct,
                "error_mron": err,
                "error_pct": err_pct,
                "actual_pct_gdp": act / gdp_2025 * 100.0,
                "forecast_pct_gdp": fct / gdp_2025 * 100.0,
                "error_pp_gdp": err / gdp_2025 * 100.0,
            }
        )
    return pd.DataFrame(rows)


def _compute_residual_weights(bgc_monthly: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Compute normalized 2022-2025 monthly seasonal weights for non-core revenue & expenditure residuals."""
    df = bgc_monthly.copy()
    df["year"] = df["Luna"].str[:4].astype(int)
    df["month"] = df["Luna"].str[5:7].astype(int)
    sub = df[df["year"].between(2022, 2025)].copy()
    sub["REV_RES"] = sub["VENITURI"] - sub[CORE_REV_COLS].sum(axis=1)
    sub["EXP_RES"] = sub["CHELTUIELI"] - sub[CORE_EXP_COLS].sum(axis=1)

    def _norm_shares(col: str) -> np.ndarray:
        ann = sub.groupby("year")[col].transform("sum")
        sub["share"] = np.where(ann.abs() > 1e-6, sub[col] / ann, 1.0 / 12.0)
        mean_m = sub.groupby("month")["share"].mean().reindex(range(1, 13)).fillna(1.0 / 12.0).to_numpy()
        mean_m = np.clip(mean_m, 0.01, None)
        return mean_m / mean_m.sum()

    return _norm_shares("REV_RES"), _norm_shares("EXP_RES")


def build_monthly_path_2026_2027(
    annual_df: pd.DataFrame,
    inputs: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Reconcile 2026-01..2026-10 actuals with Nov-Dec 2026 & Jan-Dec 2027 seasonal projections.

    Guarantees both:
      1. Months 2026-01..2026-10 match `bgc_monthly_cash.csv` identically for every core & aggregate line.
      2. For every year (2026 and 2027) and every line, `sum_{m=1..12} == annual_df[line]`,
         and in every month `m`, `VENITURI_m - CHELTUIELI_m == SOLD_m` and `core + residual == total`.
    """
    inp = inputs or load_phase3_inputs()
    bgc_m = inp["bgc_monthly"]
    seas_cfg = inp["cal_cfg"]["seasonality_2022_2025"]
    rev_res_w, exp_res_w = _compute_residual_weights(bgc_m)

    weights_by_line: dict[str, np.ndarray] = {}
    for col in CORE_REV_COLS + CORE_EXP_COLS:
        w = np.asarray(seas_cfg[col]["monthly_weights"], dtype=float)
        weights_by_line[col] = w / w.sum()
    weights_by_line["REV_OTHER"] = rev_res_w
    weights_by_line["EXP_OTHER"] = exp_res_w

    ann_map = annual_df.set_index("year").to_dict(orient="index")
    bgc_m_2026 = bgc_m[bgc_m["Luna"].str.startswith("2026-")].sort_values("Luna").copy()
    obs_months_2026 = set(bgc_m_2026["Luna"].tolist())

    all_cols = CORE_REV_COLS + ["REV_OTHER"] + CORE_EXP_COLS + ["EXP_OTHER"]
    out_rows: list[dict[str, Any]] = []

    for year in (2026, 2027):
        if year not in ann_map:
            raise KeyError(f"Annual projection missing year {year} needed for monthly path.")
        a = ann_map[year]
        ann_targets = {col: float(a[col]) for col in CORE_REV_COLS + CORE_EXP_COLS}
        ann_targets["REV_OTHER"] = float(a["VENITURI"]) - sum(float(a[c]) for c in CORE_REV_COLS)
        ann_targets["EXP_OTHER"] = float(a["CHELTUIELI"]) - sum(float(a[c]) for c in CORE_EXP_COLS)

        if year == 2026:
            # Lock observed 2026-01..2026-10
            ytd_sums = {col: 0.0 for col in all_cols}
            obs_lookup = {}
            for _, r in bgc_m_2026.iterrows():
                m_str = str(r["Luna"])
                rec = {c: float(r[c]) for c in CORE_REV_COLS + CORE_EXP_COLS}
                rec["REV_OTHER"] = float(r["VENITURI"]) - sum(rec[c] for c in CORE_REV_COLS)
                rec["EXP_OTHER"] = float(r["CHELTUIELI"]) - sum(rec[c] for c in CORE_EXP_COLS)
                obs_lookup[m_str] = rec
                for c in all_cols:
                    ytd_sums[c] += rec[c]

            rem_months = [m for m in range(1, 13) if f"2026-{m:02d}" not in obs_months_2026]
            rem_idx = [m - 1 for m in rem_months]

            for m in range(1, 13):
                m_str = f"2026-{m:02d}"
                if m_str in obs_lookup:
                    vals = dict(obs_lookup[m_str])
                    is_obs = True
                else:
                    vals = {}
                    for c in all_cols:
                        w = weights_by_line[c][rem_idx]
                        w_share = weights_by_line[c][m - 1] / w.sum()
                        vals[c] = (ann_targets[c] - ytd_sums[c]) * w_share
                    is_obs = False
                vals["VENITURI"] = sum(vals[c] for c in CORE_REV_COLS) + vals["REV_OTHER"]
                vals["CHELTUIELI"] = sum(vals[c] for c in CORE_EXP_COLS) + vals["EXP_OTHER"]
                vals["SOLD"] = vals["VENITURI"] - vals["CHELTUIELI"]
                out_rows.append({"Luna": m_str, "year": 2026, "month": m, "is_observed": is_obs, **vals})
        else:
            for m in range(1, 13):
                m_str = f"2027-{m:02d}"
                vals = {c: ann_targets[c] * float(weights_by_line[c][m - 1]) for c in all_cols}
                vals["VENITURI"] = sum(vals[c] for c in CORE_REV_COLS) + vals["REV_OTHER"]
                vals["CHELTUIELI"] = sum(vals[c] for c in CORE_EXP_COLS) + vals["EXP_OTHER"]
                vals["SOLD"] = vals["VENITURI"] - vals["CHELTUIELI"]
                out_rows.append({"Luna": m_str, "year": 2027, "month": m, "is_observed": False, **vals})

    monthly_df = pd.DataFrame(out_rows).sort_values(["year", "month"]).reset_index(drop=True)
    monthly_df["VENITURI_YTD"] = monthly_df.groupby("year")["VENITURI"].cumsum()
    monthly_df["CHELTUIELI_YTD"] = monthly_df.groupby("year")["CHELTUIELI"].cumsum()
    monthly_df["SOLD_YTD"] = monthly_df.groupby("year")["SOLD"].cumsum()
    return monthly_df


def main() -> None:
    inp = load_phase3_inputs()

    # 1. Full Baseline 2024-2031
    baseline = run_bgc_projection(start_year=2024, end_year=2031, base_year=2025, inputs=inp)
    baseline.to_csv(DATA_PROC / "phase3_baseline_annual_2024_2031.csv", index=False)

    # 2. In-sample 2024 -> 2025 1-step-ahead validation
    val_df = run_insample_validation(inputs=inp)
    val_df.to_csv(DATA_PROC / "phase3_insample_validation_2025.csv", index=False)

    # 3. Monthly path 2026-2027
    monthly_df = build_monthly_path_2026_2027(baseline, inputs=inp)
    monthly_df.to_csv(DATA_PROC / "phase3_baseline_monthly_2026_2027.csv", index=False)

    # 4. Policy sensitivity checks (Statutory pensions L360, +1pp VAT 2026+, EU absorption -20%)
    scen_stat = run_bgc_projection(
        start_year=2026, end_year=2031, scenario_overrides={"pension_mode": "statutory_l360"}, inputs=inp
    )
    scen_vat1pp = run_bgc_projection(
        start_year=2026,
        end_year=2031,
        scenario_overrides={"vat_standard_pp": {y: 1.0 for y in range(2027, 2032)}},
        inputs=inp,
    )
    scen_eu_shock = run_bgc_projection(
        start_year=2026,
        end_year=2031,
        scenario_overrides={"eu_cohesion_mult": 0.80, "pnrr_grant_mult": 0.80, "pnrr_loan_mult": 0.80},
        inputs=inp,
    )

    now26 = inp["nowcast_2026"].set_index("line")["nowcast_2026_recent_mron"].to_dict()
    b26 = baseline[baseline["year"] == 2026].iloc[0]

    summary = {
        "baseline_trajectory": baseline[
            [
                "year",
                "nominal_gdp_mron",
                "VENITURI",
                "CHELTUIELI",
                "SOLD",
                "SOLD_PRIMAR",
                "VENITURI_PCT_GDP",
                "CHELTUIELI_PCT_GDP",
                "SOLD_PCT_GDP",
                "SOLD_PRIMAR_PCT_GDP",
                "UE_TOTAL_GRANT_REV_PCT_GDP",
                "UE_TOTAL_EXP_PCT_GDP",
                "UE_NET_DEFICIT_IMPACT_PCT_GDP",
            ]
        ].to_dict(orient="records"),
        "max_identity_errors": {
            "rev_identity_diff": float(baseline["REV_IDENTITY_DIFF"].abs().max()),
            "exp_identity_diff": float(baseline["EXP_IDENTITY_DIFF"].abs().max()),
            "sold_identity_diff": float(baseline["SOLD_IDENTITY_DIFF"].abs().max()),
        },
        "insample_2024_to_2025_summary": val_df[
            val_df["line"].isin(["TVA", "CONTRIBUTII", "IMPOZIT_VENIT", "IMPOZIT_PROFIT", "VENITURI", "PERSONAL", "ASISTENTA_SOCIALA", "CHELTUIELI", "SOLD"])
        ].to_dict(orient="records"),
        "model_2026_vs_10m_nowcast": {
            line: {
                "model_2026_mron": float(b26[line]),
                "nowcast_10m_mron": float(now26[line]),
                "diff_mron": float(b26[line] - now26[line]),
                "diff_pct": float((b26[line] / now26[line] - 1.0) * 100.0) if now26[line] != 0 else 0.0,
            }
            for line in ["VENITURI", "CHELTUIELI", "SOLD", "TVA", "ACCIZE", "CONTRIBUTII", "IMPOZIT_VENIT", "IMPOZIT_PROFIT", "PERSONAL", "ASISTENTA_SOCIALA", "DOBANZI"]
        },
        "sensitivities_sold_pct_gdp": {
            "baseline": {int(r["year"]): round(float(r["SOLD_PCT_GDP"]), 3) for _, r in baseline[baseline["year"] >= 2026].iterrows()},
            "statutory_l360_pensions": {int(r["year"]): round(float(r["SOLD_PCT_GDP"]), 3) for _, r in scen_stat.iterrows()},
            "vat_plus_1pp_from_2027": {int(r["year"]): round(float(r["SOLD_PCT_GDP"]), 3) for _, r in scen_vat1pp.iterrows()},
            "eu_absorption_minus_20pct": {int(r["year"]): round(float(r["SOLD_PCT_GDP"]), 3) for _, r in scen_eu_shock.iterrows()},
        },
    }
    with (DATA_PROC / "phase3_summary.json").open("w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)

    print("=== PHASE 3 BASELINE 2024-2031 (mld. RON & % GDP) ===")
    disp = baseline[
        ["year", "nominal_gdp_mron", "VENITURI", "CHELTUIELI", "SOLD", "VENITURI_PCT_GDP", "CHELTUIELI_PCT_GDP", "SOLD_PCT_GDP", "SOLD_PRIMAR_PCT_GDP", "UE_NET_DEFICIT_IMPACT_PCT_GDP"]
    ].copy()
    for c in ["nominal_gdp_mron", "VENITURI", "CHELTUIELI", "SOLD"]:
        disp[c] = (disp[c] / 1000.0).round(2)
    for c in ["VENITURI_PCT_GDP", "CHELTUIELI_PCT_GDP", "SOLD_PCT_GDP", "SOLD_PRIMAR_PCT_GDP", "UE_NET_DEFICIT_IMPACT_PCT_GDP"]:
        disp[c] = disp[c].round(2)
    print(disp.to_string(index=False))

    print("\n=== IN-SAMPLE 2024 -> 2025 VALIDATION ===")
    print(val_df.round(2).to_string(index=False))

    print("\n=== 2026 STRUCTURAL MODEL vs 10M SEASONAL NOWCAST ===")
    for k, v in summary["model_2026_vs_10m_nowcast"].items():
        print(f"{k:18s}: Model={v['model_2026_mron']:10.1f} | 10M_Nowcast={v['nowcast_10m_mron']:10.1f} | Diff={v['diff_mron']:+8.1f} ({v['diff_pct']:+5.2f}%)")

    print("\n=== SENSITIVITIES: SOLD (% GDP) ===")
    print(pd.DataFrame(summary["sensitivities_sold_pct_gdp"]).to_string())


if __name__ == "__main__":
    main()
