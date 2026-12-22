"""Phase 2 Calibration: Sovereign Spread, Retail/Pillar II/Nexus Financing, Monte Carlo Cholesky,
and unified config/calibrated_parameters.yaml export.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

PROJECT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_DIR))

from src.calibration.econ_utils import ols_hc1

PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
CONFIG_OUT = PROJECT_DIR / "config" / "calibrated_parameters.yaml"


def _to_q(period_str: str) -> str:
    return str(period_str).replace("-T", "-Q")


def calibrate_sovereign_spread() -> dict[str, Any]:
    sp_q = pd.read_csv(PROCESSED_DIR / "spread_benchmarks_quarterly.csv")
    dq = pd.read_csv(PROCESSED_DIR / "debt_quarterly_esa.csv")
    eq = pd.read_csv(PROCESSED_DIR / "esa_quarterly_s13.csv")
    mac_m = pd.read_csv(PROCESSED_DIR / "macro_monthly.csv")
    dt = pd.to_datetime(mac_m["Luna"] + "-01")
    mac_m["Trimestru"] = dt.dt.year.astype(str) + "-Q" + dt.dt.quarter.astype(str)
    mac_q = mac_m.groupby("Trimestru", as_index=False)[["RO_CPI_YOY", "RO_POLICY"]].mean(numeric_only=True)

    # Quarterly debt % GDP
    debt_q = dq[(dq["sector"] == "S13") & (dq["na_item"] == "GD") & (dq["unit"] == "PC_GDP")][["time", "value"]].rename(
        columns={"time": "Trimestru", "value": "DEBT_PCT_GDP"}
    )

    # Compute 4-quarter rolling deficit % GDP if B9 and B1G available, else join annual EDP B9 % GDP
    edp_ann = pd.read_csv(PROCESSED_DIR / "edp_annual_deficit_debt.csv")[["An", "EDP_B9_PCT_GDP", "EDP_GD_PCT_GDP"]]
    sp_q["An"] = pd.to_numeric(sp_q["Trimestru"].str.slice(0, 4), errors="coerce")

    qdf = sp_q.merge(debt_q, on="Trimestru", how="left").merge(mac_q, on="Trimestru", how="left").merge(edp_ann, on="An", how="left")
    qdf["DEBT_FILL"] = qdf["DEBT_PCT_GDP"].fillna(qdf["EDP_GD_PCT_GDP"])
    qdf["DEFICIT_MAG_PCT"] = -qdf["EDP_B9_PCT_GDP"]  # positive number for deficit magnitude
    qdf["DEBT_ABOVE_50"] = np.maximum(0.0, qdf["DEBT_FILL"] - 50.0)

    # Quarterly OLS-HC1 for RO_EUR_10Y_ASW_BPS (2012-Q1..2026-Q2)
    sub_asw = qdf[qdf["Trimestru"] >= "2012-Q1"].dropna(subset=["RO_EUR_10Y_ASW_BPS", "PEER_CEE_CDS_5Y_AVG", "DEBT_FILL", "DEFICIT_MAG_PCT", "RO_CPI_YOY"]).copy()
    sub_asw["const"] = 1.0
    reg_asw_q = ols_hc1(
        sub_asw["RO_EUR_10Y_ASW_BPS"].values,
        sub_asw[["const", "PEER_CEE_CDS_5Y_AVG", "DEBT_FILL", "DEFICIT_MAG_PCT", "RO_CPI_YOY"]].values,
        ["const", "PEER_CEE_CDS_5Y_AVG", "DEBT_FILL", "DEFICIT_MAG_PCT", "RO_CPI_YOY"],
    )

    # Quarterly OLS-HC1 for RO_CDS_5Y
    sub_cds = qdf[qdf["Trimestru"] >= "2012-Q1"].dropna(subset=["RO_CDS_5Y", "PEER_CEE_CDS_5Y_AVG", "DEBT_FILL", "DEFICIT_MAG_PCT"]).copy()
    sub_cds["const"] = 1.0
    reg_cds_q = ols_hc1(
        sub_cds["RO_CDS_5Y"].values,
        sub_cds[["const", "PEER_CEE_CDS_5Y_AVG", "DEBT_FILL", "DEFICIT_MAG_PCT"]].values,
        ["const", "PEER_CEE_CDS_5Y_AVG", "DEBT_FILL", "DEFICIT_MAG_PCT"],
    )

    return {
        "quarterly_asw_10y_model": {
            "sample": f"{sub_asw['Trimestru'].min()}..{sub_asw['Trimestru'].max()}",
            "n_obs": reg_asw_q["n_obs"],
            "r2": reg_asw_q["r2"],
            "rmse_bps": reg_asw_q["rmse"],
            "coefs": reg_asw_q["coefs"],
        },
        "quarterly_cds_5y_model": {
            "sample": f"{sub_cds['Trimestru'].min()}..{sub_cds['Trimestru'].max()}",
            "n_obs": reg_cds_q["n_obs"],
            "r2": reg_cds_q["r2"],
            "rmse_bps": reg_cds_q["rmse"],
            "coefs": reg_cds_q["coefs"],
        },
        "latest_2026_q4_benchmarks": {
            "ro_eur_10y_asw_bps": float(sp_q["RO_EUR_10Y_ASW_BPS"].dropna().iloc[-1]),
            "ro_usd_10y_sofr_bps": float(sp_q["RO_USD_10Y_SOFR_BPS"].dropna().iloc[-1]),
            "ro_cds_5y_bps": float(sp_q["RO_CDS_5Y"].dropna().iloc[-1]),
            "peer_cee_cds_5y_bps": float(sp_q["PEER_CEE_CDS_5Y_AVG"].dropna().iloc[-1]),
        },
    }


def calibrate_financing_channels() -> dict[str, Any]:
    # 1. Retail (FIDELIS & TEZAUR) annual volumes in million RON
    ret = pd.read_csv(PROCESSED_DIR / "financing_retail_tezaur_fidelis.csv")
    mac_m = pd.read_csv(PROCESSED_DIR / "macro_monthly.csv")
    mac_m["An"] = pd.to_numeric(mac_m["Luna"].str.slice(0, 4), errors="coerce")
    fx_ann = mac_m.groupby("An")["EURRON"].mean().to_dict()

    ret["year"] = pd.to_numeric(ret["year_source"], errors="coerce")
    ret["fx"] = ret["year"].map(fx_ann).fillna(5.05)
    ret["amount_ron"] = np.where(ret["currency"] == "EUR", ret["subscribed_amount_num"] * ret["fx"], ret["subscribed_amount_num"])
    ret_ann = (
        ret.groupby(["year", "program"], as_index=False)
        .agg(total_mron=("amount_ron", lambda x: x.sum() / 1e6), avg_coupon=("annual_coupon_pct", "mean"), issues=("issue_code", "count"))
    )
    ret_tot = ret_ann.groupby("year", as_index=False)["total_mron"].sum().sort_values("year")
    ret_tot.to_csv(PROCESSED_DIR / "financing_retail_annual_mron.csv", index=False)

    # 2. Pillar II ASF stats
    p2_m = pd.read_csv(PROCESSED_DIR / "pillar2_asf_monthly.csv")
    p2_ann = pd.read_csv(PROCESSED_DIR / "pillar2_asf_annual.csv")
    latest_p2 = p2_m.dropna(subset=["titluri_stat_lei"]).iloc[-1]

    # 3. Sovereign-Bank Nexus (BNR debt holders vs BNR_IFMBL_A total bank assets)
    hold = pd.read_csv(PROCESSED_DIR / "debt_holders_bnr.csv")
    hold["Trimestru"] = hold["period"].apply(_to_q)
    bank_m = pd.read_csv(PROCESSED_DIR / "banking_sector_monthly.csv")
    bank_col0 = bank_m.columns[0]
    bank_m["BNR_IFMBL_A"] = pd.to_numeric(bank_m["BNR_IFMBL_A"], errors="coerce")
    bank_m = bank_m[bank_m[bank_col0].astype(str).str.match(r"^\d{4}-\d{2}$", na=False)].copy()
    dt_b = pd.to_datetime(bank_m[bank_col0] + "-01")
    bank_m["Trimestru"] = dt_b.dt.year.astype(str) + "-Q" + dt_b.dt.quarter.astype(str)
    bank_q = bank_m.groupby("Trimestru", as_index=False)["BNR_IFMBL_A"].last()

    mac_m["Trimestru"] = pd.to_datetime(mac_m["Luna"] + "-01").dt.year.astype(str) + "-Q" + pd.to_datetime(mac_m["Luna"] + "-01").dt.quarter.astype(str)
    fx_q = mac_m.groupby("Trimestru", as_index=False)["EURRON"].mean()

    p2_m["Trimestru"] = pd.to_datetime(p2_m["month"] + "-01").dt.year.astype(str) + "-Q" + pd.to_datetime(p2_m["month"] + "-01").dt.quarter.astype(str)
    p2_q = p2_m.groupby("Trimestru", as_index=False)["titluri_stat_lei"].last()

    nex = hold.merge(bank_q, on="Trimestru", how="inner").merge(fx_q, on="Trimestru", how="inner").merge(p2_q, on="Trimestru", how="left")
    nex["FC_GG_MRON"] = nex["DSET_FB_FC_DS_GG"] * nex["EURRON"]
    nex["P2_GG_MRON"] = nex["titluri_stat_lei"] / 1e6
    nex["BANKS_EX_P2_GG_MRON"] = nex["FC_GG_MRON"] - nex["P2_GG_MRON"].fillna(0.0)
    nex["FC_PCT_BANK_ASSETS"] = (nex["FC_GG_MRON"] / nex["BNR_IFMBL_A"]) * 100.0
    nex["BANKS_EX_P2_PCT_ASSETS"] = (nex["BANKS_EX_P2_GG_MRON"] / nex["BNR_IFMBL_A"]) * 100.0
    nex["RES_SHARE_GG_PCT"] = (nex["DSET_FB_RES_DS_GG"] / nex["DSET_FB_ALL_DS_GG"]) * 100.0
    nex.to_csv(PROCESSED_DIR / "sovereign_bank_nexus_quarterly.csv", index=False)

    latest_nex = nex.iloc[-1]

    # 4. MF Debt Service Projections 2026-2031 summary (total principal & interest by year, latest snapshot)
    proj = pd.read_csv(PROCESSED_DIR / "debt_service_projections_2026_2035.csv")
    latest_snap = str(proj["as_of_date"].dropna().max())
    psub = proj[(proj["as_of_date"] == latest_snap) & (proj["classification_dimension"] == "issuance_market")].copy()
    psub.to_csv(PROCESSED_DIR / "debt_service_latest_snapshot.csv", index=False)

    return {
        "retail_annual_mron": {int(r["year"]): round(float(r["total_mron"]), 1) for _, r in ret_tot.iterrows()},
        "pillar2": {
            "latest_month": str(latest_p2["month"]),
            "latest_gov_bonds_mron": round(float(latest_p2["titluri_stat_lei"] / 1e6), 1),
            "latest_gov_share_pct": round(float(latest_p2["pondere_titluri_stat_pct"]), 2),
            "avg_gov_share_2021_2026_pct": round(float(p2_ann[p2_ann["An"] >= 2021]["PILLAR2_GOV_SHARE_PCT"].mean()), 2),
            "transfers_2025_mron": round(float(p2_ann.loc[p2_ann["An"] == 2025, "PILLAR2_TRANSFERS_MRON"].iloc[0]), 1),
        },
        "sovereign_bank_nexus": {
            "latest_quarter": str(latest_nex["Trimestru"]),
            "bank_assets_mron": round(float(latest_nex["BNR_IFMBL_A"]), 1),
            "fc_gg_holdings_mron": round(float(latest_nex["FC_GG_MRON"]), 1),
            "banks_ex_p2_gg_holdings_mron": round(float(latest_nex["BANKS_EX_P2_GG_MRON"]), 1),
            "banks_ex_p2_pct_bank_assets": round(float(latest_nex["BANKS_EX_P2_PCT_ASSETS"]), 2),
            "resident_share_gg_debt_pct": round(float(latest_nex["RES_SHARE_GG_PCT"]), 2),
            "max_historical_banks_ex_p2_pct": round(float(nex["BANKS_EX_P2_PCT_ASSETS"].max()), 2),
        },
        "mf_debt_service_snapshot_date": latest_snap,
    }


def calibrate_monte_carlo_cholesky() -> dict[str, Any]:
    """Compute quarterly covariance & Cholesky matrix for 5 macro-financial shock variables."""
    gdp_q = pd.read_csv(PROCESSED_DIR / "macro_quarterly_gdp.csv")[["Trimestru", "Q_NSA_REAL_GDP"]].sort_values("Trimestru")
    gdp_q["REAL_GDP_YOY"] = (gdp_q["Q_NSA_REAL_GDP"] / gdp_q["Q_NSA_REAL_GDP"].shift(4) - 1.0) * 100.0

    mac_m = pd.read_csv(PROCESSED_DIR / "macro_monthly.csv")
    mac_m["Trimestru"] = pd.to_datetime(mac_m["Luna"] + "-01").dt.year.astype(str) + "-Q" + pd.to_datetime(mac_m["Luna"] + "-01").dt.quarter.astype(str)
    mac_q = mac_m.groupby("Trimestru", as_index=False)[["RO_CPI_YOY", "EURRON"]].mean()

    sp_q = pd.read_csv(PROCESSED_DIR / "spread_benchmarks_quarterly.csv")[["Trimestru", "RO_YIELD_RON_10Y", "RO_CDS_5Y"]]

    df = gdp_q.merge(mac_q, on="Trimestru", how="inner").merge(sp_q, on="Trimestru", how="inner").sort_values("Trimestru")
    df["d_REAL_GDP_YOY"] = df["REAL_GDP_YOY"].diff()
    df["d_CPI_YOY"] = df["RO_CPI_YOY"].diff()
    df["d_EURRON_PCT"] = np.log(df["EURRON"]).diff() * 100.0
    df["d_RO_YIELD_RON_10Y"] = df["RO_YIELD_RON_10Y"].diff()
    df["d_RO_CDS_5Y_BPS"] = df["RO_CDS_5Y"].diff()

    vars_mc = ["d_REAL_GDP_YOY", "d_CPI_YOY", "d_EURRON_PCT", "d_RO_YIELD_RON_10Y", "d_RO_CDS_5Y_BPS"]
    sub = df[df["Trimestru"] >= "2011-Q1"].dropna(subset=vars_mc).copy()

    X = sub[vars_mc].values
    cov_q = np.cov(X, rowvar=False, ddof=1)
    corr_q = np.corrcoef(X, rowvar=False)
    chol_q = np.linalg.cholesky(cov_q)
    recon_err = float(np.max(np.abs(chol_q @ chol_q.T - cov_q)))

    # Annualized std deviations (quarterly std * sqrt(4) for diffusion / flow shocks)
    std_q = np.sqrt(np.diag(cov_q))
    std_ann = std_q * 2.0

    corr_df = pd.DataFrame(corr_q, index=vars_mc, columns=vars_mc)
    corr_df.to_csv(PROCESSED_DIR / "macro_shock_correlations.csv")
    chol_df = pd.DataFrame(chol_q, index=vars_mc, columns=vars_mc)
    chol_df.to_csv(PROCESSED_DIR / "cholesky_matrix.csv")

    return {
        "sample": f"{sub['Trimestru'].min()}..{sub['Trimestru'].max()}",
        "n_quarters": int(len(sub)),
        "variables": vars_mc,
        "quarterly_std": {v: round(float(s), 4) for v, s in zip(vars_mc, std_q)},
        "annualized_std": {v: round(float(s), 4) for v, s in zip(vars_mc, std_ann)},
        "cholesky_reconstruction_max_abs_err": recon_err,
        "correlations": {
            v1: {v2: round(float(corr_df.loc[v1, v2]), 4) for v2 in vars_mc}
            for v1 in vars_mc
        },
        "cholesky_lower_q": [[round(float(x), 6) for x in row] for row in chol_q],
    }


def main() -> None:
    spread_res = calibrate_sovereign_spread()
    fin_res = calibrate_financing_channels()
    mc_res = calibrate_monte_carlo_cholesky()

    with open(PROCESSED_DIR / "calibration_revenues.json", encoding="utf-8") as f:
        rev_res = json.load(f)

    prof_df = pd.read_csv(PROCESSED_DIR / "seasonal_profiles_monthly.csv")
    prof_rec = prof_df[prof_df["regime"] == "2022_2025_recent"]
    prof_hist = prof_df[prof_df["regime"] == "2014_2025_excl_2020"]
    nc_df = pd.read_csv(PROCESSED_DIR / "nowcast_2026_from_10m.csv")

    # Build unified config/calibrated_parameters.yaml for Phases 3-5
    calibrated_cfg = {
        "calibration_metadata": {
            "phase": 2,
            "calibration_window_annual": "2010-2025",
            "calibration_window_quarterly": mc_res["sample"],
            "seasonal_regime_primary": "2022_2025_recent",
        },
        "revenues": {
            "elasticities_structural": {
                "TVA": {
                    "base": "0.75*HH_CONS + 0.25*GFCF",
                    "estimated_elasticity": round(float(next(r["elasticity"] for r in rev_res["elasticities_table"] if r["spec"] == "VAT_rate_adj_COMP_d2016_d2020")), 3),
                    "model_default": 0.974,
                    "vat_gap_baseline_pct": 29.5,
                },
                "CONTRIBUTII": {
                    "base": "GROSS_PAYROLL_ANNUAL_MRON",
                    "estimated_structural": round(float(next(r["elasticity"] for r in rev_res["elasticities_table"] if r["spec"] == "CONTRIBUTII_struct_d2018_d2020")), 3),
                    "estimated_gross": round(float(next(r["elasticity"] for r in rev_res["elasticities_table"] if r["spec"] == "CONTRIBUTII_gross_2010_2025")), 3),
                    "model_default": 0.90,
                },
                "IMPOZIT_VENIT": {
                    "base": "GROSS_PAYROLL_ANNUAL_MRON",
                    "estimated_rate_adj": round(float(next(r["elasticity"] for r in rev_res["elasticities_table"] if r["spec"] == "IMPOZIT_VENIT_rate_adj_d2018_d2024_25")), 3),
                    "model_default": 0.95,
                },
                "IMPOZIT_PROFIT": {
                    "base": "NASA_B2A3G_S1_MRON",
                    "estimated_contemp": round(float(next(r["elasticity"] for r in rev_res["elasticities_table"] if r["spec"] == "IMPOZIT_PROFIT_EBE_S1_2010_2025")), 3),
                    "lag_betas": {
                        "t": round(float(rev_res["cit_distributed_lag_2010_2025"]["coefs"]["dln_ebe"]["beta"]), 3),
                        "t_minus_1": round(float(rev_res["cit_distributed_lag_2010_2025"]["coefs"]["dln_ebe_lag1"]["beta"]), 3),
                    },
                    "model_default": 1.25,
                },
                "ACCIZE": {
                    "base": "REAL_CONSUMPTION + SPECIFIC_TARIFF",
                    "estimated_real_cons": round(float(next(r["elasticity"] for r in rev_res["elasticities_table"] if r["spec"] == "ACCIZE_REAL_CONS_2010_2025")), 3),
                    "model_default_volume": 0.45,
                },
                "VEN_NEFISCALE": {
                    "base": "EXOGENOUS_SOE_DIVIDENDS_AND_GDP",
                    "model_default": 0.40,
                },
            },
            "mourre_semi_elasticity": {
                "ec_official_benchmark": 0.36,
                "empirical_edp_b9_vs_og": round(float(rev_res["semi_elasticity_output_gap_2011_2025"]["empirical_beta_d_og"]), 3),
            },
        },
        "cash_esa_bridge": {
            "cash_minus_esa_pct_gdp_2021_2025_mean": round(float(rev_res["cash_esa_bridge"]["cash_minus_esa_pct_gdp_2021_2025"]["mean"]), 3),
            "cash_minus_esa_pct_gdp_2010_2025_mean": round(float(rev_res["cash_esa_bridge"]["cash_minus_esa_pct_gdp_2010_2025"]["mean"]), 3),
            "default_baseline_wedge_pct_gdp": -0.35,
        },
        "seasonality_2022_2025": {
            row["line"]: {
                "ytd_10m_share": round(float(row["ytd_10m_share"]), 5),
                "dec_share": round(float(row["dec_share"]), 5),
                "monthly_weights": [round(float(row[f"m{m:02d}"]), 6) for m in range(1, 13)],
            }
            for _, row in prof_rec.iterrows()
        },
        "financing_and_markets": {
            "spread_equation_eur_10y_asw_bps": {
                "r2": round(float(spread_res["quarterly_asw_10y_model"]["r2"]), 3),
                "rmse_bps": round(float(spread_res["quarterly_asw_10y_model"]["rmse_bps"]), 2),
                "coefs": {k: round(float(v["beta"]), 3) for k, v in spread_res["quarterly_asw_10y_model"]["coefs"].items()},
            },
            "spread_equation_cds_5y_bps": {
                "r2": round(float(spread_res["quarterly_cds_5y_model"]["r2"]), 3),
                "coefs": {k: round(float(v["beta"]), 3) for k, v in spread_res["quarterly_cds_5y_model"]["coefs"].items()},
            },
            "sovereign_bank_nexus": fin_res["sovereign_bank_nexus"],
            "pillar2_demand": fin_res["pillar2"],
            "retail_capacity_mron_by_year": fin_res["retail_annual_mron"],
        },
        "monte_carlo_cholesky": mc_res,
    }

    with open(CONFIG_OUT, "w", encoding="utf-8") as f:
        yaml.safe_dump(calibrated_cfg, f, sort_keys=False, allow_unicode=True)

    summary = {
        "spread": spread_res,
        "financing_channels": fin_res,
        "monte_carlo": mc_res,
        "nowcast_2026": nc_df.to_dict(orient="records"),
    }
    with open(PROCESSED_DIR / "phase2_calibration_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print("Financing, Spread & Monte Carlo calibration completed.")
    print(f"ASW 10Y R2={spread_res['quarterly_asw_10y_model']['r2']:.3f}, RMSE={spread_res['quarterly_asw_10y_model']['rmse_bps']:.1f} bps")
    print("ASW 10Y coefs:", {k: round(v["beta"], 2) for k, v in spread_res["quarterly_asw_10y_model"]["coefs"].items()})
    print("Nexus:", fin_res["sovereign_bank_nexus"])
    print("Pillar II:", fin_res["pillar2"])
    print("MC Cholesky err:", mc_res["cholesky_reconstruction_max_abs_err"], "n_quarters:", mc_res["n_quarters"])


if __name__ == "__main__":
    main()
