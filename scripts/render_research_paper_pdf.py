#!/usr/bin/env python3
"""Render Research_Paper_Romania_Fiscal_DSA_Model.md with formal HTML equations and 6 vector SVG charts."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
import pandas as pd
from markdown_it import MarkdownIt

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from render_final_report_pdf import (
    CSS as BASE_CSS,
    build_chart_1_scenarios_esa,
    build_chart_2_mc_debt,
    build_chart_3_mc_esa_gfn,
    build_chart_4_gfn_mix,
    build_chart_5_tornado,
    build_refresh_stamp_html,
    render_html_to_pdf,
)

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_PROC = PROJECT_DIR / "data" / "processed"
MD_PATH = PROJECT_DIR / "Research_Paper_Romania_Fiscal_DSA_Model.md"
PDF_OUT = PROJECT_DIR / "Research_Paper_Romania_Fiscal_DSA_Model.pdf"
HTML_OUT = PROJECT_DIR / "outputs" / "build_cache" / "research_paper.html"


def build_chart_0_architecture() -> str:
    """Crisp vector SVG diagram of the 8-module coupled fixed-point fiscal & DSA system."""
    return """
<div class="diagram-card">
<div class="diagram-title">Figura 0. Arhitectura Cuplată în Punct Fix a Modelului BGC–Finanțare–Datorie–Macro (8 Module)</div>
<svg viewBox="0 0 880 340" width="100%" xmlns="http://www.w3.org/2000/svg" style="font-family: -apple-system, Helvetica, Arial, sans-serif;">
  <defs>
    <marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#334155"/>
    </marker>
    <marker id="arr-red" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#b91c1c"/>
    </marker>
    <marker id="arr-teal" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#0f766e"/>
    </marker>
  </defs>

  <!-- Module 8 Top -->
  <rect x="210" y="10" width="460" height="46" rx="7" fill="#0f172a"/>
  <text x="440" y="30" text-anchor="middle" fill="#ffffff" font-size="11.5" font-weight="700">M8. Motor Scenarii (S0–S7), Matrice Tornado &amp; Monte Carlo Cholesky (N=500)</text>
  <text x="440" y="46" text-anchor="middle" fill="#cbd5e1" font-size="9.5">Solver Punct Fix (ω=0.65 / 0.85, tol=1e-3 mil. RON) • Reconciliere 2024–2031</text>

  <!-- Row 2: M1 & M4 -->
  <rect x="24" y="80" width="380" height="52" rx="7" fill="#eff6ff" stroke="#1d4ed8" stroke-width="1.5"/>
  <text x="214" y="101" text-anchor="middle" fill="#1e3a8a" font-size="11" font-weight="700">M1. Macroeconomie &amp; Demografie (CNSP 2026-10 + INS 65+)</text>
  <text x="214" y="118" text-anchor="middle" fill="#334155" font-size="9.2">PIB nominal/real, Consum, FBCF, Salarii, IPC, Curs FX, Output Gap</text>

  <rect x="476" y="80" width="380" height="52" rx="7" fill="#f0fdf4" stroke="#15803d" stroke-width="1.5"/>
  <text x="666" y="101" text-anchor="middle" fill="#14532d" font-size="11" font-weight="700">M4. Fonduri Europene &amp; SAFE (2024–2031)</text>
  <text x="666" y="118" text-anchor="middle" fill="#334155" font-size="9.2">Granturi FEN/PNRR (Venituri &amp; Cheltuieli) vs. Împrumuturi PNRR/SAFE (1:1 Deficit)</text>

  <!-- Row 3: M2 & M3 -->
  <rect x="24" y="156" width="380" height="56" rx="7" fill="#f8fafc" stroke="#0284c7" stroke-width="1.5"/>
  <text x="214" y="177" text-anchor="middle" fill="#0c4a6e" font-size="11" font-weight="700">M2. Venituri Cash BGC (11 Fluxuri Reciproc Exclusive)</text>
  <text x="214" y="193" text-anchor="middle" fill="#334155" font-size="9">TVA (21%/11%, Gap), CAS/CASS, Venit/Dividende 16%, Profit (lag t/t-1),</text>
  <text x="214" y="205" text-anchor="middle" fill="#334155" font-size="9">Accize, Proprietate, Alte fiscale, Nefiscale, Granturi UE</text>

  <rect x="476" y="156" width="380" height="56" rx="7" fill="#fff7ed" stroke="#c2410c" stroke-width="1.5"/>
  <text x="666" y="177" text-anchor="middle" fill="#7c2d12" font-size="11" font-weight="700">M3. Cheltuieli Cash BGC (12 Fluxuri Reciproc Exclusive)</text>
  <text x="666" y="193" text-anchor="middle" fill="#334155" font-size="9">Personal, Bunuri/Servicii, Asistență Socială (68% Pensii L360 / PBSNTM),</text>
  <text x="666" y="205" text-anchor="middle" fill="#334155" font-size="9">Subvenții, Capital Național, Proiecte UE &amp; Dobânzi Endogene</text>

  <!-- Row 4: M7, M5, M6 -->
  <rect x="24" y="242" width="256" height="68" rx="7" fill="#f0fdfa" stroke="#0f766e" stroke-width="1.5"/>
  <text x="152" y="262" text-anchor="middle" fill="#134e4a" font-size="10.5" font-weight="700">M7. Punte Cash–ESA &amp; PBSNTM</text>
  <text x="152" y="278" text-anchor="middle" fill="#334155" font-size="8.8">ESA B.9, D.41, CAB (ε=0.36)</text>
  <text x="152" y="292" text-anchor="middle" fill="#334155" font-size="8.8">Chelt. Primare Nete vs. Plafoane</text>
  <text x="152" y="304" text-anchor="middle" fill="#0f766e" font-size="8.5" font-weight="600">Cont Control (0.3% / 0.6% PIB)</text>

  <rect x="312" y="242" width="256" height="68" rx="7" fill="#fef2f2" stroke="#b91c1c" stroke-width="1.6"/>
  <text x="440" y="262" text-anchor="middle" fill="#7f1d1d" font-size="10.5" font-weight="700">M5. Finanțare GFN &amp; Spread-uri</text>
  <text x="440" y="278" text-anchor="middle" fill="#334155" font-size="8.8">5 Instrumente + Cohorte Scadențe</text>
  <text x="440" y="292" text-anchor="middle" fill="#334155" font-size="8.8">ASW 10Y EUR (R²=0.845), Nexus Bănci/P2</text>
  <text x="440" y="304" text-anchor="middle" fill="#b91c1c" font-size="8.5" font-weight="600">Dobânzi Endogene → M3</text>

  <rect x="600" y="242" width="256" height="68" rx="7" fill="#faf5ff" stroke="#7e22ce" stroke-width="1.5"/>
  <text x="728" y="262" text-anchor="middle" fill="#581c87" font-size="10.5" font-weight="700">M6. Datorie EDP &amp; Snowball DSA</text>
  <text x="728" y="278" text-anchor="middle" fill="#334155" font-size="8.8">Stocuri RON/EUR/USD + Reevaluare FX</text>
  <text x="728" y="292" text-anchor="middle" fill="#334155" font-size="8.8">Descompunere (r-g), PB, SFA (&lt;1e-13)</text>
  <text x="728" y="304" text-anchor="middle" fill="#7e22ce" font-size="8.5" font-weight="600">Datorie_t → Spread M5</text>

  <!-- Connecting arrows -->
  <line x1="330" y1="56" x2="240" y2="79" stroke="#334155" stroke-width="1.3" marker-end="url(#arr)"/>
  <line x1="550" y1="56" x2="640" y2="79" stroke="#334155" stroke-width="1.3" marker-end="url(#arr)"/>
  <line x1="214" y1="132" x2="214" y2="155" stroke="#334155" stroke-width="1.3" marker-end="url(#arr)"/>
  <line x1="360" y1="132" x2="540" y2="155" stroke="#334155" stroke-width="1.2" marker-end="url(#arr)"/>
  <line x1="666" y1="132" x2="666" y2="155" stroke="#334155" stroke-width="1.3" marker-end="url(#arr)"/>
  <line x1="540" y1="132" x2="360" y2="155" stroke="#334155" stroke-width="1.2" marker-end="url(#arr)"/>
  <line x1="214" y1="212" x2="170" y2="241" stroke="#334155" stroke-width="1.3" marker-end="url(#arr)"/>
  <line x1="600" y1="212" x2="230" y2="241" stroke="#334155" stroke-width="1.2" marker-end="url(#arr)"/>
  <line x1="280" y1="276" x2="311" y2="276" stroke="#334155" stroke-width="1.3" marker-end="url(#arr)"/>
  <line x1="568" y1="276" x2="599" y2="276" stroke="#334155" stroke-width="1.3" marker-end="url(#arr)"/>
  <!-- Endogenous interest & feedback loops -->
  <path d="M 465 242 L 465 224 L 620 224 L 620 213" fill="none" stroke="#b91c1c" stroke-width="1.5" marker-end="url(#arr-red)"/>
  <path d="M 105 242 L 10 242 L 10 106 L 23 106" fill="none" stroke="#0f766e" stroke-width="1.4" stroke-dasharray="4,3" marker-end="url(#arr-teal)"/>
  <text x="152" y="328" text-anchor="middle" fill="#0f766e" font-size="8.8" font-weight="600">Buclă Macro-Fiscală (Multiplicatori ΔPIB) ← ← ←</text>
  <text x="530" y="328" text-anchor="middle" fill="#b91c1c" font-size="8.8" font-weight="600">Buclă Dobândă Endogenă &amp; Spread (Doom-Loop) ← ← ←</text>
