#!/usr/bin/env python3
"""Render Raport_Deep_Research_Model_Forecast_Buget_Romania.md to HTML and PDF via Chrome."""

from __future__ import annotations

import html
import re
from pathlib import Path
from markdown_it import MarkdownIt

PROJECT_DIR = Path(__file__).resolve().parent.parent
MD_PATH = PROJECT_DIR / "Raport_Deep_Research_Model_Forecast_Buget_Romania.md"
HTML_OUT = Path(
    "/Users/adicodirlasu/.gemini/antigravity/brain/e2bfe4ff-ccd9-464c-a8f9-83b20929df35/scratch/report.html"
)

ARCHITECTURE_SVG = """
<div class="diagram-card">
<div class="diagram-title">Arhitectura Modulară a Modelului de Prognoză și Finanțare BGC (8 Module Interconectate)</div>
<svg viewBox="0 0 960 610" width="100%" xmlns="http://www.w3.org/2000/svg" style="font-family: -apple-system, 'Helvetica Neue', Arial, sans-serif;">
  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#334155" />
    </marker>
    <marker id="arrow-dash" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#0f766e" />
    </marker>
    <filter id="shadow" x="-3%" y="-3%" width="106%" height="108%">
      <feDropShadow dx="0" dy="2" stdDeviation="2.5" flood-color="#0f172a" flood-opacity="0.08"/>
    </filter>
  </defs>

  <!-- Row 1: M8 Scenario Engine (top) -->
  <g filter="url(#shadow)">
    <rect x="255" y="14" width="450" height="58" rx="8" fill="#0f172a" stroke="#1e293b" stroke-width="1.5"/>
    <text x="480" y="38" text-anchor="middle" fill="#ffffff" font-size="13" font-weight="700">8. Motor Scenarii, Sensibilitate &amp; Monte Carlo</text>
    <text x="480" y="56" text-anchor="middle" fill="#cbd5e1" font-size="10.5">6 Scenarii Predefinite • Matrice Tornado • Simulare Cholesky (1.000–5.000 iterații)</text>
  </g>

  <!-- Row 2: M1 Macro & M4 EU Funds -->
  <g filter="url(#shadow)">
    <rect x="30" y="114" width="415" height="68" rx="8" fill="#eff6ff" stroke="#1d4ed8" stroke-width="1.5"/>
    <text x="237" y="139" text-anchor="middle" fill="#1e3a8a" font-size="12.5" font-weight="700">1. Modul Macroeconomic &amp; Demografic</text>
    <text x="237" y="157" text-anchor="middle" fill="#334155" font-size="10">PIB nominal/real, Consum, Salarii, Inflație, Curs FX</text>
    <text x="237" y="171" text-anchor="middle" fill="#334155" font-size="10">Demografie (pensionari, cohorte) + Buclă feedback</text>
  </g>

  <g filter="url(#shadow)">
    <rect x="515" y="114" width="415" height="68" rx="8" fill="#f0fdf4" stroke="#15803d" stroke-width="1.5"/>
    <text x="722" y="139" text-anchor="middle" fill="#14532d" font-size="12.5" font-weight="700">4. Modul Fonduri Europene (FEN)</text>
    <text x="722" y="157" text-anchor="middle" fill="#334155" font-size="10">PNRR Closeout (aug. 2026: grant + împrumut)</text>
    <text x="722" y="171" text-anchor="middle" fill="#334155" font-size="10">Politica de Coeziune 2021–2027 • Instrumentul SAFE</text>
  </g>

  <!-- Row 3: M2 Revenues & M3 Expenditures -->
  <g filter="url(#shadow)">
    <rect x="30" y="232" width="415" height="68" rx="8" fill="#f8fafc" stroke="#0284c7" stroke-width="1.5"/>
    <text x="237" y="257" text-anchor="middle" fill="#0c4a6e" font-size="12.5" font-weight="700">2. Modul Venituri Bugetare (Bottom-Up)</text>
    <text x="237" y="275" text-anchor="middle" fill="#334155" font-size="10">TVA (21%/11%, VAT Gap ~30%), CAS/CASS/CAM, Pilon II</text>
    <text x="237" y="289" text-anchor="middle" fill="#334155" font-size="10">Venit/Dividende 16%, Profit/Micro/Bănci, Accize, Nefiscale</text>
  </g>

  <g filter="url(#shadow)">
    <rect x="515" y="232" width="415" height="68" rx="8" fill="#fff7ed" stroke="#c2410c" stroke-width="1.5"/>
    <text x="722" y="257" text-anchor="middle" fill="#7c2d12" font-size="12.5" font-weight="700">3. Modul Cheltuieli Bugetare (Titluri &amp; COFOG)</text>
    <text x="722" y="275" text-anchor="middle" fill="#334155" font-size="10">Asistență Socială (Pensii L360), Personal, Bunuri &amp; Servicii</text>
    <text x="722" y="289" text-anchor="middle" fill="#334155" font-size="10">Subvenții, Investiții Naționale/UE, Dobânzi Endogene</text>
  </g>

  <!-- Row 4: M5 Deficit Financing & M6 Debt/DSA -->
  <g filter="url(#shadow)">
    <rect x="30" y="356" width="415" height="76" rx="8" fill="#fef2f2" stroke="#b91c1c" stroke-width="1.8"/>
    <text x="237" y="381" text-anchor="middle" fill="#7f1d1d" font-size="12.5" font-weight="700">5. Modul Finanțare Deficit &amp; Lichiditate (GFN)</text>
    <text x="237" y="399" text-anchor="middle" fill="#334155" font-size="10">GFN = Deficit Cash + Scadențe + ΔBuffer Trezorerie</text>
    <text x="237" y="413" text-anchor="middle" fill="#334155" font-size="10">5 Canale: Bănci (Nexus), Pilon II, Fidelis/Tezaur, Eurobonduri, IFI</text>
    <text x="237" y="426" text-anchor="middle" fill="#991b1b" font-size="9.5" font-weight="600">Spread suveran endogen • Prag absorbție internă • Buffer (~4 luni)</text>
  </g>

  <g filter="url(#shadow)">
    <rect x="515" y="356" width="415" height="76" rx="8" fill="#faf5ff" stroke="#7e22ce" stroke-width="1.5"/>
    <text x="722" y="381" text-anchor="middle" fill="#581c87" font-size="12.5" font-weight="700">6. Modul Datorie Publică &amp; Sustenabilitate (DSA)</text>
    <text x="722" y="399" text-anchor="middle" fill="#334155" font-size="10">Stoc pe Valute (RON/EUR/USD) &amp; Maturități (ATM / ATR)</text>
    <text x="722" y="413" text-anchor="middle" fill="#334155" font-size="10">Dobânzi Legacy + Emisiuni Noi • Efect (i − g) + Șoc FX</text>
    <text x="722" y="426" text-anchor="middle" fill="#6b21a8" font-size="9.5" font-weight="600">Praguri Legea nr. 69/2010 (45% / 50% / 55% / 60% PIB)</text>
  </g>

  <!-- Row 5: M7 Cash-ESA & EU Rules -->
  <g filter="url(#shadow)">
    <rect x="190" y="492" width="580" height="70" rx="8" fill="#f0fdfa" stroke="#0f766e" stroke-width="1.6"/>
    <text x="480" y="517" text-anchor="middle" fill="#134e4a" font-size="12.5" font-weight="700">7. Modul Reconciliere Cash ↔ ESA 2010 &amp; Reguli Fiscale UE</text>
    <text x="480" y="535" text-anchor="middle" fill="#334155" font-size="10">Bridge Cash → ESA (Arierate, Accrual, UE, Militare) • Sold Ajustat Ciclic (Mourre ε ≈ 0,34–0,38)</text>
    <text x="480" y="550" text-anchor="middle" fill="#0f766e" font-size="10" font-weight="600">Conformitate PBSNTM 2025–2031: Regula Cheltuielilor Nete (~5,2%/an) &amp; EDP (&lt;3% PIB)</text>
  </g>

  <!-- Arrows -->
  <!-- M8 -> M1, M4, M2, M3 -->
  <path d="M 350 72 L 237 112" stroke="#334155" stroke-width="1.3" fill="none" marker-end="url(#arrow)"/>
  <path d="M 610 72 L 722 112" stroke="#334155" stroke-width="1.3" fill="none" marker-end="url(#arrow)"/>
  <text x="256" y="96" fill="#475569" font-size="9.5">Șocuri macro</text>
  <text x="680" y="96" fill="#475569" font-size="9.5">Absorbție UE &amp; politici</text>

  <!-- M1 -> M2 -->
  <path d="M 237 182 L 237 230" stroke="#334155" stroke-width="1.4" fill="none" marker-end="url(#arrow)"/>
  <text x="244" y="210" fill="#475569" font-size="9.5">Baze impozabile</text>

  <!-- M1 -> M3 -->
  <path d="M 410 182 L 555 230" stroke="#334155" stroke-width="1.3" fill="none" marker-end="url(#arrow)"/>
  <text x="480" y="196" text-anchor="middle" fill="#475569" font-size="9">Salarii, IPC, șomaj</text>

  <!-- M4 -> M3 -->
  <path d="M 722 182 L 722 230" stroke="#334155" stroke-width="1.4" fill="none" marker-end="url(#arrow)"/>
  <text x="729" y="210" fill="#475569" font-size="9.5">Investiții FEN &amp; PNRR</text>

  <!-- M4 -> M2 -->
  <path d="M 555 182 L 410 230" stroke="#334155" stroke-width="1.3" fill="none" marker-end="url(#arrow)"/>
  <text x="470" y="220" text-anchor="middle" fill="#475569" font-size="9.5">Granturi UE</text>

  <!-- M2 -> M5 -->
  <path d="M 210 300 L 210 354" stroke="#334155" stroke-width="1.4" fill="none" marker-end="url(#arrow)"/>
  <text x="148" y="331" fill="#475569" font-size="9.5">Venituri BGC</text>

  <!-- M3 -> M5 -->
  <path d="M 545 300 L 405 354" stroke="#334155" stroke-width="1.3" fill="none" marker-end="url(#arrow)"/>
  <text x="475" y="320" text-anchor="middle" fill="#475569" font-size="9.5">Cheltuieli primare</text>

  <!-- M5 <-> M6 -->
  <path d="M 445 384 L 513 384" stroke="#b91c1c" stroke-width="1.4" fill="none" marker-end="url(#arrow)"/>
  <path d="M 515 414 L 447 414" stroke="#7e22ce" stroke-width="1.4" fill="none" marker-end="url(#arrow)"/>
  <text x="480" y="376" text-anchor="middle" fill="#7f1d1d" font-size="8.5">Emisiuni &amp; ΔBuf</text>
  <text x="480" y="427" text-anchor="middle" fill="#581c87" font-size="8.5">Scadențe</text>

  <!-- M6 -> M3 (endogenous interest) -->
  <path d="M 722 356 L 722 302" stroke="#7e22ce" stroke-width="1.4" fill="none" marker-end="url(#arrow)"/>
  <text x="729" y="332" fill="#581c87" font-size="9.5" font-weight="600">Dobânzi endogene</text>

  <!-- M2, M3, M6 -> M7 -->
  <path d="M 160 300 C 10 380, 10 525, 188 525" stroke="#475569" stroke-width="1.2" fill="none" marker-end="url(#arrow)"/>
  <path d="M 850 300 C 950 380, 950 525, 772 525" stroke="#475569" stroke-width="1.2" fill="none" marker-end="url(#arrow)"/>
  <path d="M 690 432 L 620 490" stroke="#475569" stroke-width="1.2" fill="none" marker-end="url(#arrow)"/>

  <!-- Feedback loop M7 -> M1 -->
  <path d="M 190 540 C -10 540, -10 148, 28 148" stroke="#0f766e" stroke-width="1.6" stroke-dasharray="5,4" fill="none" marker-end="url(#arrow-dash)"/>
  <text x="14" y="348" fill="#0f766e" font-size="9.5" font-weight="700" transform="rotate(-90 14 348)" text-anchor="middle">Bucla Endogenă Macro-Fiscală (Multiplicatori)</text>
</svg>
</div>
"""


