"""Phase 1 validation tests for ingested canonical datasets (runs purely on data/processed/)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"

REQUIRED_FILES = [
    "bgc_annual_cash.csv",
    "bgc_monthly_cash.csv",
    "bgc_cumulat_cash.csv",
    "bgc_details_catalog.csv",
    "bgc_details_eu_and_extra.csv",
    "macro_monthly.csv",
    "macro_daily_financial.csv",
    "macro_monthly_yields_fx.csv",
    "macro_quarterly_gdp.csv",
    "macro_annual_gdp.csv",
    "debt_quarterly_esa.csv",
    "debt_service_projections_2026_2035.csv",
    "financing_retail_tezaur_fidelis.csv",
    "financing_eurobonds.csv",
    "debt_holders_bnr.csv",
    "banking_sector_catalog.csv",
    "banking_sector_annual.csv",
    "banking_sector_monthly.csv",
    "external_sector_catalog.csv",
    "external_sector_annual.csv",
    "phase1_audit_metrics.json",
]


def test_required_files_exist_and_nonempty() -> None:
    for fname in REQUIRED_FILES:
        p = PROCESSED_DIR / fname
        assert p.exists(), f"Missing processed file: {fname}"
        assert p.stat().st_size > 10, f"Empty processed file: {fname}"


def test_bgc_accounting_identities_and_anchors() -> None:
    ann = pd.read_csv(PROCESSED_DIR / "bgc_annual_cash.csv")
    assert len(ann) >= 20, f"Expected >=20 annual rows (2006-2025), got {len(ann)}"
    max_diff_ann = (ann["VENITURI"] - ann["CHELTUIELI"] - ann["SOLD"]).abs().max()
    assert max_diff_ann < 0.2, f"Annual SOLD identity diff too large: {max_diff_ann}"

    # Verify 2025 empirical anchors
    r2025 = ann[ann["An"] == 2025].iloc[0]
    assert abs(r2025["VENITURI"] - 662698.17) < 5.0, f"Unexpected 2025 VENITURI: {r2025['VENITURI']}"
    assert abs(r2025["CHELTUIELI"] - 808731.41) < 5.0, f"Unexpected 2025 CHELTUIELI: {r2025['CHELTUIELI']}"
    assert abs(r2025["SOLD"] - (-146033.24)) < 5.0, f"Unexpected 2025 SOLD: {r2025['SOLD']}"

    # Verify cumulative YTD 2006-01 .. 2026-10
    cum = pd.read_csv(PROCESSED_DIR / "bgc_cumulat_cash.csv")
    max_diff_cum = (cum["VENITURI"] - cum["CHELTUIELI"] - cum["SOLD"]).abs().max()
    assert max_diff_cum < 0.2, f"Cumulative SOLD identity diff too large: {max_diff_cum}"

    r2026_10 = cum[cum["Luna"] == "2026-10"].iloc[0]
    assert abs(r2026_10["SOLD"] - (-81878.07)) < 5.0, f"Unexpected 2026-10 SOLD: {r2026_10['SOLD']}"


def test_macro_and_financing_coherence() -> None:
    gdp_ann = pd.read_csv(PROCESSED_DIR / "macro_annual_gdp.csv")
    years = set(gdp_ann["An"].tolist())
    for y in range(2007, 2026):
        assert y in years, f"Missing full annual GDP year: {y}"
    assert gdp_ann["Q_NSA_NOM_GDP"].isna().sum() == 0, "Unexpected NaNs in annual nominal GDP"

    daily = pd.read_csv(PROCESSED_DIR / "macro_daily_financial.csv", low_memory=False)
    assert daily["Data"].max() >= "2026-11-01", f"Daily macro ends too early: {daily['Data'].max()}"
    assert daily["RO_YIELD_RON_10Y"].dropna().shape[0] > 1000, "Missing RON 10Y yields"

    proj = pd.read_csv(PROCESSED_DIR / "debt_service_projections_2026_2035.csv")
    assert len(proj) > 100, "Debt service projections unexpectedly small"

    ret = pd.read_csv(PROCESSED_DIR / "financing_retail_tezaur_fidelis.csv")
    assert len(ret) > 50, "Retail Tezaur/Fidelis subscriptions unexpectedly small"

    eb = pd.read_csv(PROCESSED_DIR / "financing_eurobonds.csv")
    assert len(eb) > 20, "Eurobond issuances unexpectedly small"


def main() -> int:
    tests = [
        test_required_files_exist_and_nonempty,
        test_bgc_accounting_identities_and_anchors,
        test_macro_and_financing_coherence,
    ]
    for fn in tests:
        fn()
        print(f"PASS: {fn.__name__}")
    print("All Phase 1 validation tests passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
