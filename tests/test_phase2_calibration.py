"""Phase 2 calibration validation tests (runs purely on config/ and data/processed/)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

PROJECT_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
CALIBRATED_YAML = PROJECT_DIR / "config" / "calibrated_parameters.yaml"


def test_calibrated_yaml_and_files() -> None:
    assert CALIBRATED_YAML.exists(), "Missing config/calibrated_parameters.yaml"
    with open(CALIBRATED_YAML, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    for sec in ["revenues", "cash_esa_bridge", "seasonality_2022_2025", "financing_and_markets", "monte_carlo_cholesky"]:
        assert sec in cfg, f"Missing section {sec} in calibrated_parameters.yaml"

    el = cfg["revenues"]["elasticities_structural"]
    assert 0.7 <= el["TVA"]["model_default"] <= 1.2
    assert 0.6 <= el["CONTRIBUTII"]["model_default"] <= 1.15
    assert 0.8 <= el["IMPOZIT_PROFIT"]["model_default"] <= 1.6


def test_seasonality_and_nowcast() -> None:
    prof = pd.read_csv(PROCESSED_DIR / "seasonal_profiles_monthly.csv")
    month_cols = [f"m{m:02d}" for m in range(1, 13)]
    sums = prof[month_cols].sum(axis=1)
    assert (sums - 1.0).abs().max() < 1e-5, f"Monthly weights do not sum to 1: {sums.tolist()}"

    rec = prof[prof["regime"] == "2022_2025_recent"]
    cap_dec = float(rec.loc[rec["line"] == "CAPITAL", "dec_share"].iloc[0])
    assert cap_dec > 0.15, f"Expected December CAPEX spike >15%, got {cap_dec}"

    nc = pd.read_csv(PROCESSED_DIR / "nowcast_2026_from_10m.csv")
    ven = float(nc.loc[nc["line"] == "VENITURI", "nowcast_2026_recent_mron"].iloc[0])
    che = float(nc.loc[nc["line"] == "CHELTUIELI", "nowcast_2026_recent_mron"].iloc[0])
    sol = float(nc.loc[nc["line"] == "SOLD", "nowcast_2026_recent_mron"].iloc[0])
    assert abs((ven - che) - sol) < 1e-4, "Nowcast SOLD identity violated"
    assert -160000.0 < sol < -90000.0, f"Nowcast 2026 SOLD out of plausible range: {sol}"


def test_spread_and_cholesky() -> None:
    with open(PROCESSED_DIR / "phase2_calibration_summary.json", encoding="utf-8") as f:
        s = json.load(f)

    asw = s["spread"]["quarterly_asw_10y_model"]
    assert asw["r2"] > 0.70, f"Spread R2 unexpectedly low: {asw['r2']}"
    assert asw["coefs"]["DEBT_FILL"]["beta"] > 0, "Debt coefficient in spread should be positive"
    assert asw["coefs"]["DEFICIT_MAG_PCT"]["beta"] > 0, "Deficit coefficient in spread should be positive"

    mc = s["monte_carlo"]
    assert mc["n_quarters"] >= 50, f"Too few quarters for MC Cholesky: {mc['n_quarters']}"
    assert mc["cholesky_reconstruction_max_abs_err"] < 1e-9, "Cholesky reconstruction error too high"

    corr = pd.read_csv(PROCESSED_DIR / "macro_shock_correlations.csv", index_col=0)
    assert corr.shape == (5, 5)
    assert np.allclose(np.diag(corr.values), 1.0, atol=1e-6)


def main() -> int:
    for fn in [test_calibrated_yaml_and_files, test_seasonality_and_nowcast, test_spread_and_cholesky]:
        fn()
        print(f"PASS: {fn.__name__}")
    print("All Phase 2 calibration tests passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
