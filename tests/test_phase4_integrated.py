"""Phase 4 test suite: coupled BGC-Financing-Debt-ESA-Macro fixed point, identities, and stress tests."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.models.bgc_engine import _macro_cfg_to_df
from src.models.integrated_solver import load_phase4_inputs, run_integrated_model


class TestPhase4Integrated(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.inp = load_phase4_inputs()
        cls.base_res = run_integrated_model(
            start_year=2024, end_year=2031, scenario_overrides=None, enable_macro_feedback=True, inputs=cls.inp
        )
        cls.bp = cls.base_res["panel"].set_index("year")

    def test_fixed_point_convergence_and_interest_coupling(self) -> None:
        self.assertTrue(self.base_res["converged"])
        self.assertLessEqual(self.base_res["iterations"], 30)
        self.assertLess(self.base_res["final_max_diff"], 1e-3)

        f = self.bp.loc[2026:2031]
        max_int_gap = (f["DOBANZI"] - f["DOBANZI_ENDOGENOUS_MRON"]).abs().max()
        self.assertLess(float(max_int_gap), 1e-2)
        # Verify 2026 endogenous interest aligns within +/- 2 mld RON of 10M seasonal nowcast (65.84 mld)
        self.assertAlmostEqual(float(self.bp.loc[2026, "DOBANZI"]), 65837.13, delta=2000.0)

    def test_exact_2024_2025_esa_and_debt_anchors(self) -> None:
        self.assertAlmostEqual(float(self.bp.loc[2024, "ESA_B9_MRON"]), -161733.7, places=1)
        self.assertAlmostEqual(float(self.bp.loc[2025, "ESA_B9_MRON"]), -149730.5, places=1)
        self.assertAlmostEqual(float(self.bp.loc[2024, "ESA_D41_MRON"]), 42555.7, places=1)
        self.assertAlmostEqual(float(self.bp.loc[2025, "ESA_D41_MRON"]), 54293.4, places=1)
        self.assertAlmostEqual(float(self.bp.loc[2024, "EDP_DEBT_MRON"]), 964807.9, places=1)
        self.assertAlmostEqual(float(self.bp.loc[2025, "EDP_DEBT_MRON"]), 1137587.2, places=1)
        # Exact EC 2025 net expenditure growth benchmark (~1.32%)
        self.assertAlmostEqual(float(self.bp.loc[2025, "NET_EXP_GROWTH_PCT"]), 1.318, delta=0.05)

    def test_gfn_instruments_and_snowball_identities(self) -> None:
        f = self.bp.loc[2026:2031]
        self.assertLess(float(f["ISS_SUM_DIFF_MRON"].abs().max()), 1e-6)
        gfn_check = (
            -f["SOLD"] + f["REDEMPTIONS_TOTAL_MRON"] + f["BUFFER_CHANGE_MRON"] - f["GFN_MRON"]
        ).abs().max()
        self.assertLess(float(gfn_check), 1e-6)

        # Snowball identity across 2025-2031
        sn = self.bp.loc[2025:2031]
        self.assertLess(float(sn["DEBT_DECOMP_DIFF"].abs().max()), 1e-6)

    def test_doom_loop_and_stress_monotonicity(self) -> None:
        # 1. Spread shock +100 bps from 2027+
        sc_sp = run_integrated_model(
            2024, 2031, {"spread_shock_bps": {y: 100.0 for y in range(2027, 2032)}}, True, inputs=self.inp, _baseline_ref=self.base_res["panel"]
        )
        self.assertTrue(sc_sp["converged"])
        sp = sc_sp["panel"].set_index("year")
        self.assertGreater(float(sp.loc[2031, "ASW_10Y_EUR_BPS"]), float(self.bp.loc[2031, "ASW_10Y_EUR_BPS"]) + 100.0)
        self.assertGreater(float(sp.loc[2031, "DOBANZI"]), float(self.bp.loc[2031, "DOBANZI"]))
        self.assertLess(float(sp.loc[2031, "ESA_B9_PCT_GDP"]), float(self.bp.loc[2031, "ESA_B9_PCT_GDP"]))
        self.assertGreater(float(sp.loc[2031, "EDP_DEBT_PCT_GDP"]), float(self.bp.loc[2031, "EDP_DEBT_PCT_GDP"]))

        # 2. Statutory L360 pensions
        sc_l360 = run_integrated_model(
            2024, 2031, {"pension_mode": "statutory_l360"}, True, inputs=self.inp, _baseline_ref=self.base_res["panel"]
        )
        self.assertTrue(sc_l360["converged"])
        p_l360 = sc_l360["panel"].set_index("year")
        self.assertGreater(float(p_l360.loc[2028, "NET_EXP_GROWTH_PCT"]), float(self.bp.loc[2028, "NET_EXP_GROWTH_PCT"]))
        self.assertGreater(float(p_l360.loc[2031, "EDP_DEBT_PCT_GDP"]), float(self.bp.loc[2031, "EDP_DEBT_PCT_GDP"]))

        # 3. FX depreciation +10% EUR/RON from 2027+
        raw_m = _macro_cfg_to_df(self.inp["macro_cfg"]).set_index("year")
        fx_ov = {y: {"eur_ron_avg": float(raw_m.loc[y, "eur_ron_avg"]) * 1.10} for y in range(2027, 2032)}
        sc_fx = run_integrated_model(
            2024, 2031, {"macro_override": fx_ov}, True, inputs=self.inp, _baseline_ref=self.base_res["panel"]
        )
        self.assertTrue(sc_fx["converged"])
        p_fx = sc_fx["panel"].set_index("year")
        self.assertGreater(float(p_fx.loc[2027, "FX_REVAL_MRON"]), float(self.bp.loc[2027, "FX_REVAL_MRON"]) + 30000.0)
        self.assertGreater(float(p_fx.loc[2031, "EDP_DEBT_PCT_GDP"]), float(self.bp.loc[2031, "EDP_DEBT_PCT_GDP"]) + 2.0)

        # 4. Consolidation +1 pp VAT from 2027+ improves DRM, ESA B.9, and lowers debt
        sc_vat = run_integrated_model(
            2024, 2031, {"vat_standard_pp": {y: 1.0 for y in range(2027, 2032)}}, True, inputs=self.inp, _baseline_ref=self.base_res["panel"]
        )
        self.assertTrue(sc_vat["converged"])
        p_vat = sc_vat["panel"].set_index("year")
        self.assertGreater(float(p_vat.loc[2027, "DRM_INCREMENTAL_MRON"]), float(self.bp.loc[2027, "DRM_INCREMENTAL_MRON"]) + 3000.0)
        self.assertLess(float(p_vat.loc[2031, "EDP_DEBT_PCT_GDP"]), float(self.bp.loc[2031, "EDP_DEBT_PCT_GDP"]))

    def test_macro_feedback_channel_eu_cut(self) -> None:
        eu_ov = {"eu_cohesion_mult": 0.80, "pnrr_grant_mult": 0.80, "pnrr_loan_mult": 0.80}
        no_fb = run_integrated_model(2024, 2031, eu_ov, enable_macro_feedback=False, inputs=self.inp)["panel"].set_index("year")
        with_fb = run_integrated_model(
            2024, 2031, eu_ov, enable_macro_feedback=True, inputs=self.inp, _baseline_ref=self.base_res["panel"]
        )["panel"].set_index("year")

        # Macro feedback lowers GDP when EU capex is cut and raises Debt/GDP & widens deficit vs static partial-equilibrium
        self.assertLess(float(with_fb.loc[2027, "nominal_gdp_mron"]), float(no_fb.loc[2027, "nominal_gdp_mron"]))
        self.assertLess(float(with_fb.loc[2031, "ESA_B9_PCT_GDP"]), float(no_fb.loc[2031, "ESA_B9_PCT_GDP"]))
        self.assertGreater(float(with_fb.loc[2031, "EDP_DEBT_PCT_GDP"]), float(no_fb.loc[2031, "EDP_DEBT_PCT_GDP"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
