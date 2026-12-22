"""Phase 1b integration validation tests (runs purely on data/processed/)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

PHASE1B_REQUIRED_FILES = [
    "esa_annual_s13.csv",
    "edp_annual_deficit_debt.csv",
    "esa_quarterly_s13.csv",
    "cofog_annual_s13.csv",
    "ebe_annual_national.csv",
    "ameco_output_gap_cab.csv",
    "cash_esa_bridge_edp.csv",
    "net_expenditure_ec_pbsntm.csv",
    "pbsntm_edp_ceilings.csv",
    "drm_measures_inventory.csv",
    "vat_gap_annual.csv",
    "cnsp_baseline_vintages.csv",
    "cnsp_latest_vintage.csv",
    "labor_gross_payroll_monthly.csv",
    "labor_gross_payroll_annual.csv",
    "public_sector_posts_monthly.csv",
    "pensions_ins_annual.csv",
    "pensions_cnpp_totals_monthly.csv",
    "pensions_cnpp_republished.csv",
    "pensions_bass_parameters.csv",
    "pillar2_asf_monthly.csv",
    "pillar2_asf_annual.csv",
    "demographics_cohorts_2022_2045.csv",
    "eu_funds_pnrr_safe.csv",
    "eu_funds_cohesion_annual.csv",
    "sovereign_curves_daily_full.csv",
    "sovereign_curves_monthly_full.csv",
    "treasury_buffer_anchors.csv",
    "master_annual_panel_2006_2025.csv",
    "phase1b_audit_metrics.json",
]


def test_phase1b_files_exist() -> None:
    for fname in PHASE1B_REQUIRED_FILES:
        p = PROCESSED_DIR / fname
        assert p.exists(), f"Missing Phase 1b file: {fname}"
        assert p.stat().st_size > 10, f"Empty Phase 1b file: {fname}"


def test_master_annual_panel_completeness_and_cash_esa() -> None:
    df = pd.read_csv(PROCESSED_DIR / "master_annual_panel_2006_2025.csv")
    assert len(df) == 20, f"Expected 20 rows (2006-2025), got {len(df)}"
    assert set(df["An"].tolist()) == set(range(2006, 2026)), "Missing years in 2006-2025"

    cal = df[df["An"].between(2010, 2025)]
    critical_cols = [
        "VENITURI",
        "CHELTUIELI",
        "SOLD",
        "ESA_TR_MRON",
        "ESA_TE_MRON",
        "EDP_B9_MRON",
        "EDP_B9_PCT_GDP",
        "EDP_GD_PCT_GDP",
        "ESA_GDP_MRON",
        "AMECO_AVGDGP",
        "NASA_B2A3G_S1_MRON",
        "GROSS_PAYROLL_ANNUAL_MRON",
        "AVG_GROSS_WAGE_RON",
        "EMPLOYEES_AVG",
        "PILLAR2_GOV_BONDS_MRON",
    ]
    for col in critical_cols:
        missing = int(cal[col].isna().sum())
        assert missing == 0, f"Unexpected nulls in 2010-2025 for {col}: {missing}"

    # Verify 2024 and 2025 Cash vs ESA direction & range
    r2024 = df[df["An"] == 2024].iloc[0]
    r2025 = df[df["An"] == 2025].iloc[0]
    assert -9.8 < r2024["EDP_B9_PCT_GDP"] < -8.8, f"Unexpected 2024 ESA B9 % GDP: {r2024['EDP_B9_PCT_GDP']}"
    assert -8.3 < r2025["EDP_B9_PCT_GDP"] < -7.5, f"Unexpected 2025 ESA B9 % GDP: {r2025['EDP_B9_PCT_GDP']}"
    assert r2024["EDP_B9_PCT_GDP"] < r2024["CASH_B9_PCT_GDP"], "In 2024 ESA deficit should exceed cash deficit"


def test_sovereign_curves_eur_usd_populated() -> None:
    cur = pd.read_csv(PROCESSED_DIR / "sovereign_curves_daily_full.csv", low_memory=False)
    assert cur["Data"].max() >= "2026-12-01", f"Curves end too early: {cur['Data'].max()}"
    assert cur["RO_YIELD_EUR_10Y"].notna().sum() > 2500, "EUR 10Y curve underpopulated"
    assert cur["RO_YIELD_USD_10Y"].notna().sum() > 3000, "USD 10Y curve underpopulated"
    assert cur["RO_YIELD_RON_10Y"].notna().sum() > 1000, "RON 10Y curve underpopulated"


def test_demographics_cohorts_identity() -> None:
    demo = pd.read_csv(PROCESSED_DIR / "demographics_cohorts_2022_2045.csv")
    assert len(demo) >= 20, "Demographics table too short"
    assert demo["COHORT_SUM_DIFF"].abs().max() < 5.0, "Cohort sum does not match TOTAL"


def main() -> int:
    for fn in [
        test_phase1b_files_exist,
        test_master_annual_panel_completeness_and_cash_esa,
        test_sovereign_curves_eur_usd_populated,
        test_demographics_cohorts_identity,
    ]:
        fn()
        print(f"PASS: {fn.__name__}")
    print("All Phase 1b integration tests passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
