"""Phase 5 test suite: deterministic scenarios, 2.8% ESA target packages, Tornado matrix, and Cholesky Monte Carlo."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DATA_PROC = ROOT / "data" / "processed"

from src.models.integrated_solver import load_phase4_inputs
from src.models.monte_carlo import run_monte_carlo_simulation
from src.models.scenarios import build_scenario_catalog


class TestPhase5ScenariosAndMC(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.scen_sum = pd.read_csv(DATA_PROC / "phase5_scenarios_summary.csv").set_index("scenario_id")
        cls.scen_paths = pd.read_csv(DATA_PROC / "phase5_scenarios_paths_2024_2031.csv")
        cls.tornado = pd.read_csv(DATA_PROC / "phase5_tornado_matrix.csv")
        cls.mc_base = pd.read_csv(DATA_PROC / "phase5_mc_fancharts_baseline.csv")
        cls.mc_cons = pd.read_csv(DATA_PROC / "phase5_mc_fancharts_consolidation.csv")
        with (DATA_PROC / "phase5_summary.json").open("r", encoding="utf-8") as fh:
            cls.mc_summary = json.load(fh)

    def test_required_phase5_deliverables_exist(self) -> None:
        for fname in (
            "phase5_scenarios_paths_2024_2031.csv",
            "phase5_scenarios_summary.csv",
            "phase5_tornado_matrix.csv",
            "phase5_mc_fancharts_baseline.csv",
            "phase5_mc_fancharts_consolidation.csv",
            "phase5_summary.json",
        ):
            p = DATA_PROC / fname
            self.assertTrue(p.exists(), f"Missing {p}")
            self.assertGreater(p.stat().st_size, 100, f"Empty {p}")

    def test_all_8_scenarios_converge_and_consolidation_hits_target(self) -> None:
        self.assertEqual(len(self.scen_sum), 8)
        self.assertTrue(bool(self.scen_sum["converged"].all()))

        # All 3 consolidation packages reach ~ -2.80% GDP ESA in 2031 (+/- 0.15 pp)
        for sid in ("S1_PBSNTM_Mixt_28", "S2_Consolidare_Venituri", "S3_Consolidare_Cheltuieli"):
            esa31 = float(self.scen_sum.loc[sid, "ESA_B9_2031_PCT_GDP"])
            self.assertGreaterEqual(esa31, -2.95, f"{sid} ESA 2031 = {esa31}")
            self.assertLessEqual(esa31, -2.65, f"{sid} ESA 2031 = {esa31}")
            self.assertLess(
                float(self.scen_sum.loc[sid, "EDP_DEBT_2031_PCT_GDP"]),
                float(self.scen_sum.loc["S0_Baseline", "EDP_DEBT_2031_PCT_GDP"]),
            )

        # Adverse scenarios worsen ESA deficit and raise 2031 Debt/GDP strictly above Baseline
        for sid in ("S4_Derapaj_L360_Social", "S5_Stagflatie_Recesiune", "S6_Downgrade_Junk", "S7_EU_Absorbtie_Minus_25"):
            self.assertLess(
                float(self.scen_sum.loc[sid, "ESA_B9_2031_PCT_GDP"]),
                float(self.scen_sum.loc["S0_Baseline", "ESA_B9_2031_PCT_GDP"]),
            )
            self.assertGreater(
                float(self.scen_sum.loc[sid, "EDP_DEBT_2031_PCT_GDP"]),
                float(self.scen_sum.loc["S0_Baseline", "EDP_DEBT_2031_PCT_GDP"]),
            )

    def test_tornado_monotonicity(self) -> None:
        self.assertEqual(len(self.tornado), 8)
        for _, r in self.tornado.iterrows():
            # Adverse shock lowers ESA balance (negative delta) and raises Debt (positive delta)
            self.assertLess(float(r["delta_esa_2031_adverse_pp"]), 0.0)
            self.assertGreater(float(r["delta_esa_2031_favorable_pp"]), 0.0)
            self.assertGreater(float(r["delta_debt_2031_adverse_pp"]), 0.0)
            self.assertLess(float(r["delta_debt_2031_favorable_pp"]), 0.0)

    def test_mc_quantiles_monotonic_and_risk_reduction(self) -> None:
        for df in (self.mc_base, self.mc_cons):
            sub = df[df["year"] >= 2026].dropna(subset=["p10", "p25", "p50", "p75", "p90"])
            self.assertTrue((sub["p10"] <= sub["p25"]).all())
            self.assertTrue((sub["p25"] <= sub["p50"]).all())
            self.assertTrue((sub["p50"] <= sub["p75"]).all())
            self.assertTrue((sub["p75"] <= sub["p90"]).all())

        r_base = self.mc_summary["S0_Baseline_risk"]
        r_cons = self.mc_summary["S1_PBSNTM_Mixt_28_risk"]
        self.assertEqual(int(r_base["n_sims"]), 500)
        self.assertGreaterEqual(int(r_base["n_converged"]), 490)
        self.assertGreaterEqual(int(r_cons["n_converged"]), 490)

        # Consolidation strictly lowers >70% debt tail risk and increases probability of achieving <=3% ESA deficit
        self.assertLess(float(r_cons["prob_debt_2031_gt_70_pct"]), float(r_base["prob_debt_2031_gt_70_pct"]))
        self.assertGreater(float(r_cons["prob_esa_2031_ge_minus_3_0_pct"]), float(r_base["prob_esa_2031_ge_minus_3_0_pct"]))

    def test_mc_seed_reproducibility(self) -> None:
        inp = load_phase4_inputs()
        cat = build_scenario_catalog(inp)
        r1 = run_monte_carlo_simulation(cat["S0_Baseline"]["overrides"], n_sims=12, seed=99, inp=inp, label="T")
        r2 = run_monte_carlo_simulation(cat["S0_Baseline"]["overrides"], n_sims=12, seed=99, inp=inp, label="T")
        self.assertAlmostEqual(
            float(r1["fanchart_df"].loc[r1["fanchart_df"]["year"] == 2031, "p50"].iloc[0]),
            float(r2["fanchart_df"].loc[r2["fanchart_df"]["year"] == 2031, "p50"].iloc[0]),
            places=8,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