def _find_matching_brace(s: str, start: int) -> int:
    depth = 0
    for i in range(start, len(s)):
        if s[i] == "{":
            depth += 1
        elif s[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    return -1


def _replace_fracs(expr: str) -> str:
    while r"\frac{" in expr:
        idx = expr.index(r"\frac{")
        num_start = idx + 5
        num_end = _find_matching_brace(expr, num_start)
        if num_end == -1 or num_end + 1 >= len(expr) or expr[num_end + 1] != "{":
            break
        den_start = num_end + 1
        den_end = _find_matching_brace(expr, den_start)
        if den_end == -1:
            break
        num = _replace_fracs(expr[num_start + 1 : num_end])
        den = _replace_fracs(expr[den_start + 1 : den_end])
        repl = (
            f'<span class="frac"><span class="frac-num">{num}</span>'
            f'<span class="frac-den">{den}</span></span>'
        )
        expr = expr[:idx] + repl + expr[den_end + 1 :]
    return expr


def _replace_underbrace(expr: str) -> str:
    while r"\underbrace{" in expr:
        idx = expr.index(r"\underbrace{")
        b_start = idx + 11
        b_end = _find_matching_brace(expr, b_start)
        if b_end == -1:
            break
        inner = _replace_underbrace(expr[b_start + 1 : b_end])
        rest = expr[b_end + 1 :]
        label = ""
        consumed = 0
        m = re.match(r"^\s*_\{", rest)
        if m:
            l_start = b_end + 1 + m.end() - 1
            l_end = _find_matching_brace(expr, l_start)
            if l_end != -1:
                label = expr[l_start + 1 : l_end]
                consumed = l_end - b_end
        repl = (
            f'<span class="ubrace"><span class="ub-expr">{inner}</span>'
            f'<span class="ub-label">{label}</span></span>'
            if label
            else inner
        )
        expr = expr[:idx] + repl + expr[b_end + 1 + consumed :]
    return expr


def _replace_text_macros(expr: str) -> str:
    # Handle \overline{X} and \bar{X}
    for bar_cmd in (r"\overline{", r"\bar{"):
        while bar_cmd in expr:
            idx = expr.index(bar_cmd)
            s = idx + len(bar_cmd) - 1
            e = _find_matching_brace(expr, s)
            if e == -1:
                break
            inner = expr[s + 1 : e]
            expr = expr[:idx] + f'<span class="overline">{inner}</span>' + expr[e + 1 :]
    # Handle \text{...}, \mathrm{...}, \mathcal{N}
    for cmd in (r"\text{", r"\mathrm{"):
        while cmd in expr:
            idx = expr.index(cmd)
            s = idx + len(cmd) - 1
            e = _find_matching_brace(expr, s)
            if e == -1:
                break
            inner = expr[s + 1 : e]
            expr = expr[:idx] + inner + expr[e + 1 :]
    expr = expr.replace(r"\mathcal{N}", "N")
    return expr


def _replace_sub_sup(expr: str) -> str:
    # Replace ^{...} and _{...} first, then single-char ^x and _x
    def _sub_braced(m: re.Match[str]) -> str:
        tag = "sup" if m.group(1) == "^" else "sub"
        return f"<{tag}>{m.group(2)}</{tag}>"

    # Iterative to handle simple nested braces
    for _ in range(3):
        expr = re.sub(r"([_^])\{([^{}]+)\}", _sub_braced, expr)
    expr = re.sub(r"\^([A-Za-z0-9\*\+\-])", r"<sup>\1</sup>", expr)
    expr = re.sub(r"_([A-Za-z0-9])", r"<sub>\1</sub>", expr)
    return expr


LATEX_REPLACEMENTS = [
    (r"\left(", "("),
    (r"\right)", ")"),
    (r"\left[", "["),
    (r"\right]", "]"),
    (r"\sum", "∑"),
    (r"\prod", "∏"),
    (r"\varepsilon", "ε"),
    (r"\epsilon", "ε"),
    (r"\Delta", "Δ"),
    (r"\Sigma", "Σ"),
    (r"\alpha", "α"),
    (r"\beta", "β"),
    (r"\gamma", "γ"),
    (r"\theta", "θ"),
    (r"\lambda", "λ"),
    (r"\phi", "φ"),
    (r"\pi", "π"),
    (r"\tau", "τ"),
    (r"\omega", "ω"),
    (r"\cdot", "·"),
    (r"\times", "×"),
    (r"\equiv", "≡"),
    (r"\approx", "≈"),
    (r"\le", "≤"),
    (r"\ge", "≥"),
    (r"\neq", "≠"),
    (r"\to", "→"),
    (r"\leftrightarrow", "↔"),
    (r"\sim", "~"),
    (r"\in", "∈"),
    (r"\max", "max"),
    (r"\ln", "ln"),
    (r"\qquad", "&emsp;&emsp;"),
    (r"\quad", "&emsp;"),
    (r"\,", " "),
    (r"\&", "&amp;"),
    (r"\%", "%"),
    (r"\bar{w}", "w̄"),
    (r"\bar{g}", "ḡ"),
    (r"\bar{\theta}", "θ̄"),
    (r"\{", "{"),
    (r"\}", "}"),
]


def latex_to_html(raw: str, display: bool = False) -> str:
    expr = raw.strip()
    expr = html.escape(expr, quote=False)
    for src, dst in LATEX_REPLACEMENTS:
        # Note: html.escape turned & into &amp; so handle \&
        if src == r"\&":
            expr = expr.replace(r"\&amp;", "&amp;")
        else:
            expr = expr.replace(src, dst)
    expr = _replace_text_macros(expr)
    expr = _replace_underbrace(expr)
    expr = _replace_fracs(expr)
    expr = _replace_sub_sup(expr)
    # Clean any remaining stray braces used for grouping
    expr = expr.replace("{", "").replace("}", "")
    if display:
        return f'<div class="math-block">{expr}</div>'
    return f'<span class="math-inline">{expr}</span>'


def preprocess_markdown(md_text: str) -> str:
    # 1. Replace mermaid block with inline SVG
    md_text = re.sub(
        r"```mermaid\n.*?\n```",
        ARCHITECTURE_SVG,
        md_text,
        flags=re.DOTALL,
    )

    # 2. Protect escaped literal \$ in prose
    md_text = md_text.replace(r"\$", "__ESCAPED_DOLLAR__")

    # 3. Protect fenced code blocks from math replacement
    code_blocks: list[str] = []

    def _save_code(m: re.Match[str]) -> str:
        code_blocks.append(m.group(0))
        return f"__CODE_BLOCK_{len(code_blocks) - 1}__"

    md_text = re.sub(r"```.*?```", _save_code, md_text, flags=re.DOTALL)

    # 4. Convert display math $$...$$
    def _conv_display(m: re.Match[str]) -> str:
        return "\n" + latex_to_html(m.group(1), display=True) + "\n"

    md_text = re.sub(r"\$\$(.+?)\$\$", _conv_display, md_text, flags=re.DOTALL)

    # 5. Convert inline math $...$
    def _conv_inline(m: re.Match[str]) -> str:
        return latex_to_html(m.group(1), display=False)

    md_text = re.sub(r"(?<!\$)\$(?!\$)([^$\n]+?)(?<!\$)\$(?!\$)", _conv_inline, md_text)

    # 6. Restore code blocks and escaped dollars
    for idx, cb in enumerate(code_blocks):
        md_text = md_text.replace(f"__CODE_BLOCK_{idx}__", cb)
    md_text = md_text.replace("__ESCAPED_DOLLAR__", "$")
    return md_text


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="ro">
<head>
<meta charset="UTF-8">
<title>Raport Deep Research — Model de Prognoză și Finanțare a Bugetului României</title>
<style>
  @page {
    size: A4;
    margin: 18mm 15mm 18mm 15mm;
    @bottom-right {
      content: "Pagina " counter(page) " din " counter(pages);
      font-size: 8.5pt;
      color: #64748b;
    }
    @bottom-left {
      content: "Model Forecast & Analiză Bugetul României (BGC)";
      font-size: 8.5pt;
      color: #64748b;
    }
  }
  * { box-sizing: border-box; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
    font-size: 9.8pt;
    line-height: 1.5;
    color: #1e293b;
    margin: 0;
    padding: 0;
  }
  h1 {
    font-size: 18pt;
    color: #0f172a;
    border-bottom: 2.5px solid #1d4ed8;
    padding-bottom: 8px;
    margin-top: 0;
    margin-bottom: 12px;
    line-height: 1.25;
  }
  h2 {
    font-size: 13pt;
    color: #0f172a;
    background: #f1f5f9;
    border-left: 4px solid #1d4ed8;
    padding: 6px 10px;
    margin-top: 20px;
    margin-bottom: 10px;
    break-after: avoid;
  }
  h3 {
    font-size: 11pt;
    color: #1e3a8a;
    margin-top: 14px;
    margin-bottom: 6px;
    break-after: avoid;
  }
  h4 {
    font-size: 10pt;
    color: #334155;
    margin-top: 10px;
    margin-bottom: 4px;
    break-after: avoid;
  }
  p { margin: 6px 0 8px 0; text-align: justify; }
  ul, ol { margin: 5px 0 9px 0; padding-left: 20px; }
  li { margin-bottom: 3.5px; }
  hr { border: none; border-top: 1px solid #cbd5e1; margin: 14px 0; }
  a { color: #1d4ed8; text-decoration: none; }
  code {
    font-family: "SFMono-Regular", Menlo, Monaco, Consolas, monospace;
    font-size: 8.6pt;
    background: #f1f5f9;
    padding: 1px 4px;
    border-radius: 3px;
    color: #0f172a;
  }
  pre {
    background: #0f172a;
    color: #e2e8f0;
    padding: 10px 12px;
    border-radius: 6px;
    font-size: 8.2pt;
    line-height: 1.4;
    overflow-x: hidden;
    white-space: pre-wrap;
    break-inside: avoid;
  }
  pre code {
    background: transparent;
    color: inherit;
    padding: 0;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    margin: 10px 0 14px 0;
    font-size: 8.4pt;
    line-height: 1.35;
  }
  thead { display: table-header-group; }
  tr { break-inside: avoid; }
  th {
    background: #1e293b;
    color: #ffffff;
    font-weight: 600;
    text-align: left;
    padding: 6px 7px;
    border: 1px solid #334155;
  }
  th .math-inline {
    color: #ffffff;
  }
  td {
    padding: 5px 7px;
    border: 1px solid #cbd5e1;
    vertical-align: top;
  }
  tbody tr:nth-child(even) { background: #f8fafc; }

  .diagram-card {
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    background: #ffffff;
    padding: 10px 12px;
    margin: 12px 0 14px 0;
    break-inside: avoid;
  }
  .diagram-title {
    font-size: 9.5pt;
    font-weight: 700;
    color: #0f172a;
    text-align: center;
    margin-bottom: 6px;
  }

  .math-block {
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-left: 3px solid #0284c7;
    border-radius: 4px;
    padding: 8px 12px;
    margin: 8px 0 10px 0;
    text-align: center;
    font-family: "Times New Roman", Georgia, serif;
    font-size: 10.2pt;
    color: #0f172a;
    break-inside: avoid;
  }
  .math-inline {
    font-family: "Times New Roman", Georgia, serif;
    font-size: 10pt;
    color: #0f172a;
  }
  .frac {
    display: inline-flex;
    flex-direction: column;
    vertical-align: middle;
    text-align: center;
    margin: 0 2px;
    font-size: 9pt;
  }
  .frac-num {
    border-bottom: 1px solid #0f172a;
    padding: 0 3px 1px 3px;
  }
  .frac-den {
    padding: 1px 3px 0 3px;
  }
  .ubrace {
    display: inline-flex;
    flex-direction: column;
    vertical-align: top;
    text-align: center;
    margin: 0 2px;
  }
  .ub-expr {
    border-bottom: 1.5px solid #475569;
    padding: 0 4px 2px 4px;
  }
  .ub-label {
    font-size: 7.5pt;
    color: #475569;
    font-family: -apple-system, Arial, sans-serif;
    padding-top: 2px;
  }
  .overline {
    text-decoration: overline;
  }
</style>
</head>
<body>
__BODY__
</body>
</html>
"""


def main() -> None:
    raw_md = MD_PATH.read_text(encoding="utf-8")
    processed_md = preprocess_markdown(raw_md)
    md = MarkdownIt("commonmark", {"html": True}).enable(["table", "strikethrough"])
    body_html = md.render(processed_md)
    full_html = HTML_TEMPLATE.replace("__BODY__", body_html)
    HTML_OUT.parent.mkdir(parents=True, exist_ok=True)
    HTML_OUT.write_text(full_html, encoding="utf-8")
    # Sanity check for leftover raw LaTeX tokens
    leftover = re.findall(r"\\[a-zA-Z]+", body_html)
    print(f"HTML written to {HTML_OUT} ({len(full_html):,} bytes)")
    print(f"Leftover backslash tokens: {sorted(set(leftover))}")


if __name__ == "__main__":
    main()
