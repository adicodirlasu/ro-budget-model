#!/usr/bin/env python3
"""Tests for sibling macro models bridge (RO-GDP & RO-INFL) and expanded policy levers."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from src.etl.sync_sibling_macro_models import sync_sibling_macro_models
from src.models.integrated_solver import load_phase4_inputs, load_sibling_macro_regimes, run_integrated_model


class TestPolicyAndMacroBridge(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.inp = load_phase4_inputs()
        cls.base_res = run_integrated_model(2024, 2031, {}, True, inputs=cls.inp)
        cls.base_p = cls.base_res["panel"].set_index("year")
        cls.ref_csv = pd.read_csv(PROJECT_DIR / "data" / "processed" / "phase4_integrated_baseline_2024_2031.csv").set_index("year")

    def test_sibling_macro_regimes_schema_and_fallback(self) -> None:
        data = load_sibling_macro_regimes()
        expected_regimes = {"cnsp_baseline", "internal_models_baseline", "internal_models_adverse", "internal_models_favorable"}
        self.assertEqual(set(data["regimes"].keys()), expected_regimes)

        for rid in expected_regimes:
            ann = data["regimes"][rid]["annual"]
            for y in range(2024, 2032):
                self.assertIn(str(y), ann)
                self.assertIn("nominal_gdp_mron", ann[str(y)])
                self.assertIn("cpi_avg_pct", ann[str(y)])
                self.assertIn("eur_ron_avg", ann[str(y)])

        gdp = data["ro_gdp"]
        self.assertGreaterEqual(len(gdp["quarterly_forecast"]), 8)
        self.assertIn("RO_HH_CONS_QOQ", gdp["mint_reconciliation"]["reconciled_pp_contributions"])
        self.assertIn("RO_GVA_IND_QOQ", gdp["gva_components_q4"])

        infl = data["ro_infl"]
        self.assertGreaterEqual(len(infl["periods"]), 20)
        self.assertEqual(len(infl["components"]["codes"]), 8)
        for sc in ("baseline", "adverse_energy", "disinflation_fast"):
            self.assertIn(sc, infl["scenarios"])
            self.assertIn("IPC_TOTAL_INDEX", infl["scenarios"][sc])

        # Verify fallback execution succeeds cleanly even in sandbox
        fb = sync_sibling_macro_models(write_outputs=False)
        self.assertIn(fb["sync_status"], ("live_synced", "fallback_cached_config"))

    def test_backwards_compatibility_cnsp_baseline(self) -> None:
        self.assertTrue(self.base_res["converged"])
        for y in range(2026, 2032):
            self.assertAlmostEqual(
                float(self.base_p.loc[y, "EDP_DEBT_PCT_GDP"]),
                float(self.ref_csv.loc[y, "EDP_DEBT_PCT_GDP"]),
                places=4,
            )
            self.assertAlmostEqual(
                float(self.base_p.loc[y, "ESA_B9_PCT_GDP"]),
                float(self.ref_csv.loc[y, "ESA_B9_PCT_GDP"]),
                places=4,
            )

    def test_all_macro_regimes_converge(self) -> None:
        for reg in ("cnsp_baseline", "internal_models_baseline", "internal_models_adverse", "internal_models_favorable"):
            res = run_integrated_model(2024, 2031, {"macro_regime": reg}, True, inputs=self.inp)
            self.assertTrue(res["converged"], f"Regime {reg} failed to converge")
            self.assertLessEqual(res["iterations"], 28)
            p = res["panel"]
            self.assertLess(float(p["REV_IDENTITY_DIFF"].abs().max()), 1e-6)
            self.assertLess(float(p["EXP_IDENTITY_DIFF"].abs().max()), 1e-6)
            self.assertLess(float(p[p["year"] >= 2026]["ISS_SUM_DIFF_MRON"].abs().max()), 1e-6)
            self.assertLess(float(p[p["year"] >= 2025]["DEBT_DECOMP_DIFF"].abs().max()), 1e-9)

        # Ordering check: favorable < baseline < adverse debt/GDP 2031
        d_fav = float(run_integrated_model(2024, 2031, {"macro_regime": "internal_models_favorable"}, True, inputs=self.inp)["panel"].set_index("year").loc[2031, "EDP_DEBT_PCT_GDP"])
        d_bas = float(run_integrated_model(2024, 2031, {"macro_regime": "internal_models_baseline"}, True, inputs=self.inp)["panel"].set_index("year").loc[2031, "EDP_DEBT_PCT_GDP"])
        d_adv = float(run_integrated_model(2024, 2031, {"macro_regime": "internal_models_adverse"}, True, inputs=self.inp)["panel"].set_index("year").loc[2031, "EDP_DEBT_PCT_GDP"])
        self.assertLess(d_fav, d_bas)
        self.assertLess(d_bas, d_adv)

    def test_minimum_wage_transmission_and_identities(self) -> None:
        res = run_integrated_model(2024, 2031, {"min_wage_hike_pct": {2027: 12.0}}, True, inputs=self.inp)
        self.assertTrue(res["converged"])
        p = res["panel"].set_index("year")
        self.assertGreater(p.loc[2027, "CONTRIBUTII"], self.base_p.loc[2027, "CONTRIBUTII"] + 3000.0)
        self.assertGreater(p.loc[2027, "IMPOZIT_VENIT"], self.base_p.loc[2027, "IMPOZIT_VENIT"] + 900.0)
        self.assertGreater(p.loc[2027, "PERSONAL"], self.base_p.loc[2027, "PERSONAL"] + 1500.0)
        self.assertLess(abs(float(p["REV_IDENTITY_DIFF"].abs().max())), 1e-6)
        self.assertLess(abs(float(p["EXP_IDENTITY_DIFF"].abs().max())), 1e-6)
        self.assertLess(abs(float(p.loc[2026:, "ISS_SUM_DIFF_MRON"].abs().max())), 1e-6)
        self.assertLess(abs(float(p.loc[2025:, "DEBT_DECOMP_DIFF"].abs().max())), 1e-9)

    def test_tax_and_social_level_shifts_are_one_time(self) -> None:
        # +10% excise level shift applied from 2027..2031 must lift 2027 by ~10%, NOT compound 10% every year!
        ov = {"excise_level_shift_pct": {y: 10.0 for y in range(2027, 2032)}}
        res = run_integrated_model(2024, 2031, ov, False, inputs=self.inp)
        p = res["panel"].set_index("year")
        ratio_27 = float(p.loc[2027, "ACCIZE"]) / float(self.base_p.loc[2027, "ACCIZE"])
        ratio_31 = float(p.loc[2031, "ACCIZE"]) / float(self.base_p.loc[2031, "ACCIZE"])
        self.assertAlmostEqual(ratio_27, 1.10, places=3)
        self.assertAlmostEqual(ratio_31, 1.10, places=3)

        # +2pp PIT statutory level shift from 2027..2031 -> ~1.20x level (12%/10%)
        res_pit = run_integrated_model(2024, 2031, {"pit_statutory_level_pp": {y: 2.0 for y in range(2027, 2032)}}, False, inputs=self.inp)
        pp = res_pit["panel"].set_index("year")
        self.assertAlmostEqual(float(pp.loc[2027, "IMPOZIT_VENIT"]) / float(self.base_p.loc[2027, "IMPOZIT_VENIT"]), 1.20, places=3)
        self.assertAlmostEqual(float(pp.loc[2031, "IMPOZIT_VENIT"]) / float(self.base_p.loc[2031, "IMPOZIT_VENIT"]), 1.20, places=3)

        # +5% other social benefits level shift -> ~1.05x ALTE_PRESTATII_SOCIALE
        res_os = run_integrated_model(2024, 2031, {"other_social_level_pct": {y: 5.0 for y in range(2027, 2032)}}, False, inputs=self.inp)
        po = res_os["panel"].set_index("year")
        self.assertAlmostEqual(float(po.loc[2027, "ALTE_PRESTATII_SOCIALE"]) / float(self.base_p.loc[2027, "ALTE_PRESTATII_SOCIALE"]), 1.05, places=3)
        self.assertAlmostEqual(float(po.loc[2031, "ALTE_PRESTATII_SOCIALE"]) / float(self.base_p.loc[2031, "ALTE_PRESTATII_SOCIALE"]), 1.05, places=3)

        # +2pp VPR pension delta + statutory_l360 increases PENSII_TOTAL substantially
        res_p = run_integrated_model(2024, 2031, {"pension_mode": "statutory_l360", "vpr_delta_pp": {y: 2.0 for y in range(2027, 2032)}}, True, inputs=self.inp)
        self.assertTrue(res_p["converged"])
        self.assertGreater(res_p["panel"].set_index("year").loc[2031, "PENSII_TOTAL"], self.base_p.loc[2031, "PENSII_TOTAL"] + 30000.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