</svg>
</div>
"""


def _eq(num: int, html_expr: str, desc: str) -> str:
    return (
        f'<div class="eq-row">'
        f'<div class="eq-body">{html_expr}<div class="eq-desc">{desc}</div></div>'
        f'<div class="eq-num">({num})</div>'
        f"</div>"
    )


def build_eq_blocks() -> dict[str, str]:
    return {
        "[[EQ_BLOCK_REV]]": (
            '<div class="eq-group">'
            + _eq(
                1,
                "<i>TVA</i><sub>t</sub> = <i>TVA</i><sub>t−1</sub> · [1 + <i>ε</i><sub>TVA</sub> · (0.75·<i>g</i><sub>C,t</sub> + 0.25·<i>g</i><sub>FBCF,t</sub>)] · <span class='frac'><span class='frac-num'><i>τ</i><sup>eff</sup><sub>TVA,t</sub></span><span class='frac-den'><i>τ</i><sup>eff</sup><sub>TVA,t−1</sub></span></span> · <span class='frac'><span class='frac-num'>1 − <i>Gap</i><sub>t</sub></span><span class='frac-den'>1 − <i>Gap</i><sub>t−1</sub></span></span>",
                "Unde <i>ε</i><sub>TVA</sub> = 0.974, <i>g</i><sub>C,t</sub> și <i>g</i><sub>FBCF,t</sub> sunt ratele nominale ale consumului privat și FBCF, iar <i>τ</i><sup>eff</sup><sub>TVA,t</sub> ponderează cota standard (19% → 21%) și cotele reduse (→ 11%).",
            )
            + _eq(
                2,
                "<i>CIT</i><sub>t</sub> = <i>CIT</i><sub>t−1</sub> · [1 + <i>ε</i><sub>CIT</sub> · (<i>w</i><sub>0</sub>·<i>g</i><sub>PIB,t</sub> + <i>w</i><sub>1</sub>·<i>g</i><sub>PIB,t−1</sub>)] · <span class='frac'><span class='frac-num'><i>τ</i><sub>CIT,t</sub></span><span class='frac-den'><i>τ</i><sub>CIT,t−1</sub></span></span> · (1 + <i>δ</i><sub>IMCA,t</sub>)",
                "Unde <i>ε</i><sub>CIT</sub> = 1.25, <i>w</i><sub>0</sub> = 0.878, <i>w</i><sub>1</sub> = 0.122 (din regresia cu lag distribuit), iar <i>δ</i><sub>IMCA,2027</sub> = −2.5% reflectă expirarea IMCA în 2027.",
            )
            + _eq(
                3,
                "<i>VENITURI</i><sub>t</sub> = <i>TVA</i><sub>t</sub> + <i>ACCIZE</i><sub>t</sub> + <i>CIT</i><sub>t</sub> + <i>PIT</i><sub>t</sub> + <i>PROP</i><sub>t</sub> + <i>ALTE_FISC</i><sub>t</sub> + <i>CONTR</i><sub>t</sub> + <i>NEFISC</i><sub>t</sub> + <i>UE_GR_REV</i><sub>t</sub> + <i>CAP_DON</i><sub>t</sub>",
                "Identitate exhaustivă a veniturilor BGC cash (<i>CONTR</i><sub>t</sub> și <i>PIT</i><sub>t</sub> cu elasticități 0.90 și 0.95 la fondul de salarii; eroare reziduală contabilă = 0.0).",
            )
            + "</div>"
        ),
        "[[EQ_BLOCK_EXP]]": (
            '<div class="eq-group">'
            + _eq(
                4,
                "<i>PERSONAL</i><sub>t</sub> = <i>PERSONAL</i><sub>t−1</sub> · (1 + <i>g</i><sub>posturi,t</sub>) · (1 + <i>g</i><sub>sal_pub,t</sub>) , &nbsp;&nbsp; <i>BUNURI</i><sub>t</sub> = <i>BUNURI</i><sub>t−1</sub> · (1 + <i>π</i><sub>t</sub>) · (1 + <i>g</i><sub>vol,t</sub>)",
                "Cheltuielile de personal urmăresc dinamica posturilor ocupate (−2.1% în 2026) și salariul public; bunurile și serviciile indexează cu inflația medie IPC <i>π</i><sub>t</sub> plus volumul real.",
            )
            + _eq(
                5,
                "<i>ASIST_SOC</i><sub>t</sub> = <i>PENSII</i><sub>t−1</sub> · (1 + <i>g</i><sub>VPR,t</sub><sup>(mode)</sup>) · (1 + 0.5·<i>g</i><sub>POP65+,t</sub>) · (1 + <i>δ</i><sub>carry,t</sub>) + <i>ALTE_SOC</i><sub>t−1</sub> · (1 + <i>π</i><sub>t</sub>) · (1 + <i>g</i><sub>soc_real,t</sub>)",
                "Comutator de politică: în regimul <code>statutory_l360</code>, <i>g</i><sub>VPR,t</sub> = <i>π</i><sub>t−2</sub> + 0.5·max(0, <i>g</i><sub>w_real,t−2</sub>); în regimul <code>capped_pbsntm</code>, VPR=81 RON în 2025–2026 urmat de indexare temperată.",
            )
            + "</div>"
        ),
        "[[EQ_BLOCK_EU]]": (
            '<div class="eq-group">'
            + _eq(
                6,
                "Δ<i>SOLD</i><sub>UE,t</sub> = (<i>UE_COH_REV</i><sub>t</sub> + <i>PNRR_GR_REV</i><sub>t</sub>) − (<i>UE_FEN_EXP</i><sub>t</sub> + <i>PNRR_GR_EXP</i><sub>t</sub> + <i>PNRR_LN_EXP</i><sub>t</sub> + <i>SAFE_LN_EXP</i><sub>t</sub>)",
                "Granturile rambursate sunt neutre asupra deficitului; cofinanțarea națională, decalajele și cheltuielile din împrumuturi PNRR/SAFE lărgesc deficitul cash BGC în proporție de 1:1.",
            )
            + _eq(
                7,
                "<i>SOLD</i><sub>t</sub> = <i>VENITURI</i><sub>t</sub> − <i>CHELTUIELI</i><sub>t</sub> , &nbsp;&nbsp; <i>SOLD_PRIMAR</i><sub>t</sub> = <i>SOLD</i><sub>t</sub> + <i>DOBANZI</i><sub>t</sub>",
                "Soldul cash total și soldul primar BGC (toate cele 12 linii de cheltuieli se însumează exact fără reziduu).",
            )
            + "</div>"
        ),
        "[[EQ_BLOCK_ESA_PBSNTM]]": (
            '<div class="eq-group">'
            + _eq(
                8,
                "<i>ESA_B9</i><sub>t</sub> = <i>SOLD</i><sub>t</sub> − (<i>ESA_D41</i><sub>t</sub> − <i>DOBANZI</i><sub>t</sub>) + <i>ADJ_SAFE_UE</i><sub>t</sub> + <i>ADJ_PAYABLES</i><sub>t</sub> , &nbsp;&nbsp; <i>CAB</i><sub>t</sub> = <span class='frac'><span class='frac-num'><i>ESA_B9</i><sub>t</sub></span><span class='frac-den'><i>PIB</i><sub>t</sub></span></span> − 0.36 · <i>OG</i><sub>t</sub>",
                "Puntea Cash–ESA 2010 (dobânzi <i>accrual</i> <i>D.41</i>, livrări militare SAFE, arierate) și Soldul Ajustat Ciclic cu semi-elasticitatea Mourre (0.36).",
            )
            + _eq(
                9,
                "<i>NET_PRIM_PRE</i><sub>t</sub> = <i>ESA_TE</i><sub>t</sub> − <i>ESA_D41</i><sub>t</sub> − <i>EU_FUNDED</i><sub>t</sub> − <i>NAT_COFIN</i><sub>t</sub> − <i>CYC_UNEMP</i><sub>t</sub> − <i>ONEOFF</i><sub>t</sub>",
                "Definirea cheltuielilor primare nete finanțate național conform Regulamentului (UE) 2024/1263 (împrumuturile PNRR/SAFE și dobânzile naționale <i>nu</i> sunt excluse în aceleași reguli).",
            )
            + _eq(
                10,
                "<i>g</i><sub>NET,t</sub>(%) = <span class='frac'><span class='frac-num'><i>NET_PRIM_PRE</i><sub>t</sub> − <i>NET_PRIM_PRE</i><sub>t−1</sub> − <i>DRM</i><sub>t</sub></span><span class='frac-den'><i>NET_PRIM_PRE</i><sub>t−1</sub></span></span> · 100 ≤ <i>Plafon</i><sub>EDP,t</sub> , &nbsp;&nbsp; <i>DEV</i><sub>cum,t</sub> = Σ<sub>s=2025..t</sub> <i>DEV</i><sub>s</sub>",
                "Rata netă de creștere după măsuri discreționare pe venituri (<i>DRM</i><sub>t</sub>) și monitorizarea Contului de Control (praguri: +0.3% PIB anual, +0.6% PIB cumulat).",
            )
            + "</div>"
        ),
        "[[EQ_BLOCK_GFN_SPREAD]]": (
            '<div class="eq-group">'
            + _eq(
                11,
                "<i>GFN</i><sub>t</sub> = (−<i>SOLD</i><sub>t</sub>) + <i>REDEMP</i><sub>exist,t</sub>(<i>e</i><sub>t</sub>) + Σ<sub>s&lt;t</sub> <i>MAT_COHORT</i><sub>s→t</sub>(<i>e</i><sub>t</sub>) + Δ<i>BUFFER</i><sub>t</sub> = Σ<sub>k=1..5</sub> <i>ISS</i><sub>k,t</sub>",
                "Identitatea Necesarului Brut de Finanțare alocat exhaustiv pe 5 canale: Concesional UE (15Y), Retail (3Y), T-Bills (1Y), Titluri RON (5Y) și Eurobonduri EUR/USD (9Y).",
            )
            + _eq(
                12,
                "<i>ASW</i><sub>10Y,EUR,t</sub> = −70.77 + 1.162·<i>CDS</i><sub>CEE,t</sub> + 2.958·<i>d</i><sub>t</sub> + 11.498·|<i>b</i><sub>ESA,t</sub>| + 6.550·<i>π</i><sub>t</sub> + <i>u</i><sub>sp,t</sub>",
                "Ecuația endogenă a spread-ului suveran (în bps; constanta include ajustarea de aliniere +25 bps la noiembrie 2026) determinând curbele EUR, USD și RON (+ diferențial termic CPI).",
            )
            + _eq(
                13,
                "<i>DOBANZI</i><sub>endog,t</sub> = <i>INT</i><sub>exist,t</sub>(<i>e</i><sub>t</sub>) + Σ<sub>s&lt;t</sub> Σ<sub>k</sub> <i>STOC</i><sub>k,s→t</sub>(<i>e</i><sub>t</sub>)·<i>r</i><sub>k,s</sub> + Σ<sub>k</sub> <i>ISS</i><sub>k,t</sub>·<i>r</i><sub>k,t</sub>·<i>w</i><sub>intra</sub>",
                "Dobânda cash endogenă pe stocul pre-snapshot ajustat FX, cohorte precedente 2026..<i>t</i>−1 (scalate în 2026 la 0.34 post-august) și emisiuni curente cu pondere intra-anuală <i>w</i><sub>intra</sub> = 0.45.",
            )
            + "</div>"
        ),
        "[[EQ_BLOCK_DEBT_SNOWBALL]]": (
            '<div class="eq-group">'
            + _eq(
                14,
                "<i>D</i><sub>t</sub> = <i>D</i><sub>RON,t</sub> + <i>D</i><sub>EUR,t</sub> + <i>D</i><sub>USD,t</sub> = <i>D</i><sub>t−1</sub> + (−<i>SOLD</i><sub>t</sub> + Δ<i>BUFFER</i><sub>t</sub>) + <i>FX_REVAL</i><sub>t</sub>",
                "Legea de mișcare a datoriei brute EDP cu reevaluare explicită pe stocurile valutare <i>FX_REVAL</i><sub>t</sub> = (<i>D</i><sub>EUR,t−1</sub> + <i>D</i><sub>USD,t−1</sub>)·(<i>e</i><sub>t</sub>/<i>e</i><sub>t−1</sub> − 1).",
            )
            + _eq(
                15,
                "<i>d</i><sub>t</sub> − <i>d</i><sub>t−1</sub> = −<i>pb</i><sub>ESA,t</sub> + <span class='frac'><span class='frac-num'><i>r</i><sub>eff,t</sub> − <i>g</i><sub>nom,t</sub></span><span class='frac-den'>1 + <i>g</i><sub>nom,t</sub></span></span> · <i>d</i><sub>t−1</sub> + <span class='frac'><span class='frac-num'><i>FX_REVAL</i><sub>t</sub></span><span class='frac-den'><i>PIB</i><sub>t</sub></span></span>·100 + <span class='frac'><span class='frac-num'><i>SFA</i><sub>other,t</sub></span><span class='frac-den'><i>PIB</i><sub>t</sub></span></span>·100",
                "Descompunerea exactă Maastricht Snowball (verificată la precizie &lt; 1.6 × 10⁻¹⁴ pp PIB), unde <i>r</i><sub>eff,t</sub> = <i>ESA_D41</i><sub>t</sub> / <i>D</i><sub>t−1</sub>.",
            )
            + "</div>"
        ),
        "[[EQ_BLOCK_MACRO_MC]]": (
            '<div class="eq-group">'
            + _eq(
                16,
                "Δ<i>g</i><sup>real</sup><sub>t</sub> = Σ<sub>j∈{cap,cur,tax}</sub> (<i>μ</i><sub>j,0</sub>·Δ<i>imp</i><sub>j,t</sub> + <i>μ</i><sub>j,1</sub>·Δ<i>imp</i><sub>j,t−1</sub>) , &nbsp;&nbsp; <b>u</b><sub>t</sub><sup>(i)</sup> = 0.30·<b>u</b><sub>t−1</sub><sup>(i)</sup> + √(1−0.30²)·(<b>L z</b><sub>t</sub><sup>(i)</sup> ⊙ <b>σ</b>)",
                "Bucla de feedback cu multiplicatori (0.85/0.25 capex, 0.50/0.15 curent, −0.35/−0.10 taxe) și generatorul stochastic AR(1)–Cholesky (<i>N</i> = 500 extrageri).",
            )
            + "</div>"
        ),
    }


PAPER_CSS = (
    BASE_CSS
    + """
