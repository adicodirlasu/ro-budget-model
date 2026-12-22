#!/usr/bin/env python3
"""Export standalone HTML wrappers for the 6 vector SVG charts for 2x HiDPI PNG screenshot rendering."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path
import pandas as pd

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from render_final_report_pdf import (
    CHROME_BIN,
    build_chart_1_scenarios_esa,
    build_chart_2_mc_debt,
    build_chart_3_mc_esa_gfn,
    build_chart_4_gfn_mix,
    build_chart_5_tornado,
)
from render_research_paper_pdf import build_chart_0_architecture

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_PROC = PROJECT_DIR / "data" / "processed"
OUT_DIR = PROJECT_DIR / "outputs" / "build_cache" / "ppt_charts"


def _extract_svg_and_size(card_html: str) -> tuple[str, int, int]:
    m_svg = re.search(r"(<svg\b.*?</svg>)", card_html, re.DOTALL)
    if not m_svg:
        raise ValueError("Missing <svg> element in chart card HTML")
    svg = m_svg.group(1)
    m_vb = re.search(r'viewBox="0 0 (\d+) (\d+)"', svg)
    w, h = (int(m_vb.group(1)), int(m_vb.group(2))) if m_vb else (880, 310)
    return svg, w, h


def _render_chart_png(html_path: Path, png_path: Path, vw: int, vh: int) -> bool:
    if not CHROME_BIN.exists():
        print(f"WARN: Chrome binary not found at {CHROME_BIN}; skipping {png_path.name}")
        return False
    cmd = [
        str(CHROME_BIN),
        "--headless",
        "--disable-gpu",
        f"--screenshot={png_path}",
        f"--window-size={vw},{vh}",
        "--force-device-scale-factor=2",
        "--hide-scrollbars",
        html_path.resolve().as_uri(),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0 or not png_path.exists():
        print(f"WARN: Failed PNG screenshot {png_path.name}: {proc.stderr[:300]}")
        return False
    return True


def main(render_png: bool = False) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    scen_paths = pd.read_csv(DATA_PROC / "phase5_scenarios_paths_2024_2031.csv")
    tornado_df = pd.read_csv(DATA_PROC / "phase5_tornado_matrix.csv")
    mc_base = pd.read_csv(DATA_PROC / "phase5_mc_fancharts_baseline.csv")
    mc_cons = pd.read_csv(DATA_PROC / "phase5_mc_fancharts_consolidation.csv")
    fin_df = pd.read_csv(DATA_PROC / "phase4_financing_and_debt_2026_2031.csv")

    charts = {
        "chart_arch": build_chart_0_architecture(),
        "chart_gfn_mix": build_chart_4_gfn_mix(fin_df),
        "chart_scenarios_esa": build_chart_1_scenarios_esa(scen_paths),
        "chart_tornado": build_chart_5_tornado(tornado_df),
        "chart_mc_debt": build_chart_2_mc_debt(mc_base, mc_cons),
        "chart_mc_esa_gfn": build_chart_3_mc_esa_gfn(mc_base, mc_cons),
    }

    for name, card_html in charts.items():
        svg, vw, vh = _extract_svg_and_size(card_html)
        html_doc = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"/>
<style>
  html, body {{ margin: 0; padding: 0; background: #ffffff; width: {vw}px; height: {vh}px; overflow: hidden; }}
  svg {{ width: {vw}px; height: {vh}px; display: block; }}
</style></head>
<body>{svg}</body></html>"""
        out_html = OUT_DIR / f"{name}.html"
        out_html.write_text(html_doc, encoding="utf-8")
        print(f"{name}: viewBox={vw}x{vh} -> {out_html}")
        if render_png:
            png_path = OUT_DIR / f"{name}.png"
            if _render_chart_png(out_html, png_path, vw, vh):
                print(f"  rendered {png_path.name} ({png_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--render-png", action="store_true", help="Render 2x HiDPI PNGs via Chrome headless")
    args = parser.parse_args()
    main(render_png=args.render_png)
