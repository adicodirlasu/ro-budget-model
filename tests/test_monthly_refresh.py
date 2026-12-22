#!/usr/bin/env python3
"""Offline verification tests for dynamic seasonality, online parsers, history delta, and orchestrator."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from scripts.render_monthly_update_report import (
    build_monthly_markdown,
    compute_history_and_deltas,
)
from src.etl.fetch_online_updates import (
    extract_mf_release_links,
    parse_bnr_fx_xml,
    parse_ecb_csv,
    parse_jsonstat2,
)

DATA_PROC = PROJECT_DIR / "data" / "processed"


class TestMonthlyRefresh(unittest.TestCase):
    def test_dynamic_nowcast_latest_identity(self) -> None:
        meta_path = DATA_PROC / "nowcast_latest_meta.json"
        csv_path = DATA_PROC / "nowcast_latest_ytd.csv"
        self.assertTrue(meta_path.exists())
        self.assertTrue(csv_path.exists())

        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        self.assertRegex(meta["latest_ym"], r"^\d{4}-\d{2}$")
        self.assertLess(meta["sold_identity_diff_mron"], 1e-4)

        df = pd.read_csv(csv_path).set_index("line")
        ven = float(df.loc["VENITURI", "nowcast_recent_mron"])
        che = float(df.loc["CHELTUIELI", "nowcast_recent_mron"])
        sol = float(df.loc["SOLD", "nowcast_recent_mron"])
        self.assertAlmostEqual(ven - che, sol, places=3)

    def test_parse_jsonstat2(self) -> None:
        payload = {
            "id": ["geo", "unit", "time"],
            "size": [1, 2, 2],
            "dimension": {
                "geo": {"category": {"index": {"RO": 0}}},
                "unit": {"category": {"index": {"MIO_NAC": 0, "PC_GDP": 1}}},
                "time": {"category": {"index": {"2026-Q1": 0, "2026-Q2": 1}}},
            },
            "value": {"0": 1150000.5, "1": 1175000.2, "2": 58.1, "3": 59.4},
            "status": {"3": "p"},
        }
        df = parse_jsonstat2(payload)
        self.assertEqual(len(df), 4)
        q2_pct = df[(df["unit"] == "PC_GDP") & (df["time"] == "2026-Q2")].iloc[0]
        self.assertAlmostEqual(float(q2_pct["value"]), 59.4)
        self.assertEqual(q2_pct["status"], "p")

    def test_parse_bnr_fx_xml(self) -> None:
        xml_sample = b"""<?xml version="1.0" encoding="utf-8"?>
        <DataSet xmlns="http://www.bnr.ro/xsd">
          <Body>
            <Cube date="2026-12-10">
              <Rate currency="EUR">4.9785</Rate>
              <Rate currency="USD">4.7120</Rate>
              <Rate currency="HUF" multiplier="100">1.2100</Rate>
            </Cube>
            <Cube date="2026-12-11">
              <Rate currency="EUR">4.9810</Rate>
              <Rate currency="USD">4.7205</Rate>
            </Cube>
          </Body>
        </DataSet>"""
        df = parse_bnr_fx_xml(xml_sample)
        self.assertEqual(list(df.columns), ["Data", "EUR_RON", "USD_RON"])
        self.assertEqual(len(df), 2)
        self.assertAlmostEqual(float(df.iloc[-1]["EUR_RON"]), 4.9810)
        self.assertAlmostEqual(float(df.iloc[0]["USD_RON"]), 4.7120)

    def test_parse_ecb_csv(self) -> None:
        csv_sample = "KEY,FREQ,TIME_PERIOD,OBS_VALUE\nIRS.M.RO...,M,2026-10,6.85\nIRS.M.RO...,M,2026-11,6.92\n"
        df = parse_ecb_csv(csv_sample, "RO_10Y_HARMONISED_LTIR")
        self.assertEqual(len(df), 2)
        self.assertEqual(df.iloc[-1]["TIME_PERIOD"], "2026-11")
        self.assertAlmostEqual(float(df.iloc[-1]["RO_10Y_HARMONISED_LTIR"]), 6.92)

    def test_extract_mf_release_links(self) -> None:
        html_sample = """
        <html><body>
          <a href="/documents/executie_noiembrie_2026.xlsx">Sinteza executiei bugetare noiembrie 2026</a>
          <a href="/documents/nota_buget_octombrie_2026.pdf">Nota executie octombrie 2026</a>
          <a href="#top">Back to top</a>
        </body></html>"""
        links = extract_mf_release_links(html_sample, "https://mfinante.gov.ro/domenii/bugetul-de-stat")
        self.assertEqual(len(links), 2)
        self.assertEqual(links[0]["ext"], "xlsx")
        self.assertEqual(links[0]["detected_ym"], "2026-11")
        self.assertEqual(links[1]["ext"], "pdf")
        self.assertEqual(links[1]["detected_ym"], "2026-10")

    def test_history_deltas_and_markdown(self) -> None:
        prev_snap = {
            "month_key": "2026-11",
            "run_date": "2026-11-28 10:00",
            "latest_bgc_month": "2026-10",
            "latest_esa_quarter": "2026-Q2",
            "kpis": {
                "base_cash_2026_pct_gdp": -5.90,
                "base_esa_2026_pct_gdp": -6.20,
                "base_debt_2026_pct_gdp": 60.50,
                "base_esa_2031_pct_gdp": -4.22,
                "base_debt_2031_pct_gdp": 68.60,
                "base_gfn_2031_pct_gdp": 11.54,
                "base_dobanzi_2031_mld": 110.13,
                "s1_esa_2031_pct_gdp": -2.80,
                "s1_debt_2031_pct_gdp": 64.66,
                "s1_gfn_2031_pct_gdp": 10.02,
                "s1_dobanzi_2031_mld": 101.83,
                "mc_s0_prob_debt_gt_70": 43.2,
                "mc_s1_prob_debt_gt_70": 22.2,
                "mc_s1_prob_esa_le_3": 58.6,
                "asw_10y_r2": 0.845,
            },
            "online_sources": {},
            "tests_summary": {},
        }
        cur_snap = json.loads(json.dumps(prev_snap))
        cur_snap["month_key"] = "2026-12"
        cur_snap["kpis"]["s1_debt_2031_pct_gdp"] = 64.16

        hist, deltas, prev = compute_history_and_deltas({"entries": [prev_snap]}, cur_snap)
        self.assertEqual(len(hist["entries"]), 2)
        self.assertIsNotNone(prev)
        self.assertAlmostEqual(float(deltas["s1_debt_2031_pct_gdp"]), -0.50, places=3)

        md = build_monthly_markdown(cur_snap, deltas, prev)
        self.assertIn("2026-12", md)
        self.assertIn("-0.50 pp", md)

    def test_orchestrator_offline_smoke(self) -> None:
        if os.environ.get("INSIDE_REFRESH_MONTHLY") == "1":
            self.skipTest("Already executing inside src.refresh_monthly")
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "src.refresh_monthly",
                "--skip-local-etl",
                "--skip-online",
                "--skip-pdf",
                "--skip-tests",
            ],
            cwd=str(PROJECT_DIR),
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
        self.assertTrue((PROJECT_DIR / "outputs" / "monthly_refresh_latest.md").exists())
        self.assertTrue((PROJECT_DIR / "outputs" / "monthly_updates" / "history.json").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
