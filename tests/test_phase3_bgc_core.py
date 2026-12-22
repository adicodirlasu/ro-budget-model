"""Phase 3 test suite: BGC core accounting identities, EU rules, backcast accuracy, policy levers, and monthly path."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.models.bgc_engine import (
    build_monthly_path_2026_2027,
    extract_realized_bgc_year,
    load_phase3_inputs,
    run_bgc_projection,
    run_insample_validation,
)


class TestPhase3BGCCore(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.inp = load_phase3_inputs()
        cls.baseline = run_bgc_projection(start_year=2024, end_year=2031, base_year=2025, inputs=cls.inp)
        cls.monthly = build_monthly_path_2026_2027(cls.baseline, inputs=cls.inp)
        cls.val_df = run_insample_validation(inputs=cls.inp)

    def test_exact_historical_reconciliation_2024_2025(self) -> None:
        bgc_a = self.inp["bgc_annual"].set_index("An")
        for y in (2024, 2025):
            rec = extract_realized_bgc_year(y, self.inp)
            row_base = self.baseline[self.baseline["year"] == y].iloc[0]
            for col in ("VENITURI", "CHELTUIELI", "SOLD", "TVA", "PERSONAL", "DOBANZI", "ASISTENTA_SOCIALA"):
                self.assertAlmostEqual(rec[col], float(bgc_a.loc[y, col]), places=6)
                self.assertAlmostEqual(float(row_base[col]), float(bgc_a.loc[y, col]), places=6)

    def test_zero_accounting_residuals_all_years(self) -> None:
        self.assertEqual(list(self.baseline["year"]), [2024, 2025, 2026, 2027, 2028, 2029, 2030, 2031])
        self.assertLess(self.baseline["REV_IDENTITY_DIFF"].abs().max(), 1e-6)
        self.assertLess(self.baseline["EXP_IDENTITY_DIFF"].abs().max(), 1e-6)
        self.assertLess(self.baseline["SOLD_IDENTITY_DIFF"].abs().max(), 1e-6)

    def test_eu_grant_neutrality_vs_loan_deficit_impact(self) -> None:
        base_27 = self.baseline[self.baseline["year"] == 2027].iloc[0]

        # 1. Matched EU grant (+5,000 mRON exp & +5,000 mRON rev => zero deficit impact)
        sc_gr = run_bgc_projection(
            start_year=2026,
            end_year=2031,
            scenario_overrides={"eu_grant_matched_shock_mron": {2027: 5000.0}},
            inputs=self.inp,
        )
        gr_27 = sc_gr[sc_gr["year"] == 2027].iloc[0]
        self.assertAlmostEqual(float(gr_27["VENITURI"] - base_27["VENITURI"]), 5000.0, places=6)
        self.assertAlmostEqual(float(gr_27["CHELTUIELI"] - base_27["CHELTUIELI"]), 5000.0, places=6)
        self.assertAlmostEqual(float(gr_27["SOLD"] - base_27["SOLD"]), 0.0, places=6)

        # 2. EU concessional loan (+5,000 mRON PNRR/SAFE loan exp => 0 rev, -5,000 mRON SOLD)
        sc_ln = run_bgc_projection(
            start_year=2026,
            end_year=2031,
            scenario_overrides={"eu_loan_shock_mron": {2027: 5000.0}},
            inputs=self.inp,
        )
        ln_27 = sc_ln[sc_ln["year"] == 2027].iloc[0]
        self.assertAlmostEqual(float(ln_27["VENITURI"] - base_27["VENITURI"]), 0.0, places=6)
        self.assertAlmostEqual(float(ln_27["CHELTUIELI"] - base_27["CHELTUIELI"]), 5000.0, places=6)
        self.assertAlmostEqual(float(ln_27["SOLD"] - base_27["SOLD"]), -5000.0, places=6)

    def test_insample_2024_to_2025_backcast_accuracy(self) -> None:
        v = self.val_df.set_index("line")
        self.assertLess(abs(float(v.loc["VENITURI", "error_pct"])), 2.5)
        self.assertLess(abs(float(v.loc["CHELTUIELI", "error_pct"])), 1.0)
        self.assertLess(abs(float(v.loc["SOLD", "error_pp_gdp"])), 0.75)

    def test_policy_switches_and_interest_interface(self) -> None:
        base_f = self.baseline[self.baseline["year"] >= 2026].set_index("year")

        # Statutory L360 pensions raise ASISTENTA_SOCIALA & widen deficit from 2027+
        sc_stat = run_bgc_projection(
            start_year=2026,
            end_year=2031,
            scenario_overrides={"pension_mode": "statutory_l360"},
            inputs=self.inp,
        ).set_index("year")
        for y in range(2027, 2032):
            self.assertGreater(float(sc_stat.loc[y, "ASISTENTA_SOCIALA"]), float(base_f.loc[y, "ASISTENTA_SOCIALA"]))
            self.assertLess(float(sc_stat.loc[y, "SOLD"]), float(base_f.loc[y, "SOLD"]))

        # +1 pp VAT raises TVA & improves SOLD
        sc_vat = run_bgc_projection(
            start_year=2026,
            end_year=2031,
            scenario_overrides={"vat_standard_pp": {y: 1.0 for y in range(2027, 2032)}},
            inputs=self.inp,
        ).set_index("year")
        for y in range(2027, 2032):
            self.assertGreater(float(sc_vat.loc[y, "TVA"]), float(base_f.loc[y, "TVA"]))
            self.assertGreater(float(sc_vat.loc[y, "SOLD"]), float(base_f.loc[y, "SOLD"]))

        # Explicit interest_override interface passes 1:1 into DOBANZI and SOLD (for Phase 4 coupling)
        sc_int = run_bgc_projection(
            start_year=2026,
            end_year=2031,
            scenario_overrides={"interest_override": {2028: float(base_f.loc[2028, "DOBANZI"]) + 4000.0}},
            inputs=self.inp,
        ).set_index("year")
        self.assertAlmostEqual(float(sc_int.loc[2028, "DOBANZI"] - base_f.loc[2028, "DOBANZI"]), 4000.0, places=6)
        self.assertAlmostEqual(float(sc_int.loc[2028, "SOLD"] - base_f.loc[2028, "SOLD"]), -4000.0, places=6)

    def test_monthly_2026_2027_reconciliation(self) -> None:
        m = self.monthly
        self.assertEqual(len(m), 24)
        self.assertEqual(int(m[m["year"] == 2026]["is_observed"].sum()), 10)
        self.assertEqual(int(m[m["year"] == 2027]["is_observed"].sum()), 0)

        # Vertical identity every month
        vdiff = (m["VENITURI"] - m["CHELTUIELI"] - m["SOLD"]).abs().max()
        self.assertLess(vdiff, 1e-6)

        # Observed 2026-01..2026-10 lock against bgc_monthly_cash.csv
        bgc_m26 = self.inp["bgc_monthly"]
        bgc_m26 = bgc_m26[bgc_m26["Luna"].str.startswith("2026-")].sort_values("Luna").reset_index(drop=True)
        m26_obs = m[m["Luna"] <= "2026-10"].sort_values("Luna").reset_index(drop=True)
        for col in ("VENITURI", "CHELTUIELI", "SOLD", "TVA", "PERSONAL", "ASISTENTA_SOCIALA", "DOBANZI"):
            self.assertLess((m26_obs[col] - bgc_m26[col]).abs().max(), 1e-6)

        # Horizontal annual sums match annual baseline exactly
        ann = self.baseline.set_index("year")
        for y in (2026, 2027):
            my = m[m["year"] == y]
            for col in ("VENITURI", "CHELTUIELI", "SOLD", "TVA", "ACCIZE", "CONTRIBUTII", "PERSONAL", "DOBANZI", "ASISTENTA_SOCIALA", "CAPITAL"):
                self.assertAlmostEqual(float(my[col].sum()), float(ann.loc[y, col]), places=6)


if __name__ == "__main__":
    unittest.main(verbosity=2)