@page {
  @bottom-center {
    content: "Working Paper • Model Integrat BGC & DSA România (2024–2031) • Pagina " counter(page) " din " counter(pages);
    font-family: -apple-system, 'Helvetica Neue', Arial, sans-serif;
    font-size: 7.5pt;
    color: #64748b;
  }
}
body {
  font-size: 9.2pt;
  line-height: 1.43;
}
.eq-group {
  margin: 7px 0 11px 0;
}
.eq-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-left: 3.5px solid #0284c7;
  border-radius: 4px;
  padding: 7px 11px;
  margin-bottom: 6px;
  break-inside: avoid;
}
.eq-body {
  flex: 1;
  font-family: "Times New Roman", Georgia, serif;
  font-size: 10pt;
  color: #0f172a;
}
.eq-desc {
  font-family: -apple-system, 'Helvetica Neue', Arial, sans-serif;
  font-size: 7.9pt;
  color: #475569;
  margin-top: 3px;
  line-height: 1.3;
}
.eq-num {
  font-family: "Times New Roman", Georgia, serif;
  font-size: 9.8pt;
  font-weight: 700;
  color: #0c4a6e;
  margin-left: 12px;
  white-space: nowrap;
}
.frac {
  display: inline-flex;
  flex-direction: column;
  vertical-align: middle;
  text-align: center;
  margin: 0 2px;
  font-size: 8.6pt;
  line-height: 1.05;
}
.frac-num {
  border-bottom: 1px solid #0f172a;
  padding: 0 3px 1px 3px;
}
.frac-den {
  padding: 1px 3px 0 3px;
}
"""
)


def main(render_pdf: bool = False) -> None:
    scen_paths = pd.read_csv(DATA_PROC / "phase5_scenarios_paths_2024_2031.csv")
    tornado_df = pd.read_csv(DATA_PROC / "phase5_tornado_matrix.csv")
    mc_base = pd.read_csv(DATA_PROC / "phase5_mc_fancharts_baseline.csv")
    mc_cons = pd.read_csv(DATA_PROC / "phase5_mc_fancharts_consolidation.csv")
    fin_df = pd.read_csv(DATA_PROC / "phase4_financing_and_debt_2026_2031.csv")

    replacements = {
        "[[CHART_0_ARCH]]": build_chart_0_architecture(),
        "[[CHART_1_SCENARIOS_ESA]]": build_chart_1_scenarios_esa(scen_paths),
        "[[CHART_2_MC_DEBT]]": build_chart_2_mc_debt(mc_base, mc_cons),
        "[[CHART_3_MC_ESA_GFN]]": build_chart_3_mc_esa_gfn(mc_base, mc_cons),
        "[[CHART_4_GFN_MIX]]": build_chart_4_gfn_mix(fin_df),
        "[[CHART_5_TORNADO]]": build_chart_5_tornado(tornado_df),
        **build_eq_blocks(),
    }

    md_text = MD_PATH.read_text(encoding="utf-8")
    md = MarkdownIt("commonmark", {"html": True}).enable("table")
    body_html = md.render(md_text)

    for marker, html_snip in replacements.items():
        body_html = body_html.replace(f"<p>{marker}</p>", html_snip).replace(marker, html_snip)

    stamp_html = build_refresh_stamp_html(PROJECT_DIR)
    if stamp_html and "</h1>" in body_html:
        body_html = body_html.replace("</h1>", "</h1>\n" + stamp_html, 1)

    doc_html = f"""<!DOCTYPE html>
<html lang="ro">
<head>
<meta charset="utf-8"/>
<title>Research Paper — Model Integrat BGC & DSA România (2024–2031)</title>
<style>{PAPER_CSS}</style>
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
