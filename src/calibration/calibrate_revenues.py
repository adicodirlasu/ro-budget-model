"""Phase 2 Calibration: Revenue elasticities (gross vs. structural), semi-elasticity & Cash-ESA bridge."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_DIR))

from src.calibration.econ_utils import log_diff_elasticity, ols_hc1

PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

VAT_STANDARD_RATES = {
    2006: 0.19,
    2007: 0.19,
    2008: 0.19,
    2009: 0.19,
    2010: 0.215,   # 19% H1, 24% H2
    2011: 0.24,
    2012: 0.24,
    2013: 0.24,
    2014: 0.24,
    2015: 0.24,
    2016: 0.20,
    2017: 0.19,
    2018: 0.19,
    2019: 0.19,
    2020: 0.19,
    2021: 0.19,
    2022: 0.19,
    2023: 0.19,
    2024: 0.19,
    2025: 0.19833, # 19% Jan-Jul, 21% Aug-Dec
}

PIT_RATES = {y: (0.16 if y <= 2017 else 0.10) for y in range(2006, 2026)}


def main() -> None:
    df = pd.read_csv(PROCESSED_DIR / "master_annual_panel_2006_2025.csv").sort_values("An").reset_index(drop=True)
    df["VAT_STD_RATE"] = df["An"].map(VAT_STANDARD_RATES)
    df["PIT_STD_RATE"] = df["An"].map(PIT_RATES)
    df["VAT_BASE_COMP"] = 0.75 * df["Q_NSA_NOM_HH_CONS"] + 0.25 * df["Q_NSA_NOM_GFCF"]
    df["CONS_REAL_PROXY"] = df["Q_NSA_NOM_HH_CONS"] / (1.0 + df["CPI_YOY_AVG"].fillna(0.0) / 100.0)

    results: list[dict[str, Any]] = []

    # 1. VAT: Gross buoyancy & rate-adjusted structural elasticity
    results.append({"spec": "VAT_gross_buoyancy_HH_CONS", **log_diff_elasticity(df, "TVA", "Q_NSA_NOM_HH_CONS", 2010, 2025)})
    results.append({"spec": "VAT_rate_adj_HH_CONS_d2016_d2020", **log_diff_elasticity(df, "TVA", "Q_NSA_NOM_HH_CONS", 2010, 2025, dummy_years={"d2016": [2016], "d2020": [2020]}, rate_col="VAT_STD_RATE")})
    results.append({"spec": "VAT_rate_adj_COMP_d2016_d2020", **log_diff_elasticity(df, "TVA", "VAT_BASE_COMP", 2010, 2025, dummy_years={"d2016": [2016], "d2020": [2020]}, rate_col="VAT_STD_RATE")})
    results.append({"spec": "VAT_rate_adj_COMP_2012_2025", **log_diff_elasticity(df, "TVA", "VAT_BASE_COMP", 2012, 2025, dummy_years={"d2016": [2016], "d2020": [2020]}, rate_col="VAT_STD_RATE")})

    # VAT Gap effect check (2015-2024)
    vat_sub = df.copy()
    vat_sub["dln_vat_rate_adj"] = np.log(vat_sub["TVA"] / vat_sub["VAT_STD_RATE"]).diff()
    vat_sub["dln_base"] = np.log(vat_sub["VAT_BASE_COMP"]).diff()
    vat_sub["d_vat_gap"] = vat_sub["VAT_GAP_PCT_VTTL"].diff()
    vat_sub = vat_sub[vat_sub["An"].between(2015, 2024)].dropna(subset=["dln_vat_rate_adj", "dln_base", "d_vat_gap"]).copy()
    vat_sub["const"] = 1.0
    vat_gap_reg = ols_hc1(vat_sub["dln_vat_rate_adj"].values, vat_sub[["const", "dln_base", "d_vat_gap"]].values, ["const", "dln_base", "d_vat_gap"])

    # 2. Social Contributions (CAS/CASS/CAM) vs Gross Payroll
    results.append({"spec": "CONTRIBUTII_gross_2010_2025", **log_diff_elasticity(df, "CONTRIBUTII", "GROSS_PAYROLL_ANNUAL_MRON", 2010, 2025)})
    results.append({"spec": "CONTRIBUTII_struct_d2018_d2020", **log_diff_elasticity(df, "CONTRIBUTII", "GROSS_PAYROLL_ANNUAL_MRON", 2010, 2025, dummy_years={"d2018": [2018], "d2020": [2020]})})

    # 3. PIT / Income & Dividends Tax
    results.append({"spec": "IMPOZIT_VENIT_gross_2010_2025", **log_diff_elasticity(df, "IMPOZIT_VENIT", "GROSS_PAYROLL_ANNUAL_MRON", 2010, 2025)})
    results.append({"spec": "IMPOZIT_VENIT_rate_adj_d2018_d2024_25", **log_diff_elasticity(df, "IMPOZIT_VENIT", "GROSS_PAYROLL_ANNUAL_MRON", 2010, 2025, dummy_years={"d2018": [2018], "d2024_25": [2024, 2025]}, rate_col="PIT_STD_RATE")})

    # 4. CIT (Impozit pe Profit) vs EBE (contemporaneous + distributed lag)
    results.append({"spec": "IMPOZIT_PROFIT_EBE_S1_2010_2025", **log_diff_elasticity(df, "IMPOZIT_PROFIT", "NASA_B2A3G_S1_MRON", 2010, 2025, dummy_years={"d2020": [2020]})})
    results.append({"spec": "IMPOZIT_PROFIT_EBE_S11_2010_2025", **log_diff_elasticity(df, "IMPOZIT_PROFIT", "NASA_B2A3G_S11_MRON", 2010, 2025, dummy_years={"d2020": [2020]})})

    cit_df = df.copy()
    cit_df["dln_cit"] = np.log(cit_df["IMPOZIT_PROFIT"]).diff()
    cit_df["dln_ebe"] = np.log(cit_df["NASA_B2A3G_S1_MRON"]).diff()
    cit_df["dln_ebe_lag1"] = cit_df["dln_ebe"].shift(1)
    cit_df = cit_df[cit_df["An"].between(2010, 2025)].dropna(subset=["dln_cit", "dln_ebe", "dln_ebe_lag1"]).copy()
    cit_df["const"] = 1.0
    cit_lag_reg = ols_hc1(cit_df["dln_cit"].values, cit_df[["const", "dln_ebe", "dln_ebe_lag1"]].values, ["const", "dln_ebe", "dln_ebe_lag1"])
    cit_sum_elast = cit_lag_reg["coefs"]["dln_ebe"]["beta"] + cit_lag_reg["coefs"]["dln_ebe_lag1"]["beta"]

    # 5. Excises (ACCIZE)
    results.append({"spec": "ACCIZE_HH_CONS_2010_2025", **log_diff_elasticity(df, "ACCIZE", "Q_NSA_NOM_HH_CONS", 2010, 2025, dummy_years={"d2024": [2024]})})
    results.append({"spec": "ACCIZE_REAL_CONS_2010_2025", **log_diff_elasticity(df, "ACCIZE", "CONS_REAL_PROXY", 2010, 2025, dummy_years={"d2024": [2024]})})

    # 6. Non-Tax Revenues (VEN_NEFISCALE)
    results.append({"spec": "VEN_NEFISCALE_GDP_2010_2025", **log_diff_elasticity(df, "VEN_NEFISCALE", "ESA_GDP_MRON", 2010, 2025)})

    # Save elasticities summary CSV (without nested dict)
    tab = pd.DataFrame([{k: v for k, v in r.items() if k != "all_coefs"} for r in results])
    tab.to_csv(PROCESSED_DIR / "revenue_elasticities_calibration.csv", index=False)

    # 7. Semi-elasticity of Budget Balance to Output Gap
    se_df = df[df["An"].between(2010, 2025)].copy()
    se_df["d_edp_b9_pct"] = se_df["EDP_B9_PCT_GDP"].diff()
    se_df["d_og"] = se_df["AMECO_AVGDGP"].diff()
    se_sub = se_df.dropna(subset=["d_edp_b9_pct", "d_og"]).copy()
    se_sub["const"] = 1.0
    semi_reg = ols_hc1(se_sub["d_edp_b9_pct"].values, se_sub[["const", "d_og"]].values, ["const", "d_og"])

    # 8. Cash -> ESA 2010 Bridge empirical calibration
    b10 = df[df["An"].between(2010, 2025)]["CASH_MINUS_ESA_PCT_GDP"]
    b21 = df[df["An"].between(2021, 2025)]["CASH_MINUS_ESA_PCT_GDP"]
    edp_bridge = pd.read_csv(PROCESSED_DIR / "cash_esa_bridge_edp.csv")
    latest_vint = str(edp_bridge["vintage"].dropna().max())
    edp_2a = edp_bridge[(edp_bridge["vintage"].astype(str) == latest_vint) & (edp_bridge["edp_table"] == "2A") & (edp_bridge["year"].isin([2024, 2025]))]
    top_bridge_items = (
        edp_2a.assign(abs_val=edp_2a["value_million_ron"].abs())
        .sort_values("abs_val", ascending=False)
        .head(14)[["year", "indicator", "value_million_ron"]]
        .to_dict(orient="records")
    )

    payload = {
        "elasticities_table": tab.to_dict(orient="records"),
        "vat_gap_regression_2015_2024": {
            "n_obs": vat_gap_reg["n_obs"],
            "r2": vat_gap_reg["r2"],
            "coefs": vat_gap_reg["coefs"],
        },
        "cit_distributed_lag_2010_2025": {
            "n_obs": cit_lag_reg["n_obs"],
            "r2": cit_lag_reg["r2"],
            "sum_elasticity": cit_sum_elast,
            "coefs": cit_lag_reg["coefs"],
        },
        "semi_elasticity_output_gap_2011_2025": {
            "empirical_beta_d_og": semi_reg["coefs"]["d_og"]["beta"],
            "se_hc1": semi_reg["coefs"]["d_og"]["se_hc1"],
            "r2": semi_reg["r2"],
            "mourre_benchmark_ro": 0.36,
        },
        "cash_esa_bridge": {
            "cash_minus_esa_pct_gdp_2010_2025": {
                "mean": float(b10.mean()),
                "median": float(b10.median()),
                "min": float(b10.min()),
                "max": float(b10.max()),
            },
            "cash_minus_esa_pct_gdp_2021_2025": {
                "mean": float(b21.mean()),
                "median": float(b21.median()),
                "values_by_year": {
                    int(r["An"]): round(float(r["CASH_MINUS_ESA_PCT_GDP"]), 3)
                    for _, r in df[df["An"].between(2021, 2025)].iterrows()
                },
            },
            "latest_edp_vintage": latest_vint,
            "sample_2a_items_2024_2025": top_bridge_items,
        },
    }

    with open(PROCESSED_DIR / "calibration_revenues.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    print("Revenue elasticities & Cash-ESA calibration completed:")
    print(tab[["spec", "window", "elasticity", "se_hc1", "t_hc1", "r2"]].round(3).to_string(index=False))
    print(f"CIT distributed-lag sum elasticity: {cit_sum_elast:.3f} (R2={cit_lag_reg['r2']:.3f})")
    print(f"Empirical semi-elasticity (d_EDP_B9 vs d_OG): {semi_reg['coefs']['d_og']['beta']:.3f}")


if __name__ == "__main__":
    main()
