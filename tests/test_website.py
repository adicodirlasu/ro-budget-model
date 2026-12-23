#!/usr/bin/env python3
"""Automated integrity & static security tests for the RO-BGC / DSA GitHub Pages site."""

from __future__ import annotations

import json
import math
import re
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from scripts.build_website import build_website


class TestWebsite(unittest.TestCase):
    def _assert_site_valid(self, docs_dir: Path) -> None:
        index_path = docs_dir / "index.html"
        self.assertTrue(index_path.exists() and index_path.stat().st_size > 15_000)
        self.assertTrue((docs_dir / ".nojekyll").exists())

        for rel in ("assets/style.css", "assets/app.js", "assets/charts_data.js", "assets/plotly.min.js"):
            p = docs_dir / rel
            self.assertTrue(p.exists() and p.stat().st_size > 0, f"Missing asset: {rel}")

        html_text = index_path.read_text(encoding="utf-8")
        # Strict CSP & zero inline scripts
        self.assertIn("Content-Security-Policy", html_text)
        self.assertIn("script-src 'self'", html_text)
        scripts = re.findall(r"<script\b([^>]*)>(.*?)</script>", html_text, flags=re.DOTALL | re.IGNORECASE)
        self.assertGreaterEqual(len(scripts), 3)
        for attrs, body in scripts:
            self.assertIn("src=", attrs, f"Inline script detected: {attrs}")
            self.assertEqual(body.strip(), "", f"Unexpected script body: {body[:80]}")

        # No NaN or undefined literals in rendered HTML
        self.assertIsNone(re.search(r"\bNaN\b", html_text))
        self.assertIsNone(re.search(r"\bundefined\b", html_text))

        # Every local download and image link must exist and be non-empty
        dl_links = re.findall(r'href="(downloads/[^"]+)"', html_text)
        self.assertGreaterEqual(len(dl_links), 6)
        for rel in dl_links:
            target = docs_dir / rel
            self.assertTrue(target.exists() and target.stat().st_size > 0, f"Broken download link: {rel}")

        img_links = re.findall(r'src="(images/[^"]+)"', html_text)
        self.assertGreaterEqual(len(img_links), 2)
        for rel in img_links:
            target = docs_dir / rel
            self.assertTrue(target.exists() and target.stat().st_size > 0, f"Missing image: {rel}")

        # Static XSS & unsafe JS sink audit on app.js
        app_js = (docs_dir / "assets" / "app.js").read_text(encoding="utf-8")
        for forbidden in (
            "innerHTML",
            "outerHTML",
            "document.write",
            "insertAdjacentHTML",
            "eval(",
            "alert(",
            "confirm(",
            "prompt(",
        ):
            self.assertNotIn(forbidden, app_js, f"Forbidden JS construct in app.js: {forbidden}")

        # Validate charts_data.js JSON payloads
        raw_js = (docs_dir / "assets" / "charts_data.js").read_text(encoding="utf-8")
        m = re.search(r"const CHARTS_BY_LANG = (\{.*\});\s*const SIM_DATA = (\{.*\});", raw_js, flags=re.DOTALL)
        self.assertIsNotNone(m, "Invalid charts_data.js format")
        charts = json.loads(m.group(1))
        sim_data = json.loads(m.group(2))

        expected_static = {
            "fig_scen_esa",
            "fig_scen_debt",
            "fig_scen_int_gfn",
            "fig_mc_probs",
            "fig_bgc_rev_exp",
            "fig_eu_funds",
            "fig_pbsntm_rules",
            "fig_nowcast_ytd",
            "fig_gfn_mix",
            "fig_snowball",
            "fig_rates_nexus",
            "fig_tornado",
            "fig_insample",
        }
        for lang in ("ro", "en"):
            self.assertIn(lang, charts)
            pack = charts[lang]
            self.assertEqual(set(pack["static"].keys()), expected_static)
            self.assertEqual(set(pack["mc"].keys()), {"S0_Baseline", "S1_PBSNTM_Mixt_28"})
            for sc in ("S0_Baseline", "S1_PBSNTM_Mixt_28"):
                self.assertEqual(set(pack["mc"][sc].keys()), {"debt", "esa", "gfn"})

        # Check real JSON booleans preserved for Plotly
        fan_fig = charts["ro"]["mc"]["S0_Baseline"]["debt"]
        self.assertTrue(all(a.get("showarrow") is False for a in fan_fig["layout"]["annotations"]))
        self.assertTrue(any(tr.get("showlegend") is False for tr in fan_fig["data"]))

        # Validate simulator impulse vectors (2026-2031, finite numbers)
        years = sim_data["years"]
        self.assertEqual(years, [2026, 2027, 2028, 2029, 2030, 2031])
        for key in ("baseline_debt", "baseline_esa", "baseline_gfn", "baseline_dobanzi", "mc_debt_p10", "mc_debt_p90"):
            arr = sim_data[key]
            self.assertEqual(len(arr), 6)
            self.assertTrue(all(isinstance(v, (int, float)) and math.isfinite(v) for v in arr), f"Non-finite in {key}")

        for lever in ("gdp", "vat", "vat_gap", "spread", "fx"):
            self.assertIn(lever, sim_data["impulses"])
            for metric in ("debt", "esa", "gfn", "dobanzi"):
                arr = sim_data["impulses"][lever][metric]
                self.assertEqual(len(arr), 6)
                self.assertTrue(all(isinstance(v, (int, float)) and math.isfinite(v) for v in arr))

        # Key verified figures visible in HTML
        for metric in ("68.60%", "64.66%", "-2.80%", "0.845"):
            self.assertIn(metric, html_text, f"Missing verified metric {metric} in index.html")

        # Validate dedicated forecast_buget.html page & cross-links
        self.assertIn('href="forecast_buget.html"', html_text)
        forecast_path = docs_dir / "forecast_buget.html"
        self.assertTrue(forecast_path.exists() and forecast_path.stat().st_size > 15_000)
        for rel in ("assets/budget_sim.css", "assets/budget_sim.js", "assets/budget_sim_data.js"):
            p = docs_dir / rel
            self.assertTrue(p.exists() and p.stat().st_size > 0, f"Missing forecast asset: {rel}")

        fc_html = forecast_path.read_text(encoding="utf-8")
        self.assertIn('href="index.html"', fc_html)
        self.assertIn("Content-Security-Policy", fc_html)
        self.assertIn("script-src 'self'", fc_html)
        self.assertIn("object-src 'none'", fc_html)
        self.assertIn("base-uri 'self'", fc_html)
        fc_scripts = re.findall(r"<script\b([^>]*)>(.*?)</script>", fc_html, flags=re.DOTALL | re.IGNORECASE)
        self.assertEqual(len(fc_scripts), 3)
        for attrs, body in fc_scripts:
            self.assertIn("src=", attrs, f"Inline script detected in forecast_buget.html: {attrs}")
            self.assertEqual(body.strip(), "", f"Unexpected script body in forecast_buget.html: {body[:80]}")
        self.assertIsNone(re.search(r"\bNaN\b", fc_html))
        self.assertIsNone(re.search(r"\bundefined\b", fc_html))

        # Static XSS & unsafe JS sink audit on budget_sim.js
        sim_js = (docs_dir / "assets" / "budget_sim.js").read_text(encoding="utf-8")
        for forbidden in (
            "innerHTML",
            "outerHTML",
            "document.write",
            "insertAdjacentHTML",
            "eval(",
            "Function(",
            "alert(",
            "confirm(",
            "prompt(",
            "localStorage",
            "sessionStorage",
        ):
            self.assertNotIn(forbidden, sim_js, f"Forbidden JS construct in budget_sim.js: {forbidden}")

        # Validate budget_sim_data.js JSON payloads
        sim_raw = (docs_dir / "assets" / "budget_sim_data.js").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"\bNaN\b", sim_raw))
        mp = re.search(
            r"const BUDGET_MODEL_PARAMS = (\{.*\});\s*const MACRO_REGIMES_DATA = (\{.*\});\s*const PYTHON_SOLVER_BENCHMARKS = (\{.*\});",
            sim_raw,
            flags=re.DOTALL,
        )
        self.assertIsNotNone(mp, "Invalid budget_sim_data.js format")
        b_params = json.loads(mp.group(1))
        m_regimes = json.loads(mp.group(2))
        benchmarks = json.loads(mp.group(3))
        for k in ("TVA", "ACCIZE", "IMPOZIT_PROFIT", "IMPOZIT_VENIT", "PROPRIETATE", "ALTE_FISCALE", "CONTRIBUTII", "VEN_NEFISCALE", "VENITURI", "PERSONAL", "BUNURI_SERVICII", "DOBANZI", "SUBVENTII", "ASISTENTA_SOCIALA", "CAPITAL", "CHELTUIELI"):
            self.assertIn(k, b_params["base_2025_bgc"])
        self.assertEqual(
            set(m_regimes["regimes"].keys()),
            {"cnsp_baseline", "internal_models_baseline", "internal_models_adverse", "internal_models_favorable"},
        )
        self.assertGreaterEqual(len(benchmarks), 6)
        for bid, bobj in benchmarks.items():
            self.assertIn("2031", bobj["years"])
            self.assertTrue(math.isfinite(bobj["years"]["2031"]["EDP_DEBT_MRON"]), f"Non-finite benchmark {bid}")

        # Verify fiscal news radar panel & safe https:// external links when news data exists
        if (PROJECT_DIR / "outputs" / "monthly_updates" / "fiscal_news_latest.json").exists():
            self.assertIn('id="radar-stiri-fiscale"', fc_html)
            self.assertIn("forecast_buget.html#radar-stiri-fiscale", html_text)
            for ext_href in re.findall(r'href="(?!downloads/|assets/|index\.html|forecast_buget\.html|#)([^"]+)"', fc_html):
                self.assertTrue(ext_href.startswith("https://"), f"Unsafe external href in forecast_buget.html: {ext_href}")

    def test_project_docs_and_fresh_build(self) -> None:
        docs_dir = PROJECT_DIR / "docs"
        if (docs_dir / "index.html").exists():
            self._assert_site_valid(docs_dir)
        with tempfile.TemporaryDirectory() as tmp:
            tmp_docs = Path(tmp) / "docs"
            build_website(docs_dir=tmp_docs)
            self._assert_site_valid(tmp_docs)


if __name__ == "__main__":
    unittest.main(verbosity=2)
