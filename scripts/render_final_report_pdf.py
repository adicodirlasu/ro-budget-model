#!/usr/bin/env python3
"""Render Raport_Final_Model_Buget_Romania_2024_2031.md with 5 data-driven vector SVG charts to HTML & PDF."""

from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
from markdown_it import MarkdownIt

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_PROC = PROJECT_DIR / "data" / "processed"
MD_PATH = PROJECT_DIR / "Raport_Final_Model_Buget_Romania_2024_2031.md"
PDF_OUT = PROJECT_DIR / "Raport_Final_Model_Buget_Romania_2024_2031.pdf"
HTML_OUT = PROJECT_DIR / "outputs" / "build_cache" / "final_report.html"
CHROME_BIN = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


def _scale_y(val: float, y_min: float, y_max: float, top: float, bot: float) -> float:
    return bot - (val - y_min) / (y_max - y_min) * (bot - top)


def _scale_x(idx: float, n_max: float, left: float, right: float) -> float:
    return left + (idx / n_max) * (right - left)


def _polyline(pts: list[tuple[float, float]]) -> str:
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)


def _band_polygon(top_pts: list[tuple[float, float]], bot_pts: list[tuple[float, float]]) -> str:
    pts = top_pts + list(reversed(bot_pts))
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)


def build_chart_1_scenarios_esa(scen_paths: pd.DataFrame) -> str:
    """Vector SVG line chart: Coupled ESA B.9 trajectory (2024-2031) across key scenarios."""
    W, H = 880, 320
    L, R, T, B = 60, 850, 32, 265
    years = list(range(2024, 2032))
    y_min, y_max = -9.5, -2.0

    series_spec = [
        ("S0_Baseline", "S0 Baseline (-4.22%)", "#0f172a", "2.6", ""),
        ("S1_PBSNTM_Mixt_28", "S1 Consolidare Mixtă (-2.80%)", "#0f766e", "2.8", ""),
        ("S2_Consolidare_Venituri", "S2 Venituri (-2.87%)", "#0284c7", "1.8", "5,3"),
        ("S3_Consolidare_Cheltuieli", "S3 Cheltuieli (-2.89%)", "#7c3aed", "1.8", "2,3"),
        ("S4_Derapaj_L360_Social", "S4 Derapaj L360 (-5.52%)", "#d97706", "2.0", "6,3"),
        ("S6_Downgrade_Junk", "S6 Downgrade Junk (-5.64%)", "#b91c1c", "2.2", ""),
    ]

    grid = []
    for ytick in [-9.0, -8.0, -7.0, -6.0, -5.0, -4.0, -3.0, -2.0]:
        yp = _scale_y(ytick, y_min, y_max, T, B)
        is_target = abs(ytick - (-2.8)) < 0.01 or abs(ytick - (-3.0)) < 0.01
        grid.append(f'<line x1="{L}" y1="{yp:.1f}" x2="{R}" y2="{yp:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        grid.append(f'<text x="{L-8}" y="{yp+4:.1f}" text-anchor="end" fill="#475569" font-size="10">{ytick:.1f}%</text>')

    # Target lines: -3.0% Maastricht & -2.8% PBSNTM
    y_30 = _scale_y(-3.0, y_min, y_max, T, B)
    y_28 = _scale_y(-2.8, y_min, y_max, T, B)
    grid.append(f'<line x1="{L}" y1="{y_30:.1f}" x2="{R}" y2="{y_30:.1f}" stroke="#64748b" stroke-width="1" stroke-dasharray="4,3"/>')
    grid.append(f'<line x1="{L}" y1="{y_28:.1f}" x2="{R}" y2="{y_28:.1f}" stroke="#0f766e" stroke-width="1.3" stroke-dasharray="6,3"/>')
    grid.append(f'<text x="{R-4}" y="{y_28-5:.1f}" text-anchor="end" fill="#0f766e" font-size="9.5" font-weight="700">Țintă PBSNTM (-2.8%)</text>')

    xlabels = []
    for i, yr in enumerate(years):
        xp = _scale_x(i, len(years) - 1, L, R)
        xlabels.append(f'<line x1="{xp:.1f}" y1="{T}" x2="{xp:.1f}" y2="{B}" stroke="#f1f5f9" stroke-width="1"/>')
        xlabels.append(f'<text x="{xp:.1f}" y="{B+16}" text-anchor="middle" fill="#334155" font-size="10.5" font-weight="600">{yr}</text>')

    paths = []
    legend_items = []
    for idx_s, (sid, label, color, sw, dash) in enumerate(series_spec):
        sub = scen_paths[scen_paths["scenario_id"] == sid].set_index("year")
        pts = [(_scale_x(i, len(years) - 1, L, R), _scale_y(float(sub.loc[yr, "ESA_B9_PCT_GDP"]), y_min, y_max, T, B)) for i, yr in enumerate(years)]
        dash_attr = f'stroke-dasharray="{dash}"' if dash else ""
        paths.append(f'<polyline fill="none" stroke="{color}" stroke-width="{sw}" {dash_attr} points="{_polyline(pts)}"/>')
        for xp, yp in pts:
            paths.append(f'<circle cx="{xp:.1f}" cy="{yp:.1f}" r="2.6" fill="{color}"/>')

        lx = 62 + (idx_s % 3) * 265
        ly = 294 + (idx_s // 3) * 16
        legend_items.append(
            f'<line x1="{lx}" y1="{ly-3}" x2="{lx+20}" y2="{ly-3}" stroke="{color}" stroke-width="{sw}" {dash_attr}/>'
            f'<text x="{lx+26}" y="{ly}" fill="#1e293b" font-size="9.5">{html.escape(label)}</text>'
        )

    return (
        '<div class="diagram-card">'
        '<div class="diagram-title">Figura 1. Traiectoria Soldului ESA 2010 (% PIB) pe Scenarii Cuplate (2024–2031)</div>'
        f'<svg viewBox="0 0 {W} {H}" width="100%" xmlns="http://www.w3.org/2000/svg" style="font-family: -apple-system, Helvetica, Arial, sans-serif;">'
        + "".join(grid) + "".join(xlabels) + "".join(paths) + "".join(legend_items)
        + "</svg></div>"
    )


def build_chart_2_mc_debt(mc_base: pd.DataFrame, mc_cons: pd.DataFrame) -> str:
    """Vector SVG side-by-side Monte Carlo Fan-Charts for EDP Debt/GDP (S0 vs S1)."""
    W, H = 880, 310
    years = list(range(2024, 2032))
    y_min, y_max = 48.0, 84.0
    panels = [
        ("S0 Baseline — Datorie EDP (% PIB)", mc_base, 48, 386, "#0f172a", "#94a3b8", "#64748b"),
        ("S1 Consolidare Mixtă PBSNTM — Datorie EDP (% PIB)", mc_cons, 476, 814, "#0f766e", "#99f6e4", "#2dd4bf"),
    ]
    T, B = 38, 258
    svg = []
    for title, df, L, R, line_col, outer_col, inner_col in panels:
        sub = df[df["metric"] == "EDP_DEBT_PCT_GDP"].set_index("year")
        svg.append(f'<text x="{(L+R)/2:.1f}" y="22" text-anchor="middle" fill="#0f172a" font-size="11" font-weight="700">{html.escape(title)}</text>')
        for yt in [50, 55, 60, 65, 70, 75, 80]:
            yp = _scale_y(yt, y_min, y_max, T, B)
            svg.append(f'<line x1="{L}" y1="{yp:.1f}" x2="{R}" y2="{yp:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
            svg.append(f'<text x="{L-6}" y="{yp+3.5:.1f}" text-anchor="end" fill="#475569" font-size="9.5">{yt}%</text>')
        # Thresholds 60% and 70%
        y60 = _scale_y(60.0, y_min, y_max, T, B)
        y70 = _scale_y(70.0, y_min, y_max, T, B)
        svg.append(f'<line x1="{L}" y1="{y60:.1f}" x2="{R}" y2="{y60:.1f}" stroke="#d97706" stroke-width="1.2" stroke-dasharray="4,3"/>')
        svg.append(f'<line x1="{L}" y1="{y70:.1f}" x2="{R}" y2="{y70:.1f}" stroke="#b91c1c" stroke-width="1.2" stroke-dasharray="5,3"/>')
        svg.append(f'<text x="{L+4}" y="{y70-4:.1f}" fill="#b91c1c" font-size="8.5" font-weight="700">Prag 70%</text>')

        p10, p25, p50, p75, p90 = [], [], [], [], []
        for i, yr in enumerate(years):
            xp = _scale_x(i, len(years) - 1, L, R)
            p10.append((xp, _scale_y(float(sub.loc[yr, "p10"]), y_min, y_max, T, B)))
            p25.append((xp, _scale_y(float(sub.loc[yr, "p25"]), y_min, y_max, T, B)))
            p50.append((xp, _scale_y(float(sub.loc[yr, "p50"]), y_min, y_max, T, B)))
            p75.append((xp, _scale_y(float(sub.loc[yr, "p75"]), y_min, y_max, T, B)))
            p90.append((xp, _scale_y(float(sub.loc[yr, "p90"]), y_min, y_max, T, B)))
            if yr in (2024, 2026, 2028, 2030, 2031):
                svg.append(f'<text x="{xp:.1f}" y="{B+14}" text-anchor="middle" fill="#334155" font-size="9.5">{yr}</text>')

        svg.append(f'<polygon points="{_band_polygon(p90, p10)}" fill="{outer_col}" fill-opacity="0.38"/>')
        svg.append(f'<polygon points="{_band_polygon(p75, p25)}" fill="{inner_col}" fill-opacity="0.48"/>')
        svg.append(f'<polyline fill="none" stroke="{line_col}" stroke-width="2.5" points="{_polyline(p50)}"/>')
        # Callout final P50 and P90
        p50_end = float(sub.loc[2031, "p50"])
        p90_end = float(sub.loc[2031, "p90"])
        svg.append(f'<text x="{R+4}" y="{p50[-1][1]+3:.1f}" fill="{line_col}" font-size="9.5" font-weight="700">{p50_end:.1f}%</text>')
        svg.append(f'<text x="{R+4}" y="{p90[-1][1]+3:.1f}" fill="#475569" font-size="8.5">P90:{p90_end:.1f}%</text>')

    svg.append('<rect x="190" y="286" width="14" height="9" fill="#94a3b8" fill-opacity="0.45"/><text x="208" y="294" font-size="9.5" fill="#334155">Bandă P10–P90</text>')
    svg.append('<rect x="330" y="286" width="14" height="9" fill="#64748b" fill-opacity="0.55"/><text x="348" y="294" font-size="9.5" fill="#334155">Bandă P25–P75</text>')
    svg.append('<line x1="470" y1="291" x2="492" y2="291" stroke="#0f172a" stroke-width="2.5"/><text x="498" y="294" font-size="9.5" fill="#334155">Mediană P50 (N = 500 simulări Cholesky)</text>')

    return (
        '<div class="diagram-card">'
        '<div class="diagram-title">Figura 2. Fan-Chart Monte Carlo Datorie EDP (% PIB): Baseline vs. Consolidare Mixtă PBSNTM</div>'
        f'<svg viewBox="0 0 {W} {H}" width="100%" xmlns="http://www.w3.org/2000/svg" style="font-family: -apple-system, Helvetica, Arial, sans-serif;">'
        + "".join(svg)
        + "</svg></div>"
    )


def build_chart_3_mc_esa_gfn(mc_base: pd.DataFrame, mc_cons: pd.DataFrame) -> str:
    """Vector SVG side-by-side comparison of ESA B.9 (2024-31) & GFN (2026-31) Monte Carlo bands."""
    W, H = 880, 295
    T, B = 38, 245
    svg = []

    # Left panel: ESA B.9 P10-P90 & P50 for S0 vs S1
    L1, R1 = 54, 420
    years1 = list(range(2024, 2032))
    y1_min, y1_max = -9.5, 0.0
    sub_b = mc_base[mc_base["metric"] == "ESA_B9_PCT_GDP"].set_index("year")
    sub_c = mc_cons[mc_cons["metric"] == "ESA_B9_PCT_GDP"].set_index("year")
    svg.append(f'<text x="{(L1+R1)/2:.1f}" y="22" text-anchor="middle" fill="#0f172a" font-size="11" font-weight="700">Sold ESA B.9 (% PIB) — P10/P50/P90</text>')
    for yt in [-9.0, -7.0, -5.0, -3.0, -1.0]:
        yp = _scale_y(yt, y1_min, y1_max, T, B)
        svg.append(f'<line x1="{L1}" y1="{yp:.1f}" x2="{R1}" y2="{yp:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        svg.append(f'<text x="{L1-6}" y="{yp+3.5:.1f}" text-anchor="end" fill="#475569" font-size="9.5">{yt:.0f}%</text>')
    y28 = _scale_y(-2.8, y1_min, y1_max, T, B)
    svg.append(f'<line x1="{L1}" y1="{y28:.1f}" x2="{R1}" y2="{y28:.1f}" stroke="#0f766e" stroke-width="1.2" stroke-dasharray="5,3"/>')

    b10, b50, b90, c10, c50, c90 = [], [], [], [], [], []
    for i, yr in enumerate(years1):
        xp = _scale_x(i, len(years1) - 1, L1, R1)
        b10.append((xp, _scale_y(float(sub_b.loc[yr, "p10"]), y1_min, y1_max, T, B)))
        b50.append((xp, _scale_y(float(sub_b.loc[yr, "p50"]), y1_min, y1_max, T, B)))
        b90.append((xp, _scale_y(float(sub_b.loc[yr, "p90"]), y1_min, y1_max, T, B)))
        c10.append((xp, _scale_y(float(sub_c.loc[yr, "p10"]), y1_min, y1_max, T, B)))
        c50.append((xp, _scale_y(float(sub_c.loc[yr, "p50"]), y1_min, y1_max, T, B)))
        c90.append((xp, _scale_y(float(sub_c.loc[yr, "p90"]), y1_min, y1_max, T, B)))
        if yr in (2024, 2026, 2028, 2030, 2031):
            svg.append(f'<text x="{xp:.1f}" y="{B+14}" text-anchor="middle" fill="#334155" font-size="9.5">{yr}</text>')
    svg.append(f'<polygon points="{_band_polygon(b90, b10)}" fill="#94a3b8" fill-opacity="0.30"/>')
    svg.append(f'<polygon points="{_band_polygon(c90, c10)}" fill="#5eead4" fill-opacity="0.32"/>')
    svg.append(f'<polyline fill="none" stroke="#0f172a" stroke-width="2.4" points="{_polyline(b50)}"/>')
    svg.append(f'<polyline fill="none" stroke="#0f766e" stroke-width="2.4" points="{_polyline(c50)}"/>')

    # Right panel: GFN % GDP (2026-2031)
    L2, R2 = 480, 846
    years2 = list(range(2026, 2032))
    y2_min, y2_max = 6.0, 16.5
    gb = mc_base[mc_base["metric"] == "GFN_PCT_GDP"].set_index("year")
    gc = mc_cons[mc_cons["metric"] == "GFN_PCT_GDP"].set_index("year")
    svg.append(f'<text x="{(L2+R2)/2:.1f}" y="22" text-anchor="middle" fill="#0f172a" font-size="11" font-weight="700">Necesar Brut de Finanțare GFN (% PIB) — P10/P50/P90</text>')
    for yt in [6, 8, 10, 12, 14, 16]:
        yp = _scale_y(yt, y2_min, y2_max, T, B)
        svg.append(f'<line x1="{L2}" y1="{yp:.1f}" x2="{R2}" y2="{yp:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        svg.append(f'<text x="{L2-6}" y="{yp+3.5:.1f}" text-anchor="end" fill="#475569" font-size="9.5">{yt}%</text>')
    y15 = _scale_y(15.0, y2_min, y2_max, T, B)
    svg.append(f'<line x1="{L2}" y1="{y15:.1f}" x2="{R2}" y2="{y15:.1f}" stroke="#b91c1c" stroke-width="1.2" stroke-dasharray="5,3"/>')
    svg.append(f'<text x="{L2+4}" y="{y15-4:.1f}" fill="#b91c1c" font-size="8.5" font-weight="700">Prag alertă 15%</text>')

    gb10, gb50, gb90, gc10, gc50, gc90 = [], [], [], [], [], []
    for i, yr in enumerate(years2):
        xp = _scale_x(i, len(years2) - 1, L2, R2)
        gb10.append((xp, _scale_y(float(gb.loc[yr, "p10"]), y2_min, y2_max, T, B)))
        gb50.append((xp, _scale_y(float(gb.loc[yr, "p50"]), y2_min, y2_max, T, B)))
        gb90.append((xp, _scale_y(float(gb.loc[yr, "p90"]), y2_min, y2_max, T, B)))
        gc10.append((xp, _scale_y(float(gc.loc[yr, "p10"]), y2_min, y2_max, T, B)))
        gc50.append((xp, _scale_y(float(gc.loc[yr, "p50"]), y2_min, y2_max, T, B)))
        gc90.append((xp, _scale_y(float(gc.loc[yr, "p90"]), y2_min, y2_max, T, B)))
        svg.append(f'<text x="{xp:.1f}" y="{B+14}" text-anchor="middle" fill="#334155" font-size="9.5">{yr}</text>')
    svg.append(f'<polygon points="{_band_polygon(gb90, gb10)}" fill="#94a3b8" fill-opacity="0.30"/>')
    svg.append(f'<polygon points="{_band_polygon(gc90, gc10)}" fill="#5eead4" fill-opacity="0.32"/>')
    svg.append(f'<polyline fill="none" stroke="#0f172a" stroke-width="2.4" points="{_polyline(gb50)}"/>')
    svg.append(f'<polyline fill="none" stroke="#0f766e" stroke-width="2.4" points="{_polyline(gc50)}"/>')

    svg.append('<line x1="210" y1="278" x2="232" y2="278" stroke="#0f172a" stroke-width="2.4"/><text x="238" y="281" font-size="9.5" fill="#1e293b">Baseline S0 (P50 &amp; bandă P10–P90)</text>')
    svg.append('<line x1="470" y1="278" x2="492" y2="278" stroke="#0f766e" stroke-width="2.4"/><text x="498" y="281" font-size="9.5" fill="#1e293b">Consolidare Mixtă S1 (P50 &amp; bandă P10–P90)</text>')

    return (
        '<div class="diagram-card">'
        '<div class="diagram-title">Figura 3. Distribuția Stochastică Monte Carlo pentru Soldul ESA și GFN (2024–2031)</div>'
        f'<svg viewBox="0 0 {W} {H}" width="100%" xmlns="http://www.w3.org/2000/svg" style="font-family: -apple-system, Helvetica, Arial, sans-serif;">'
        + "".join(svg)
        + "</svg></div>"
    )


def build_chart_4_gfn_mix(fin_df: pd.DataFrame) -> str:
    """Vector SVG stacked bar chart for 5 funding instruments (mld. RON) + Dobanzi line."""
    W, H = 880, 315
    L, R, T, B = 64, 800, 34, 258
    years = [int(y) for y in fin_df["year"].tolist()]
    sub = fin_df.set_index("year")
    y_max = 360.0

    channels = [
        ("ISS_CONCESSIONAL_EU_MRON", "Concesional UE (PNRR+SAFE)", "#15803d"),
        ("ISS_RETAIL_MRON", "Retail (Tezaur/Fidelis)", "#0ea5e9"),
        ("ISS_DOM_RON_TBILLS_MRON", "Certificate Trezorerie 1Y", "#f59e0b"),
        ("ISS_DOM_RON_BONDS_MRON", "Titluri Stat RON Benchmark", "#1e3a8a"),
        ("EUROBOND_SUM", "Eurobonduri EUR + USD", "#b91c1c"),
    ]

    svg = []
    for yt in [0, 80, 160, 240, 320]:
        yp = _scale_y(yt, 0.0, y_max, T, B)
        svg.append(f'<line x1="{L}" y1="{yp:.1f}" x2="{R}" y2="{yp:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        svg.append(f'<text x="{L-8}" y="{yp+4:.1f}" text-anchor="end" fill="#475569" font-size="10">{yt}</text>')
    svg.append(f'<text x="16" y="{(T+B)/2:.1f}" transform="rotate(-90 16 {(T+B)/2:.1f})" text-anchor="middle" fill="#475569" font-size="9.5">mld. RON</text>')

    bar_w = 56
    dob_pts = []
    for i, yr in enumerate(years):
        cx = L + 55 + i * ((R - L - 110) / (len(years) - 1))
        x0 = cx - bar_w / 2
        y_acc = 0.0
        row = sub.loc[yr]
        vals = {
            "ISS_CONCESSIONAL_EU_MRON": float(row["ISS_CONCESSIONAL_EU_MRON"]) / 1000.0,
            "ISS_RETAIL_MRON": float(row["ISS_RETAIL_MRON"]) / 1000.0,
            "ISS_DOM_RON_TBILLS_MRON": float(row["ISS_DOM_RON_TBILLS_MRON"]) / 1000.0,
            "ISS_DOM_RON_BONDS_MRON": float(row["ISS_DOM_RON_BONDS_MRON"]) / 1000.0,
            "EUROBOND_SUM": (float(row["ISS_EUROBONDS_EUR_MRON"]) + float(row["ISS_EUROBONDS_USD_MRON"])) / 1000.0,
        }
        for col, _, color in channels:
            v = vals[col]
            y_top = _scale_y(y_acc + v, 0.0, y_max, T, B)
            y_bot = _scale_y(y_acc, 0.0, y_max, T, B)
            svg.append(f'<rect x="{x0:.1f}" y="{y_top:.1f}" width="{bar_w}" height="{max(0.5, y_bot - y_top):.1f}" fill="{color}" fill-opacity="0.88" stroke="#ffffff" stroke-width="0.6"/>')
            y_acc += v

        gfn_tot = float(row["GFN_MRON"]) / 1000.0
        y_gfn = _scale_y(gfn_tot, 0.0, y_max, T, B)
        svg.append(f'<text x="{cx:.1f}" y="{y_gfn-5:.1f}" text-anchor="middle" fill="#0f172a" font-size="9.5" font-weight="700">{gfn_tot:.1f}</text>')
        svg.append(f'<text x="{cx:.1f}" y="{B+15}" text-anchor="middle" fill="#334155" font-size="10.5" font-weight="600">{yr}</text>')

        dob = float(row["DOBANZI"]) / 1000.0
        dob_pts.append((cx, _scale_y(dob, 0.0, y_max, T, B)))
        svg.append(f'<text x="{cx:.1f}" y="{dob_pts[-1][1]-7:.1f}" text-anchor="middle" fill="#ffffff" font-size="8.5" font-weight="700">{dob:.1f}</text>')

    svg.append(f'<polyline fill="none" stroke="#f8fafc" stroke-width="3.6" points="{_polyline(dob_pts)}"/>')
    svg.append(f'<polyline fill="none" stroke="#0f172a" stroke-width="2.2" points="{_polyline(dob_pts)}"/>')
    for cx, cy in dob_pts:
        svg.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="3.4" fill="#0f172a" stroke="#ffffff" stroke-width="1"/>')

    # Legend at bottom
    leg = channels + [("DOBANZI", "Dobânzi cash endogene (mld. RON)", "#0f172a")]
    for idx_c, (_, lbl, col) in enumerate(leg):
        lx = 40 + (idx_c % 3) * 280
        ly = 290 + (idx_c // 3) * 16
        svg.append(f'<rect x="{lx}" y="{ly-8}" width="11" height="9" fill="{col}"/>')
        svg.append(f'<text x="{lx+16}" y="{ly}" fill="#1e293b" font-size="9.2">{html.escape(lbl)}</text>')

    return (
        '<div class="diagram-card">'
        '<div class="diagram-title">Figura 4. Structura Acoperirii GFN pe Cele 5 Canale de Finanțare și Dobânzile Endogene (mld. RON)</div>'
        f'<svg viewBox="0 0 {W} {H}" width="100%" xmlns="http://www.w3.org/2000/svg" style="font-family: -apple-system, Helvetica, Arial, sans-serif;">'
        + "".join(svg)
        + "</svg></div>"
    )


def build_chart_5_tornado(tornado_df: pd.DataFrame) -> str:
    """Vector SVG horizontal Tornado bar chart for 2031 EDP Debt/GDP delta."""
    W, H = 880, 295
    L, R, T, B = 295, 835, 30, 245
    x_min, x_max = -8.0, 8.5

    def sx(val: float) -> float:
        return L + (val - x_min) / (x_max - x_min) * (R - L)

    svg = []
    x0 = sx(0.0)
    for xt in [-6, -4, -2, 0, 2, 4, 6, 8]:
        xp = sx(xt)
        col = "#334155" if xt == 0 else "#e2e8f0"
        sw = "1.4" if xt == 0 else "1"
        svg.append(f'<line x1="{xp:.1f}" y1="{T}" x2="{xp:.1f}" y2="{B}" stroke="{col}" stroke-width="{sw}"/>')
        svg.append(f'<text x="{xp:.1f}" y="{B+14}" text-anchor="middle" fill="#475569" font-size="9.5">{xt:+d} pp</text>')

    n = len(tornado_df)
    row_h = (B - T) / n
    for i, row in tornado_df.iterrows():
        cy = T + (i + 0.5) * row_h
        bh = row_h * 0.58
        fav = float(row["delta_debt_2031_favorable_pp"])
        adv = float(row["delta_debt_2031_adverse_pp"])

        svg.append(f'<text x="{L-10}" y="{cy+3.5:.1f}" text-anchor="end" fill="#1e293b" font-size="9.8" font-weight="600">{html.escape(str(row["lever"]))}</text>')
        # Favorable bar (negative delta debt => left of 0, teal)
        xf = sx(fav)
        svg.append(f'<rect x="{min(xf, x0):.1f}" y="{cy-bh/2:.1f}" width="{abs(x0-xf):.1f}" height="{bh:.1f}" fill="#0f766e" fill-opacity="0.88"/>')
        svg.append(f'<text x="{xf-4:.1f}" y="{cy+3:.1f}" text-anchor="end" fill="#0f766e" font-size="8.8" font-weight="700">{fav:+.2f}</text>')
        # Adverse bar (positive delta debt => right of 0, crimson)
        xa = sx(adv)
        svg.append(f'<rect x="{min(x0, xa):.1f}" y="{cy-bh/2:.1f}" width="{abs(xa-x0):.1f}" height="{bh:.1f}" fill="#b91c1c" fill-opacity="0.85"/>')
        svg.append(f'<text x="{xa+4:.1f}" y="{cy+3:.1f}" text-anchor="start" fill="#b91c1c" font-size="8.8" font-weight="700">{adv:+.2f}</text>')

    svg.append('<rect x="335" y="274" width="12" height="9" fill="#0f766e" fill-opacity="0.88"/><text x="352" y="282" font-size="9.5" fill="#1e293b">Șoc favorabil (scade Datoria 2031)</text>')
    svg.append('<rect x="570" y="274" width="12" height="9" fill="#b91c1c" fill-opacity="0.85"/><text x="587" y="282" font-size="9.5" fill="#1e293b">Șoc advers (crește Datoria 2031)</text>')

    return (
        '<div class="diagram-card">'
        '<div class="diagram-title">Figura 5. Matricea Tornado — Impact asupra Datoriei EDP în 2031 (Δ pp PIB față de Baseline)</div>'
        f'<svg viewBox="0 0 {W} {H}" width="100%" xmlns="http://www.w3.org/2000/svg" style="font-family: -apple-system, Helvetica, Arial, sans-serif;">'
        + "".join(svg)
        + "</svg></div>"
    )


CSS = """
@page {
  size: A4;
  margin: 16mm 15mm 18mm 15mm;
  @bottom-center {
    content: "Model Integrat Forecast BGC România (2024–2031) • Pagina " counter(page) " din " counter(pages);
    font-family: -apple-system, 'Helvetica Neue', Arial, sans-serif;
    font-size: 7.5pt;
    color: #64748b;
  }
}
* { box-sizing: border-box; }
body {
  font-family: -apple-system, 'Helvetica Neue', 'Segoe UI', Arial, sans-serif;
  font-size: 9.4pt;
  line-height: 1.44;
  color: #1e293b;
  max-width: 960px;
  margin: 0 auto;
  padding: 0;
}
h1 {
  font-size: 16.5pt;
  font-weight: 800;
  color: #0f172a;
  line-height: 1.22;
  margin: 0 0 10px 0;
  padding-bottom: 8px;
  border-bottom: 2.5px solid #0284c7;
}
h2 {
  font-size: 12.2pt;
  font-weight: 700;
  color: #0c4a6e;
  margin: 18px 0 8px 0;
  padding-bottom: 4px;
  border-bottom: 1px solid #cbd5e1;
  break-after: avoid;
}
h3 {
  font-size: 10.2pt;
  font-weight: 700;
  color: #1e293b;
  margin: 12px 0 6px 0;
  break-after: avoid;
}
p, ul, ol { margin: 5px 0 8px 0; }
li { margin-bottom: 3px; }
a { color: #0284c7; text-decoration: none; }
hr { border: none; border-top: 1px solid #cbd5e1; margin: 12px 0; }
code {
  font-family: 'SF Mono', Menlo, Consolas, monospace;
  font-size: 8.2pt;
  background: #f1f5f9;
  color: #0f172a;
  padding: 1px 4px;
  border-radius: 3px;
}
table {
  width: 100%;
  border-collapse: collapse;
  margin: 8px 0 12px 0;
  font-size: 8.0pt;
  line-height: 1.32;
}
thead { display: table-header-group; }
tr { break-inside: avoid; }
th {
  background: #1e293b;
  color: #ffffff;
  font-weight: 600;
  text-align: left;
  padding: 5px 6px;
  border: 1px solid #334155;
}
td {
  padding: 4.5px 6px;
  border: 1px solid #cbd5e1;
  vertical-align: top;
}
tbody tr:nth-child(even) { background: #f8fafc; }
.diagram-card {
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  background: #ffffff;
  padding: 8px 10px;
  margin: 10px 0 12px 0;
  break-inside: avoid;
}
.diagram-title {
  font-size: 9.2pt;
  font-weight: 700;
  color: #0f172a;
  text-align: center;
  margin-bottom: 4px;
}
.refresh-stamp {
  background: #f0f9ff;
  border: 1px solid #bae6fd;
  border-left: 4px solid #0284c7;
  border-radius: 4px;
  padding: 5px 10px;
  margin: 6px 0 10px 0;
  font-size: 8.2pt;
  color: #0f172a;
}
"""


def build_refresh_stamp_html(project_dir: Path) -> str:
    """Return a compact metadata banner if monthly update history exists."""
    hist_path = project_dir / "outputs" / "monthly_updates" / "history.json"
    if not hist_path.exists():
        return ""
    try:
        hist = json.loads(hist_path.read_text(encoding="utf-8"))
        entries = hist.get("entries", [])
        if not entries:
            return ""
        latest = entries[-1]
        run_date = html.escape(str(latest.get("run_date", latest.get("month_key", ""))))
        bgc_m = html.escape(str(latest.get("latest_bgc_month", "n/a")))
        esa_q = html.escape(str(latest.get("latest_esa_quarter", "n/a")))
        return (
            '<div class="refresh-stamp">'
            f"<strong>Actualizare lunară automată:</strong> {run_date} &nbsp;|&nbsp; "
            f"Ultima lună BGC: <code>{bgc_m}</code> &nbsp;|&nbsp; "
            f"Ultimul trimestru ESA: <code>{esa_q}</code>"
            "</div>\n"
        )
    except Exception:
        return ""


def render_html_to_pdf(html_path: Path, pdf_path: Path) -> bool:
    """Render an HTML file to PDF using local Google Chrome headless."""
    if not CHROME_BIN.exists():
        print(f"WARN: Chrome binary not found at {CHROME_BIN}; skipping PDF render.")
        return False
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(CHROME_BIN),
        "--headless",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path}",
        html_path.resolve().as_uri(),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0 or not pdf_path.exists():
        print(f"WARN: Chrome PDF render failed (rc={proc.returncode}): {proc.stderr[:400]}")
        return False
    print(f"Wrote {pdf_path} ({pdf_path.stat().st_size:,} bytes)")
    return True


def main(render_pdf: bool = False) -> None:
    scen_paths = pd.read_csv(DATA_PROC / "phase5_scenarios_paths_2024_2031.csv")
    tornado_df = pd.read_csv(DATA_PROC / "phase5_tornado_matrix.csv")
    mc_base = pd.read_csv(DATA_PROC / "phase5_mc_fancharts_baseline.csv")
    mc_cons = pd.read_csv(DATA_PROC / "phase5_mc_fancharts_consolidation.csv")
    fin_df = pd.read_csv(DATA_PROC / "phase4_financing_and_debt_2026_2031.csv")

    charts = {
        "[[CHART_1_SCENARIOS_ESA]]": build_chart_1_scenarios_esa(scen_paths),
        "[[CHART_2_MC_DEBT]]": build_chart_2_mc_debt(mc_base, mc_cons),
        "[[CHART_3_MC_ESA_GFN]]": build_chart_3_mc_esa_gfn(mc_base, mc_cons),
        "[[CHART_4_GFN_MIX]]": build_chart_4_gfn_mix(fin_df),
        "[[CHART_5_TORNADO]]": build_chart_5_tornado(tornado_df),
    }

    md_text = MD_PATH.read_text(encoding="utf-8")
    md = MarkdownIt("commonmark", {"html": True}).enable("table")
    body_html = md.render(md_text)

    for marker, svg_html in charts.items():
        body_html = body_html.replace(f"<p>{marker}</p>", svg_html).replace(marker, svg_html)

    stamp_html = build_refresh_stamp_html(PROJECT_DIR)
    if stamp_html and "</h1>" in body_html:
        body_html = body_html.replace("</h1>", "</h1>\n" + stamp_html, 1)

    doc_html = f"""<!DOCTYPE html>
<html lang="ro">
<head>
<meta charset="utf-8"/>
<title>Raport Final — Model Integrat Forecast BGC România (2024–2031)</title>
<style>{CSS}</style>
</head>
<body>
{body_html}
</body>
</html>
"""
    HTML_OUT.parent.mkdir(parents=True, exist_ok=True)
    HTML_OUT.write_text(doc_html, encoding="utf-8")
    print(f"Wrote {HTML_OUT} ({HTML_OUT.stat().st_size:,} bytes)")
    if render_pdf:
        render_html_to_pdf(HTML_OUT, PDF_OUT)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", action="store_true", help="Also render PDF via Chrome headless")
    args = parser.parse_args()
    main(render_pdf=args.pdf)
