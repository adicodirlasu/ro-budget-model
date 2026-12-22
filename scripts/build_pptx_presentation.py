#!/usr/bin/env python3
"""Build a native 14-slide 16:9 OOXML PowerPoint (.pptx) presentation using Python stdlib only."""

from __future__ import annotations

import json
import struct
import zipfile
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

PROJECT_DIR = Path(__file__).resolve().parent.parent
CHART_DIR = PROJECT_DIR / "outputs" / "build_cache" / "ppt_charts"
PPTX_OUT = PROJECT_DIR / "Prezentare_Model_Buget_Romania_2024_2031.pptx"

# 16:9 Widescreen in EMU (1 inch = 914400 EMU)
INCH = 914400
SLIDE_W = int(13.333333 * INCH)  # 12192000
SLIDE_H = int(7.5 * INCH)        # 6858000

NAVY = "0F172A"
BLUE = "0284C7"
TEAL = "0F766E"
RED = "B91C1C"
AMBER = "D97706"
SLATE_DARK = "1E293B"
SLATE_MED = "475569"
BORDER = "CBD5E1"
BG_LIGHT = "F8FAFC"
BG_BLUE = "EFF6FF"
BG_TEAL = "F0FDFA"
BG_RED = "FEF2F2"
WHITE = "FFFFFF"


def emu(inches: float) -> int:
    return int(round(inches * INCH))


def png_dimensions(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Invalid PNG file: {path}")
    return struct.unpack(">II", data[16:24])


class SlideBuilder:
    """Helper to compose native DrawingML shapes, text boxes, tables, and images for one slide."""

    def __init__(self, slide_num: int, bg_hex: str = WHITE) -> None:
        self.slide_num = slide_num
        self.bg_hex = bg_hex
        self.shapes: list[str] = []
        self.img_rels: list[tuple[str, str]] = []  # (rId, target_media_rel)
        self._next_id = 2
        self._next_rid = 2  # rId1 is reserved for slideLayout1.xml

    def _alloc_id(self) -> int:
        val = self._next_id
        self._next_id += 1
        return val

    def add_rect(
        self,
        x_in: float,
        y_in: float,
        w_in: float,
        h_in: float,
        fill_hex: str | None = None,
        line_hex: str | None = None,
        line_pt: float = 1.0,
        rounded: bool = False,
        paragraphs: list[dict[str, Any]] | None = None,
        anchor: str = "t",
        pad_lr_in: float = 0.12,
        pad_tb_in: float = 0.08,
    ) -> None:
        sid = self._alloc_id()
        prst = "roundRect" if rounded else "rect"
        fill_xml = (
            f'<a:solidFill><a:srgbClr val="{fill_hex}"/></a:solidFill>'
            if fill_hex
            else "<a:noFill/>"
        )
        if line_hex:
            line_xml = f'<a:ln w="{int(line_pt * 12700)}"><a:solidFill><a:srgbClr val="{line_hex}"/></a:solidFill></a:ln>'
        else:
            line_xml = "<a:ln><a:noFill/></a:ln>"

        av_xml = '<a:avLst><a:gd name="adj" fmla="val 6000"/></a:avLst>' if rounded else "<a:avLst/>"
        tx_xml = self._paragraphs_xml(paragraphs or [{"text": "", "size": 10}], anchor, pad_lr_in, pad_tb_in)

        self.shapes.append(
            f'<p:sp>'
            f'<p:nvSpPr><p:cNvPr id="{sid}" name="Shape_{sid}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr>'
            f'<a:xfrm><a:off x="{emu(x_in)}" y="{emu(y_in)}"/><a:ext cx="{emu(w_in)}" cy="{emu(h_in)}"/></a:xfrm>'
            f'<a:prstGeom prst="{prst}">{av_xml}</a:prstGeom>{fill_xml}{line_xml}'
            f'</p:spPr>'
            f'{tx_xml}'
            f'</p:sp>'
        )

    def _paragraphs_xml(
        self,
        paragraphs: list[dict[str, Any]],
        anchor: str,
        pad_lr_in: float,
        pad_tb_in: float,
    ) -> str:
        l_ins = emu(pad_lr_in)
        r_ins = emu(pad_lr_in)
        t_ins = emu(pad_tb_in)
        b_ins = emu(pad_tb_in)
        p_parts = []
        for p in paragraphs:
            algn = p.get("align", "l")
            spc_after = int(p.get("space_after", 4) * 100)
            pPr_inner = f'<a:spcAft><a:spcPts val="{spc_after}"/></a:spcAft>'
            if p.get("bullet"):
                pPr_inner += '<a:buChar char="•"/>'
                pPr_attr = f'algn="{algn}" marL="228600" indent="-171450"'
            else:
                pPr_attr = f'algn="{algn}"'

            runs = p.get("runs")
            if runs is None:
                runs = [
                    {
                        "text": p.get("text", ""),
                        "size": p.get("size", 11),
                        "bold": p.get("bold", False),
                        "italic": p.get("italic", False),
                        "color": p.get("color", SLATE_DARK),
                        "font": p.get("font", "Calibri"),
                    }
                ]
            r_xml = []
            for r in runs:
                sz = int(float(r.get("size", 11)) * 100)
                b_attr = ' b="1"' if r.get("bold", False) else ' b="0"'
                i_attr = ' i="1"' if r.get("italic", False) else ""
                col = r.get("color", p.get("color", SLATE_DARK))
                fnt = r.get("font", p.get("font", "Calibri"))
                txt = escape(str(r.get("text", "")))
                r_xml.append(
                    f'<a:r><a:rPr lang="ro-RO" sz="{sz}"{b_attr}{i_attr} dirty="0">'
                    f'<a:solidFill><a:srgbClr val="{col}"/></a:solidFill>'
                    f'<a:latin typeface="{fnt}"/></a:rPr><a:t>{txt}</a:t></a:r>'
                )
            p_parts.append(f'<a:p><a:pPr {pPr_attr}>{pPr_inner}</a:pPr>{"".join(r_xml)}</a:p>')

        return (
            f'<p:txBody>'
            f'<a:bodyPr wrap="square" rtlCol="0" anchor="{anchor}" lIns="{l_ins}" rIns="{r_ins}" tIns="{t_ins}" bIns="{b_ins}"/>'
            f'<a:lstStyle/>{"".join(p_parts)}</p:txBody>'
        )

    def add_kpi_card(
        self,
        x_in: float,
        y_in: float,
        w_in: float,
        h_in: float,
        title: str,
        value: str,
        subtitle: str,
        accent_hex: str = BLUE,
        fill_hex: str = BG_LIGHT,
    ) -> None:
        self.add_rect(x_in, y_in, w_in, h_in, fill_hex=fill_hex, line_hex=BORDER, line_pt=1.0, rounded=True)
        self.add_rect(x_in + 0.04, y_in + 0.04, w_in - 0.08, 0.07, fill_hex=accent_hex)
        self.add_rect(
            x_in + 0.06,
            y_in + 0.12,
            w_in - 0.12,
            h_in - 0.16,
            paragraphs=[
                {"text": title, "size": 9.5, "bold": True, "color": SLATE_MED, "space_after": 3},
                {"text": value, "size": 20, "bold": True, "color": accent_hex, "space_after": 3},
                {"text": subtitle, "size": 8.8, "color": SLATE_DARK, "space_after": 0},
            ],
            pad_lr_in=0.08,
            pad_tb_in=0.04,
        )

    def add_picture(
        self,
        x_in: float,
        y_in: float,
        max_w_in: float,
        max_h_in: float,
        png_path: Path,
        center: bool = True,
    ) -> None:
        w_px, h_px = png_dimensions(png_path)
        aspect = w_px / h_px
        if max_w_in / max_h_in > aspect:
            h_in = max_h_in
            w_in = h_in * aspect
        else:
            w_in = max_w_in
            h_in = w_in / aspect

        x_off = x_in + (max_w_in - w_in) / 2.0 if center else x_in
        y_off = y_in + (max_h_in - h_in) / 2.0 if center else y_in

        rid = f"rId{self._next_rid}"
        self._next_rid += 1
        self.img_rels.append((rid, f"../media/{png_path.name}"))
        pid = self._alloc_id()

        self.shapes.append(
            f'<p:pic>'
            f'<p:nvPicPr><p:cNvPr id="{pid}" name="{escape(png_path.name)}"/><p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>'
            f'<p:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
            f'<p:spPr><a:xfrm><a:off x="{emu(x_off)}" y="{emu(y_off)}"/><a:ext cx="{emu(w_in)}" cy="{emu(h_in)}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>'
            f'</p:pic>'
        )

    def add_table(
        self,
        x_in: float,
        y_in: float,
        w_in: float,
        h_in: float,
        headers: list[str],
        rows: list[list[str]],
        col_widths_in: list[float] | None = None,
        font_pt: float = 8.5,
        header_pt: float = 8.8,
        align_right_from: int = 1,
    ) -> None:
        n_cols = len(headers)
        n_rows = len(rows) + 1
        if col_widths_in is None:
            col_widths_in = [w_in / n_cols] * n_cols
        row_h = emu(h_in / n_rows)

        grid_cols = "".join(f'<a:gridCol w="{emu(cw)}"/>' for cw in col_widths_in)

        def _cell(txt: str, fill_hex: str, txt_hex: str, bold: bool, sz_pt: float, algn: str) -> str:
            sz = int(sz_pt * 100)
            b_attr = ' b="1"' if bold else ' b="0"'
            bdr = (
                f'<a:lnL w="6350"><a:solidFill><a:srgbClr val="{BORDER}"/></a:solidFill></a:lnL>'
                f'<a:lnR w="6350"><a:solidFill><a:srgbClr val="{BORDER}"/></a:solidFill></a:lnR>'
                f'<a:lnT w="6350"><a:solidFill><a:srgbClr val="{BORDER}"/></a:solidFill></a:lnT>'
                f'<a:lnB w="6350"><a:solidFill><a:srgbClr val="{BORDER}"/></a:solidFill></a:lnB>'
            )
            return (
                f'<a:tc><a:txBody><a:bodyPr/><a:lstStyle/>'
                f'<a:p><a:pPr algn="{algn}"/>'
                f'<a:r><a:rPr lang="ro-RO" sz="{sz}"{b_attr} dirty="0">'
                f'<a:solidFill><a:srgbClr val="{txt_hex}"/></a:solidFill>'
                f'<a:latin typeface="Calibri"/></a:rPr><a:t>{escape(str(txt))}</a:t></a:r>'
                f'</a:p></a:txBody>'
                f'<a:tcPr anchor="ctr" marL="54864" marR="54864" marT="27432" marB="27432">{bdr}'
                f'<a:solidFill><a:srgbClr val="{fill_hex}"/></a:solidFill></a:tcPr></a:tc>'
            )

        trs = []
        hdr_cells = "".join(
            _cell(h, NAVY, WHITE, True, header_pt, "r" if ci >= align_right_from else "l")
            for ci, h in enumerate(headers)
        )
        trs.append(f'<a:tr h="{row_h}">{hdr_cells}</a:tr>')

        for ri, row in enumerate(rows):
            bg = BG_LIGHT if ri % 2 == 1 else WHITE
            is_hi = any(tag in str(row[0]) for tag in ("S1_", "Sold ESA", "Datorie Brută EDP (%", "P(Datorie EDP 2031 > 70%"))
            if is_hi:
                bg = BG_TEAL
            rcells = "".join(
                _cell(
                    val,
                    bg,
                    SLATE_DARK,
                    is_hi or ci == 0,
                    font_pt,
                    "r" if ci >= align_right_from else "l",
                )
                for ci, val in enumerate(row)
            )
            trs.append(f'<a:tr h="{row_h}">{rcells}</a:tr>')

        tid = self._alloc_id()
        self.shapes.append(
            f'<p:graphicFrame>'
            f'<p:nvGraphicFramePr><p:cNvPr id="{tid}" name="Table_{tid}"/><p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr>'
            f'<p:xfrm><a:off x="{emu(x_in)}" y="{emu(y_in)}"/><a:ext cx="{emu(w_in)}" cy="{emu(h_in)}"/></p:xfrm>'
            f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table">'
            f'<a:tbl><a:tblPr firstRow="1" bandRow="1"/><a:tblGrid>{grid_cols}</a:tblGrid>{"".join(trs)}</a:tbl>'
            f'</a:graphicData></a:graphic></p:graphicFrame>'
        )

    def add_chrome(self, title: str, subtitle: str, total_slides: int = 14) -> None:
        self.add_rect(0.0, 0.0, 13.333, 0.08, fill_hex=BLUE)
        self.add_rect(
            0.55,
            0.16,
            11.2,
            0.66,
            paragraphs=[
                {"text": title, "size": 21, "bold": True, "color": NAVY, "space_after": 1},
                {"text": subtitle, "size": 10.5, "color": SLATE_MED, "space_after": 0},
            ],
            pad_lr_in=0.0,
            pad_tb_in=0.02,
        )
        self.add_rect(0.55, 0.85, 12.23, 0.02, fill_hex=BORDER)
        self.add_rect(
            0.55,
            7.14,
            9.5,
            0.28,
            paragraphs=[{"text": "Model Integrat Forecast BGC & DSA România (2024–2031) • Antigravity Quantitative Fiscal Engine", "size": 8.5, "color": SLATE_MED}],
            pad_lr_in=0.0,
            pad_tb_in=0.0,
        )
        self.add_rect(
            11.8,
            7.12,
            0.98,
            0.28,
            fill_hex=NAVY,
            rounded=True,
            paragraphs=[{"text": f"{self.slide_num} / {total_slides}", "size": 8.8, "bold": True, "color": WHITE, "align": "ctr", "space_after": 0}],
            anchor="ctr",
            pad_lr_in=0.02,
            pad_tb_in=0.02,
        )

    def to_xml(self) -> str:
        bg_xml = f'<p:bg><p:bgPr><a:solidFill><a:srgbClr val="{self.bg_hex}"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>'
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            f'<p:cSld>{bg_xml}<p:spTree>'
            '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
            '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
            f'{"".join(self.shapes)}'
            '</p:spTree></p:cSld>'
            '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>'
            '</p:sld>'
        )

    def to_rels_xml(self) -> str:
        rels = [
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        ]
        for rid, target in self.img_rels:
            rels.append(
                f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="{escape(target)}"/>'
            )
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f'{"".join(rels)}</Relationships>'
        )


def build_slides() -> list[SlideBuilder]:
    slides: list[SlideBuilder] = []

    # --- SLIDE 1: TITLE HERO ---
    s1 = SlideBuilder(1, bg_hex=NAVY)
    s1.add_rect(0.0, 0.0, 13.333, 0.14, fill_hex=BLUE)
    s1.add_rect(
        0.8,
        0.85,
        4.2,
        0.36,
        fill_hex="1E3A8A",
        rounded=True,
        paragraphs=[{"text": "RESEARCH PAPER & EXECUTIVE BRIEF • DECEMBRIE 2026", "size": 9.5, "bold": True, "color": "93C5FD", "align": "ctr", "space_after": 0}],
        anchor="ctr",
    )
    s1.add_rect(
        0.8,
        1.45,
        11.7,
        2.15,
        paragraphs=[
            {"text": "Modelul Integrat de Forecast Bugetar, Finanțare a Deficitului și Sustenabilitate a Datoriei Publice în România (2024–2031)", "size": 30, "bold": True, "color": WHITE, "space_after": 12},
            {"text": "Cadru structurat în punct fix Cash–ESA 2010–GFN–DSA, calibrare econometrică HC1, regula cheltuielilor nete PBSNTM și analiză stochastică Monte Carlo (Cholesky 5-factori)", "size": 14, "color": "CBD5E1", "space_after": 0},
        ],
        pad_lr_in=0.0,
    )
    pills = [
        ("Arhitectură Modulară", "8 Module", "Cuplare BGC ↔ GFN ↔ DSA ↔ Macro"),
        ("Bază Empirică", "54+ Serii", "MF, Eurostat, CNSP, BNR, ASF, CNPP"),
        ("Specificație Formală", "16 Ecuații", "Elasticități HC1 & Spread R²=0.845"),
        ("Evaluare Stochastică", "2 × 500 MC", "Cholesky 61Q & Audit 6/6 Suite PASS"),
    ]
    for idx, (t, v, sub) in enumerate(pills):
        px = 0.8 + idx * 3.0
        s1.add_rect(px, 4.35, 2.75, 1.55, fill_hex="1E293B", line_hex=BLUE, line_pt=1.2, rounded=True)
        s1.add_rect(
            px + 0.12,
            4.48,
            2.5,
            1.3,
            paragraphs=[
                {"text": t, "size": 9.5, "bold": True, "color": "93C5FD", "space_after": 4},
                {"text": v, "size": 22, "bold": True, "color": WHITE, "space_after": 4},
                {"text": sub, "size": 9.0, "color": "CBD5E1", "space_after": 0},
            ],
            pad_lr_in=0.02,
            pad_tb_in=0.02,
        )
    footer_text = "Platformă: Antigravity Quantitative Fiscal Engine  |  JEL: H68, H63, E62, C53, F34  |  Reconciliere exactă 2024–2025 și 2026-01..2026-10"
    hist_path = PROJECT_DIR / "outputs" / "monthly_updates" / "history.json"
    if hist_path.exists():
        try:
            entries = json.loads(hist_path.read_text(encoding="utf-8")).get("entries", [])
            if entries:
                latest = entries[-1]
                footer_text = f"{footer_text}  |  Actualizat: {latest.get('run_date', latest.get('month_key', ''))}"
        except Exception:
            pass
    s1.add_rect(
        0.8,
        6.55,
        11.7,
        0.45,
        paragraphs=[{"text": footer_text, "size": 10.5, "color": "94A3B8"}],
        pad_lr_in=0.0,
    )
    slides.append(s1)

    # --- SLIDE 2: CONTEXT & PARADOX ---
    s2 = SlideBuilder(2)
    s2.add_chrome("1. Context Macro-Fiscal și Paradoxul Regulii PBSNTM", "De ce corecția primară din 2025–2026 nu garantează stabilizarea datoriei pe termen mediu")
    s2.add_rect(
        0.55,
        1.05,
        7.35,
        5.8,
        fill_hex=BG_LIGHT,
        line_hex=BORDER,
        rounded=True,
        paragraphs=[
            {"text": "Provocările structurale ale tranziției bugetare 2024–2031", "size": 13, "bold": True, "color": NAVY, "space_after": 10},
            {"text": "Ajustare inițială semnificativă, dar insuficientă structural: Deficitul ESA scade de la -9.15% PIB (2024) și -7.76% (2025) la -6.11% PIB (2026) prin pachetele OUG 156/2024 și Legea 141/2025 (TVA 21%, dividende 16%, înghețare VPR/salarii), însă se plafonează la -4.22% PIB în 2031 sub politici curente.", "size": 10.5, "bullet": True, "space_after": 10},
            {"text": "Paradoxul Regulii Nete PBSNTM (Reg. UE 2024/1263): România respectă plafoanele de cheltuieli primare nete (+2.9%..+4.1% vs plafon 3.8%..4.6%), dar dobânzile (excluse din regulă) urcă spre 3.94% PIB (110.1 mld. RON) în 2031.", "size": 10.5, "bullet": True, "space_after": 10},
            {"text": "Asimetria Fondurilor UE și Planul SAFE: Granturile PNRR/Coeziune sunt neutre pe deficit în cota rambursată, în timp ce împrumuturile PNRR și SAFE majorează deficitul 1:1 (vârf impact net UE de -2.20% PIB în 2026).", "size": 10.5, "bullet": True, "space_after": 10},
            {"text": "Presiune GFN, risc FX și Nexus Bănci–Suveran: GFN = 11.2–12.4% PIB/an, datorie în valută ~55% și dețineri bancare ex-Pilon II la 27.70% din active (T3 2026).", "size": 10.5, "bullet": True, "space_after": 0},
        ],
    )
    s2.add_kpi_card(8.15, 1.05, 2.25, 2.75, "Sold ESA 2031 (Baseline)", "-4.22%", "Ecart de +1.42 pp PIB față de ținta PBSNTM (-2.80% PIB)", RED, BG_RED)
    s2.add_kpi_card(10.55, 1.05, 2.25, 2.75, "Datorie EDP 2031", "68.60%", "1,915.6 mld. RON; diferențial r - g pozitiv (+1.30 pp)", AMBER, BG_LIGHT)
    s2.add_kpi_card(8.15, 4.10, 2.25, 2.75, "Dobânzi Endogene 2031", "110.1 mld.", "3.94% PIB (+17.1 mld. peste proiecția exogenă Faza 3)", NAVY, BG_BLUE)
    s2.add_kpi_card(10.55, 4.10, 2.25, 2.75, "Risc MC Datorie > 70%", "43.2%", "În Baseline; scade la 22.2% sub Consolidare Mixtă S1", TEAL, BG_TEAL)
    slides.append(s2)

    # --- SLIDE 3: LITERATURE REVIEW ---
    s3 = SlideBuilder(3)
    s3.add_chrome("2. Revizuirea Literaturii de Specialitate", "Fundamente teoretice, econometrice și instituționale integrate în modelul BGC–DSA")
    lit_cards = [
        (0.55, 1.05, 5.95, 1.85, BLUE, "1. Sustenabilitatea Datoriei și Dinamica r – g", "Blanchard (1990, 2019); Bohn (1998); EC DSM (2024, 2025); IMF MAC SRDSF (2021, 2022)", "Constrângerea intertemporală și funcția de reacție primară. Când r depășește g (economii emergente cu prime de risc ridicate), efectul Snowball necesită surplus primar stabilizator."),
        (6.80, 1.05, 5.98, 1.85, TEAL, "2. Elasticități Fiscale, CAB și Guvernanța UE 2024", "Girouard & André (2005); Mourre et al. (2014, 2019); Regulamentul (UE) 2024/1263", "Elasticități ajustate proporțional la baze macro; semi-elasticitate oficială Mourre (ε_RO = 0.36); noua regulă a cheltuielilor primare nete minus DRM și Cont de Control (0.3% / 0.6%)."),
        (0.55, 3.08, 5.95, 1.85, RED, "3. Spread Suveran Endogen și Nexus Bănci–Suveran", "Afonso et al. (2015); Dell'Erba et al. (2013); Acharya et al. (2014); Gennaioli et al. (2014)", "Transmisia neliniară a datoriei, deficitului și riscului global CEE asupra spread-urilor ASW/CDS; bucla diabolică prin expunerea suverană a băncilor comerciale."),
        (6.80, 3.08, 5.98, 1.85, AMBER, "4. Multiplicatori Fiscali și Mix de Consolidare", "Blanchard & Leigh (2013); Ilzetzki, Mendoza & Végh (2013); Alesina et al. (2019)", "Multiplicatori dependenți de compoziție: Capex/UE (0.85) > Cheltuieli curente (0.50) > Taxe (-0.35), explicând efectul pervers al tăierii investițiilor UE asupra datoriei."),
        (0.55, 5.10, 12.23, 1.75, NAVY, "5. DSA Stochastic (Fan-Charts) și Literatură Specifică României", "Celasun, Debrun & Ostry (2006); Consiliul Fiscal (2024–2026); BNR Stabilitate Financiară; Altar et al. (2010); Dumitru & Stanca", "Metoda Cholesky pe matricea de covarianță a șocurilor pentru fan-chart-uri stochastice; integrarea evaluărilor Consiliului Fiscal (PBSNTM, impact L141/2025 ~1.2 pp PIB), BNR (Nexus) și DG TAXUD (VAT Gap ~30%)."),
    ]
    for cx, cy, cw, ch, acc, ttl, cit, desc in lit_cards:
        s3.add_rect(cx, cy, cw, ch, fill_hex=BG_LIGHT, line_hex=BORDER, rounded=True)
        s3.add_rect(cx, cy, 0.09, ch, fill_hex=acc)
        s3.add_rect(
            cx + 0.16,
            cy + 0.06,
            cw - 0.24,
            ch - 0.10,
            paragraphs=[
                {"text": ttl, "size": 11.5, "bold": True, "color": NAVY, "space_after": 2},
                {"text": cit, "size": 9.0, "bold": True, "italic": True, "color": acc, "space_after": 4},
                {"text": desc, "size": 9.3, "color": SLATE_DARK, "space_after": 0},
            ],
            pad_lr_in=0.04,
            pad_tb_in=0.02,
        )
    slides.append(s3)

    # --- SLIDE 4: ARCHITECTURE DIAGRAM ---
    s4 = SlideBuilder(4)
    s4.add_chrome("3. Soluția Propusă: Arhitectura Cuplată în Punct Fix (8 Module)", "Rezolvare simultană BGC Cash ↔ ESA/PBSNTM ↔ Finanțare/Spread ↔ Datorie EDP ↔ Feedback Macro")
    s4.add_picture(0.55, 0.98, 12.23, 4.75, CHART_DIR / "chart_arch.png")
    s4.add_rect(
        0.55,
        5.82,
        12.23,
        1.15,
        fill_hex=BG_BLUE,
        line_hex=BLUE,
        rounded=True,
        paragraphs=[
            {"text": "Mecanismul de convergență în punct fix (integrated_solver.py):", "size": 10.5, "bold": True, "color": NAVY, "space_after": 3},
            {"text": "Iterațiile relaxate (ω = 0.65 determinist; ω = 0.85 cu warm-start în Monte Carlo) actualizează simultan dobânzile endogene, spread-urile suverane, reevaluarea valutară și PIB-ul prin multiplicatori până la toleranța max_diff < 1e-3 mil. RON (~21 iterații în Baseline, rată de convergență 100%).", "size": 9.8, "color": SLATE_DARK, "space_after": 0},
        ],
    )
    slides.append(s4)

    # --- SLIDE 5: DATA & ACCOUNTING AUDIT ---
    s5 = SlideBuilder(5)
    s5.add_chrome("4. Baza de Date, Surse Oficiale și Audit Contabil (2006–2026)", "54+ fișiere standardizate și reconciliate la eroare zero în data/processed/")
    s5.add_table(
        0.55,
        1.05,
        12.23,
        4.35,
        ["Domeniu Date", "Surse Oficiale Ingestate", "Frecvență / Fereastră", "Rol & Verificare în Model"],
        [
            ["Execuție BGC Cash & Detalii UE", "MF Execuții BGC, Detalii BGC (proprietate, FEN, PNRR grant/împrumut, SAFE)", "Lunar (2006-01..2026-10), Anual (2006–2025)", "Reconciliere 100% exactă (eroare = 0.000 RON) pe 11 venituri și 12 cheltuieli + profil sezonier 2026–2027"],
            ["Conturi Naționale & EDP / AMECO", "Eurostat EDP (Table 2A/3B), S.13 trimestrial, COFOG, AMECO (output gap, CAB)", "Anual (1995–2025), Trim. (2024–2026Q2)", "Ancore 2024–2025 ESA B.9 (-161.7 / -149.7 mld.), D.41 (42.6 / 54.3 mld.), Datorie EDP (1,137.59 mld.)"],
            ["Prognoză Macro, Reguli & VAT Gap", "CNSP (oct. 2026), CE (PBSNTM 2025-01, EDP revizuit 2025-07), DG TAXUD VAT Gap", "Anual (2024–2031)", "Scenariu macro 2024–2029, plafoane cheltuieli nete (+2.6%..+4.6%), inventar DRM și VAT Gap (29.5%–30.0%)"],
            ["Piețe, Serviciul Datoriei & Nexus", "MFP Serviciul Datoriei (aug. 2026), BNR (IFM & deținători), ASF Pilon II, Retail, Eurobond", "Zilnic / Lunar / Trim. (2006–2026-12)", "Runoff datorie existentă 2026–2031, curbe RON/EUR/USD, ASW/CDS, Nexus bănci (27.70%) & Pilon II (63.64%)"],
            ["Demografie, Pensii & Piața Muncii", "INS Cohorte (2022–2045), CNPP (pensii lunare), MF posturi sector public, BASS", "Lunar / Anual (2010–2045)", "Dinamică 65+, VPR = 81 RON, recalculare 2024–2025 și contracția posturilor bugetare în 2026 (-2.10%)"],
        ],
        col_widths_in=[2.35, 3.85, 2.05, 3.98],
        font_pt=8.8,
        header_pt=9.2,
        align_right_from=99,
    )
    s5.add_rect(
        0.55,
        5.62,
        12.23,
        1.25,
        fill_hex=BG_TEAL,
        line_hex=TEAL,
        rounded=True,
        paragraphs=[
            {"text": "Reconciliere istorică și aliniere nowcast 2026 fără reziduu neexplicat:", "size": 10.5, "bold": True, "color": TEAL, "space_after": 4},
            {"text": "1) 2024–2025 Cash & ESA: deviații = 0.000 mil. RON față de rapoartele MF și notificările EDP.  2) Backtest 1-step-ahead (2024→2025): erori de +1.52% venituri (+0.52 pp PIB), +0.10% cheltuieli (+0.04 pp PIB) și +0.48 pp PIB la sold.  3) Execuția 2026: primele 10 luni blocate exact, convergență la -1.00% venituri și -0.28% dobânzi față de nowcast-ul sezonier 10L.", "size": 9.5, "color": SLATE_DARK, "space_after": 0},
        ],
    )
    slides.append(s5)

    # --- SLIDE 6: EQUATIONS I ---
    s6 = SlideBuilder(6)
    s6.add_chrome("5. Specificația Matematică (I) — BGC Cash, Fonduri UE, ESA & PBSNTM", "Ecuațiile (1)–(10): Baze macro, reguli bugetare, asimetria fondurilor UE și puntea europeană")
    eqs_left = [
        ("Venituri Cash & Reforme Fiscale (Eq. 1–3)", BLUE, [
            {"text": "(1)  TVA_t = TVA_{t-1} · [1 + 0.974·(0.75·g_C + 0.25·g_FBCF)] · (τ_t / τ_{t-1}) · ((1 − Gap_t)/(1 − Gap_{t-1}))", "size": 9.3, "bold": True, "color": NAVY, "space_after": 4},
            {"text": "(2)  CIT_t = CIT_{t-1} · [1 + 1.25·(0.878·g_PIB,t + 0.122·g_PIB,t-1)] · (τ_CIT,t / τ_CIT,t-1) · (1 + δ_IMCA,t)", "size": 9.3, "bold": True, "color": NAVY, "space_after": 4},
            {"text": "(3)  VENITURI_t = ∑ Taxe(6) + CONTR_t + NEFISC_t + UE_GR_REV_t + CAP_DON_t  (reziduu = 0)", "size": 9.3, "color": SLATE_DARK, "space_after": 0},
        ]),
        ("Cheltuieli Cash & Comutator Pensii (Eq. 4–5)", AMBER, [
            {"text": "(4)  PERSONAL_t = PERSONAL_{t-1}·(1+g_posturi)·(1+g_sal_pub) ;   BUNURI_t = BUNURI_{t-1}·(1+π_t)·(1+g_vol)", "size": 9.3, "bold": True, "color": NAVY, "space_after": 4},
            {"text": "(5)  ASIST_SOC_t = PENSII_{t-1}·(1+g_VPR^(mode))·(1+0.5·g_POP65+)·(1+δ_carry) + ALTE_SOC_t", "size": 9.3, "bold": True, "color": NAVY, "space_after": 2},
            {"text": "     Comutator: statutory_l360 (π_{t-2} + 0.5·max(0, w_real,t-2)) vs. capped_pbsntm (VPR=81 în 2025–26)", "size": 8.8, "italic": True, "color": SLATE_MED, "space_after": 0},
        ]),
    ]
    eqs_right = [
        ("Fonduri UE & Balanță BGC (Eq. 6–7)", TEAL, [
            {"text": "(6)  ΔSOLD_UE,t = (UE_COH_REV_t + PNRR_GR_REV_t) − (UE_FEN_EXP_t + PNRR_GR_EXP_t + PNRR_LN_t + SAFE_LN_t)", "size": 9.1, "bold": True, "color": NAVY, "space_after": 3},
            {"text": "     Granturile rambursate sunt neutre; cofinanțarea și împrumuturile PNRR/SAFE au impact 1:1 asupra deficitului.", "size": 8.8, "italic": True, "color": SLATE_MED, "space_after": 4},
            {"text": "(7)  SOLD_t = VENITURI_t − CHELTUIELI_t ;   SOLD_PRIMAR_t = SOLD_t + DOBANZI_t", "size": 9.3, "color": SLATE_DARK, "space_after": 0},
        ]),
        ("Punte Cash–ESA & Regula PBSNTM (Eq. 8–10)", NAVY, [
            {"text": "(8)  ESA_B9_t = SOLD_t − (ESA_D41_t − DOBANZI_t) + ADJ_SAFE_t + ADJ_PAY_t ;   CAB_t = ESA_B9/PIB − 0.36·OG_t", "size": 9.1, "bold": True, "color": NAVY, "space_after": 4},
            {"text": "(9)  NET_PRIM_PRE_t = ESA_TE_t − ESA_D41_t − EU_FUNDED_t − NAT_COFIN_t − CYC_UNEMP_t − ONEOFF_t", "size": 9.1, "bold": True, "color": NAVY, "space_after": 4},
            {"text": "(10) g_NET,t(%) = [(NET_PRIM_PRE_t − NET_PRIM_PRE_{t-1} − DRM_t) / NET_PRIM_PRE_{t-1}]·100 ≤ Plafon_EDP,t", "size": 9.1, "bold": True, "color": RED, "space_after": 0},
        ]),
    ]
    for col_x, col_cards in [(0.55, eqs_left), (6.78, eqs_right)]:
        cy = 1.05
        for ttl, acc, pars in col_cards:
            ch = 2.75
            s6.add_rect(col_x, cy, 5.98, ch, fill_hex=BG_LIGHT, line_hex=BORDER, rounded=True)
            s6.add_rect(col_x, cy, 0.08, ch, fill_hex=acc)
            all_p = [{"text": ttl, "size": 11.5, "bold": True, "color": acc, "space_after": 8}] + pars
            s6.add_rect(col_x + 0.14, cy + 0.08, 5.76, ch - 0.14, paragraphs=all_p, pad_lr_in=0.04, pad_tb_in=0.02)
            cy += 3.00
    slides.append(s6)

    # --- SLIDE 7: EQUATIONS II ---
    s7 = SlideBuilder(7)
    s7.add_chrome("5. Specificația Matematică (II) — Finanțare, Spread Endogen, Snowball & MC", "Ecuațiile (11)–(16): GFN, costul marginal al datoriei, dinamica Maastricht și generatorul Cholesky")
    cards_s7 = [
        (0.55, 1.05, 6.0, 2.75, RED, "Finanțare GFN, Spread & Dobânzi (Eq. 11–13)", [
            {"text": "(11) GFN_t = (−SOLD_t) + REDEMP_exist,t(e_t) + ∑ MAT_COHORT_{s→t}(e_t) + ΔBUFFER_t = ∑_{k=1..5} ISS_{k,t}", "size": 9.1, "bold": True, "color": NAVY, "space_after": 5},
            {"text": "(12) ASW_10Y,EUR,t = −70.77 + 1.162·CDS_CEE,t + 2.958·d_t + 11.498·|b_ESA,t| + 6.550·π_t + u_sp,t", "size": 9.1, "bold": True, "color": RED, "space_after": 5},
            {"text": "(13) DOBANZI_endog,t = INT_exist,t(e_t) + ∑_{s<t} STOC_{s→t}(e_t)·r_{k,s} + ∑ ISS_{k,t}·r_{k,t}·w_intra", "size": 9.1, "bold": True, "color": NAVY, "space_after": 2},
            {"text": "     5 canale: Concesional UE (15Y), Retail (3Y), T-Bills (1Y), Titluri RON (5Y), Eurobond EUR/USD (9Y); w_intra = 0.45.", "size": 8.7, "italic": True, "color": SLATE_MED, "space_after": 0},
        ]),
        (6.78, 1.05, 6.0, 2.75, NAVY, "Datorie EDP & Descompunere Snowball (Eq. 14–15)", [
            {"text": "(14) D_t = D_RON,t + D_EUR,t + D_USD,t = D_{t-1} + (−SOLD_t + ΔBUFFER_t) + FX_REVAL_t", "size": 9.2, "bold": True, "color": NAVY, "space_after": 4},
            {"text": "     FX_REVAL_t = (D_EUR,t-1 + D_USD,t-1)·(e_t/e_{t-1} − 1)  (~55% pondere datorie expusă la curs)", "size": 8.8, "italic": True, "color": SLATE_MED, "space_after": 5},
            {"text": "(15) d_t − d_{t-1} = −pb_ESA,t + [(r_eff,t − g_nom,t)/(1 + g_nom,t)]·d_{t-1} + fx_t + sfa_t", "size": 9.2, "bold": True, "color": BLUE, "space_after": 2},
            {"text": "     Identitate exactă verificată pe toate scenariile la precizie numerică < 1.6 × 10⁻¹⁴ pp PIB.", "size": 8.7, "italic": True, "color": SLATE_MED, "space_after": 0},
        ]),
        (0.55, 4.05, 12.23, 2.78, TEAL, "Bucla Macro-Fiscală și Simularea Stochastică Cholesky (Eq. 16)", [
            {"text": "(16a) Feedback Macro:  Δg_real,t = ∑_{j∈{cap,cur,tax}} (μ_{j,0}·Δimp_{j,t} + μ_{j,1}·Δimp_{j,t-1}) ,   OG_t = OG_{t-1} + (g_real,t − g_pot,t)", "size": 9.8, "bold": True, "color": NAVY, "space_after": 4},
            {"text": "        Multiplicatori calibrați: Capex / Fonduri UE (0.85 t / 0.25 t+1), Cheltuieli Curente (0.50 t / 0.15 t+1), Taxe Discreționare (-0.35 t / -0.10 t+1) + ajustări Phillips (0.20) & Okun (-0.30).", "size": 9.2, "color": SLATE_DARK, "space_after": 8},
            {"text": "(16b) Generator Monte Carlo:  u_t^(i) = 0.30·u_{t-1}^(i) + √(1 − 0.30²) · (L · z_t^(i) ⊙ σ_anual) ,   L·L' = R_{5×5}", "size": 9.8, "bold": True, "color": TEAL, "space_after": 4},
            {"text": "        Unde L este factorul Cholesky (61 trimestre 2011Q2–2026Q2, eroare 1.78e-15) pe [PIB real, IPC, EUR/RON, RO 10Y RON, RO CDS 5Y], σ = [1.85 pp, 1.65 pp, 2.30%, 0.65 pp, 60 bps].", "size": 9.2, "color": SLATE_DARK, "space_after": 0},
        ]),
    ]
    for cx, cy, cw, ch, acc, ttl, pars in cards_s7:
        s7.add_rect(cx, cy, cw, ch, fill_hex=BG_LIGHT, line_hex=BORDER, rounded=True)
        s7.add_rect(cx, cy, 0.08, ch, fill_hex=acc)
        all_p = [{"text": ttl, "size": 11.5, "bold": True, "color": acc, "space_after": 8}] + pars
        s7.add_rect(cx + 0.14, cy + 0.08, cw - 0.22, ch - 0.14, paragraphs=all_p, pad_lr_in=0.04, pad_tb_in=0.02)
    slides.append(s7)

    # --- SLIDE 8: ECONOMETRIC CALIBRATION & TESTS ---
    s8 = SlideBuilder(8)
    s8.add_chrome("6. Calibrare Econometrică (HC1) și Teste de Validare", "Elasticități fiscale, ecuații de spread (R² = 0.85–0.88), validare 2024→2025 și audit 6/6 suite")
    s8.add_table(
        0.55,
        1.05,
        6.85,
        3.15,
        ["Linie Bugetară (2010–2025)", "β (HC1)", "SE (HC1)", "t-stat", "R²", "Model"],
        [
            ["TVA (ajustat cotă + comp.)", "0.974", "0.304", "3.21", "0.632", "0.974"],
            ["Contribuții sociale (brut)", "0.885", "0.115", "7.71", "0.705", "0.900"],
            ["Impozit pe venit (adj. cotă)", "0.527", "0.255", "2.07", "0.540", "0.950"],
            ["Impozit profit (lag t / t-1)", "1.365", "0.555", "2.46", "0.472", "1.250"],
            ["Accize (volum real + IPC)", "0.244", "0.272", "0.90", "0.479", "0.450"],
        ],
        col_widths_in=[2.65, 0.85, 0.85, 0.80, 0.80, 0.90],
        font_pt=8.8,
        header_pt=9.0,
    )
    s8.add_table(
        0.55,
        4.42,
        6.85,
        2.45,
        ["Ecuație Spread Trimestrială", "Peer CDS", "Datorie %", "Deficit %", "IPC YoY", "R² / RMSE"],
        [
            ["ASW 10Y EUR (2014Q2–25Q4, N=43)", "+1.162***", "+2.958*", "+11.498**", "+6.550***", "0.845 / 32.8 bps"],
            ["CDS 5Y USD (2012Q1–25Q4, N=56)", "+1.231***", "+2.155***", "+6.590***", "—", "0.882 / 25.2 bps"],
        ],
        col_widths_in=[2.50, 0.85, 0.85, 0.85, 0.72, 1.08],
        font_pt=8.4,
        header_pt=8.6,
    )
    s8.add_rect(
        7.65,
        1.05,
        5.13,
        2.85,
        fill_hex=BG_BLUE,
        line_hex=BLUE,
        rounded=True,
        paragraphs=[
            {"text": "Validare In-Sample (2024 → 2025) & 2026 10L", "size": 11.5, "bold": True, "color": NAVY, "space_after": 6},
            {"text": "Backtest 1-step-ahead 2025: Venituri +1.52% (+0.52 pp PIB), Cheltuieli +0.10% (+0.04 pp PIB), Sold +0.48 pp PIB.", "size": 9.3, "bullet": True, "space_after": 5},
            {"text": "Precizie pe linii majore 2025: Profit -0.44%, Venit +0.45%, Contribuții +0.08%, Personal 0.00%, Asistență soc. +0.31%.", "size": 9.3, "bullet": True, "space_after": 5},
            {"text": "Cross-check 2026 vs Nowcast 10L: Venituri -1.00%, Cheltuieli -1.14%, Dobânzi endogene -0.28% (65.65 vs 65.84 mld.).", "size": 9.3, "bullet": True, "space_after": 0},
        ],
    )
    s8.add_rect(
        7.65,
        4.10,
        5.13,
        2.77,
        fill_hex=BG_TEAL,
        line_hex=TEAL,
        rounded=True,
        paragraphs=[
            {"text": "Audit Automat Software & Contabil (6/6 Suite PASS)", "size": 11.5, "bold": True, "color": TEAL, "space_after": 6},
            {"text": "Phase 1 & 1b: Audit complet ETL (54+ fișiere), cohorte demografice, punți EDP.", "size": 9.2, "bullet": True, "space_after": 4},
            {"text": "Phase 2: Reconstrucție Cholesky (< 1.8e-15), regresie HC1, profile sezoniere.", "size": 9.2, "bullet": True, "space_after": 4},
            {"text": "Phase 3 (6/6): Zero reziduu BGC, grant neutru vs împrumut 1:1, reconciliere 24 luni.", "size": 9.2, "bullet": True, "space_after": 4},
            {"text": "Phase 4 & 5 (10/10): Punct fix, identitate GFN/Snowball (<1e-13), 500/500 MC.", "size": 9.2, "bullet": True, "space_after": 0},
        ],
    )
    slides.append(s8)

    # --- SLIDE 9: COUPLED BASELINE 2024-2031 ---
    s9 = SlideBuilder(9)
    s9.add_chrome("7. Rezultate Baseline Cuplate (2024–2031)", "Traiectoria de referință cu politici curente (capped_pbsntm) și dobânzi endogene")
    s9.add_table(
        0.55,
        1.02,
        12.23,
        4.70,
        ["Indicator", "2024 (R)", "2025 (R)", "2026 (P)", "2027 (P)", "2028 (P)", "2029 (P)", "2030 (P)", "2031 (P)"],
        [
            ["PIB Nominal (mld. RON)", "1,767.5", "1,929.9", "2,086.3", "2,227.0", "2,375.0", "2,517.5", "2,657.8", "2,792.3"],
            ["Creștere PIB real (%)", "+1.10", "+0.80", "-0.40", "+1.70", "+2.40", "+2.10", "+2.30", "+2.20"],
            ["Venituri / Cheltuieli Cash (% PIB)", "32.5 / 41.2", "34.3 / 41.9", "34.8 / 40.6", "33.3 / 38.4", "32.5 / 37.4", "32.3 / 36.7", "31.8 / 35.9", "31.4 / 35.3"],
            ["Sold Cash BGC (% PIB)", "-8.64", "-7.57", "-5.77", "-5.10", "-4.83", "-4.46", "-4.16", "-3.88"],
            ["Sold ESA 2010 B.9 (% PIB)", "-9.15", "-7.76", "-6.11", "-5.49", "-5.24", "-4.84", "-4.52", "-4.22"],
            ["Sold Structural CAB (% PIB)", "-8.67", "-7.24", "-4.59", "-3.72", "-3.54", "-3.15", "-2.93", "-2.70"],
            ["Dobânzi Cash Endogene (mld. RON)", "36.28", "50.50", "65.65", "73.44", "83.73", "92.01", "101.58", "110.13"],
            ["Creștere Chelt. Nete / Plafon EDP", "14.3 / 14.3", "1.32 / 2.8", "-2.51 / 2.6", "3.34 / 4.6", "4.12 / 4.4", "3.50 / 4.2", "3.08 / 4.0", "2.91 / 3.8"],
            ["GFN Total (mld. RON / % PIB)", "—", "—", "259.5 (12.4)", "249.1 (11.2)", "271.2 (11.4)", "284.4 (11.3)", "297.4 (11.2)", "322.1 (11.5)"],
            ["Datorie Brută EDP (% PIB)", "54.59", "58.94", "60.81", "63.11", "64.77", "66.29", "67.49", "68.60"],
            ["Diferențial r - g (pp) / Snowball", "—", "-3.56 / -1.78", "-2.11 / -1.15", "-0.74 / -0.42", "-0.47 / -0.28", "+0.20 / +0.12", "+0.73 / +0.46", "+1.30 / +0.83"],
        ],
        col_widths_in=[3.19, 1.13, 1.13, 1.13, 1.13, 1.13, 1.13, 1.13, 1.13],
        font_pt=8.4,
        header_pt=8.8,
    )
    s9.add_rect(
        0.55,
        5.88,
        12.23,
        1.05,
        fill_hex=BG_RED,
        line_hex=RED,
        rounded=True,
        paragraphs=[
            {"text": "Concluzia cheie a Baseline-ului Cuplat: Deși cheltuielile nete primare respectă anual plafoanele EDP (deviație cumulată -2.80% PIB), creșterea endogenă a dobânzilor la 110.1 mld. RON (3.94% PIB) și inversarea r - g (+1.30 pp în 2031) urcă datoria spre 68.60% PIB și mențin deficitul ESA la -4.22% PIB (+1.42 pp peste ținta de -2.80% PIB).", "size": 10.0, "bold": True, "color": NAVY, "space_after": 0},
        ],
    )
    slides.append(s9)

    # --- SLIDE 10: GFN & FINANCING ---
    s10 = SlideBuilder(10)
    s10.add_chrome("8. Finanțarea Deficitului (GFN), Costuri de Piață și Nexus Bănci–Pilon II", "Structura acoperirii GFN pe 5 instrumente și dinamica absorbției instituționale (2026–2031)")
    s10.add_picture(0.55, 1.05, 8.20, 5.75, CHART_DIR / "chart_gfn_mix.png")
    s10.add_kpi_card(8.95, 1.05, 3.83, 1.32, "GFN 2026–2031 (% PIB)", "11.2% – 12.4%", "Crește la 322.1 mld. RON în 2031 pe scadențe mari", NAVY, BG_BLUE)
    s10.add_kpi_card(8.95, 2.50, 3.83, 1.32, "Emisiuni Eurobonduri", "12.5 → 17.2 mld. €", "Depășește reperul 14 mld. €/an în 2029–2031 post-PNRR", RED, BG_RED)
    s10.add_kpi_card(8.95, 3.95, 3.83, 1.32, "Spread ASW 10Y / Randament RON", "255 bps / 5.95%", "Coboară de la 306.5 bps / 7.45% (2026) pe disinflație", TEAL, BG_TEAL)
    s10.add_kpi_card(8.95, 5.40, 3.83, 1.42, "Nexus Bănci & Buffer Trezorerie", "24.2% / 1.3 luni", "Pilonul II (19.4 mld./an) reduce nexus; buffer sub ținta 2.0 luni", AMBER, BG_LIGHT)
    slides.append(s10)

    # --- SLIDE 11: 8 SCENARIOS & 3 CONSOLIDATION PATHS ---
    s11 = SlideBuilder(11)
    s11.add_chrome("9. Scenarii Deterministe (S0–S7) și Pachete spre Ținta ESA -2.8% PIB", "Comparație integrată cu feedback macro-fiscal și costuri pe creștere / datorie")
    s11.add_picture(0.55, 0.98, 12.23, 2.95, CHART_DIR / "chart_scenarios_esa.png")
    s11.add_table(
        0.55,
        4.02,
        12.23,
        2.95,
        ["ID Scenariu", "Descriere / Pârghii", "ESA 2027", "ESA 2031", "CAB 2031", "Datorie 2031", "Dobânzi 2031", "PIB Mediu 27–31"],
        [
            ["S0_Baseline", "Politici curente (capped_pbsntm)", "-5.49%", "-4.22%", "-2.70%", "68.60%", "110.1 mld.", "2.14%"],
            ["S1_PBSNTM_Mixt_28", "Mixt: Gap TVA, +1pp TVA, IMCA, Personal/Bunuri", "-4.96%", "-2.80%", "-1.00%", "64.66%", "101.8 mld.", "1.99%"],
            ["S2_Consolidare_Venituri", "TVA +2pp (23%), Profit +0.5pp, Dividende, Gap TVA", "-4.53%", "-2.87%", "-1.14%", "63.78%", "100.2 mld.", "2.03%"],
            ["S3_Consolidare_Cheltuieli", "Personal (-0.9% posturi), Bunuri (-0.5%), Pensii (-1pp)", "-5.25%", "-2.89%", "-1.06%", "65.68%", "103.8 mld.", "1.97%"],
            ["S4_Derapaj_L360_Social", "Pensii L360 integral + salarii publice +6.5%", "-5.85%", "-5.52%", "-4.29%", "72.11%", "118.3 mld.", "2.30%"],
            ["S5_Stagflatie_Recesiune", "-2pp PIB 2027, +2.5pp IPC, +5% FX, +100bps", "-5.73%", "-4.97%", "-2.34%", "71.81%", "129.3 mld.", "1.53%"],
            ["S6_Downgrade_Junk", "+225bps spread, +10% FX, Retail tăiat la 26 mld.", "-5.79%", "-5.64%", "-3.71%", "75.28%", "148.3 mld.", "1.92%"],
            ["S7_EU_Absorbtie_Minus_25", "Tăiere fonduri UE -25% (cu feedback macro)", "-5.54%", "-4.39%", "-2.58%", "69.90%", "110.5 mld.", "2.25%"],
        ],
        col_widths_in=[2.20, 3.65, 0.98, 0.98, 0.98, 1.12, 1.15, 1.17],
        font_pt=8.1,
        header_pt=8.5,
    )
    slides.append(s11)

    # --- SLIDE 12: TORNADO SENSITIVITY ---
    s12 = SlideBuilder(12)
    s12.add_chrome("10. Matricea de Sensibilitate Tornado — Ierarhia Riscurilor 2031", "Impactul marginal (± Δ pp PIB asupra Datoriei EDP în 2031) al fiecărui factor cu feedback macro")
    s12.add_picture(0.55, 1.05, 8.35, 5.75, CHART_DIR / "chart_tornado.png")
    s12.add_rect(
        9.05,
        1.05,
        3.73,
        5.80,
        fill_hex=BG_LIGHT,
        line_hex=BORDER,
        rounded=True,
        paragraphs=[
            {"text": "Concluzii cheie Tornado (2031)", "size": 12, "bold": True, "color": NAVY, "space_after": 8},
            {"text": "1. Creșterea PIB real (±1 pp/an) domină categoric: amplitudine de 14.26 pp PIB (-6.86 la +7.39 pp) prin efect dublu numitor + venituri fiscale.", "size": 9.8, "bullet": True, "space_after": 8},
            {"text": "2. Riscul valutar (EUR/RON ±5%): ±1.80 pp PIB (3.60 pp swing) dat fiind stocul de ~55% în valută.", "size": 9.8, "bullet": True, "space_after": 8},
            {"text": "3. Pensii (L360 vs -1pp): +1.98 pp datorie la revenirea integrală la L360 (Δ ESA -0.69 pp).", "size": 9.8, "bullet": True, "space_after": 8},
            {"text": "4. TVA (+1 pp sau -1 pp/an Gap): fiecare pârghie taie ~1.1–1.3 pp din datorie până în 2031.", "size": 9.8, "bullet": True, "space_after": 8},
            {"text": "5. Efectul pervers al tăierii UE (-20%): cu feedback macro activat, contracția FBCF urcă datoria cu +1.06 pp PIB!", "size": 9.8, "bold": True, "color": RED, "bullet": True, "space_after": 0},
        ],
    )
    slides.append(s12)

    # --- SLIDE 13: MONTE CARLO FAN-CHARTS ---
    s13 = SlideBuilder(13)
    s13.add_chrome("11. Analiza Stochastică Monte Carlo (Cholesky 5-Factori, N = 500)", "Compararea distribuțiilor de probabilitate (P10 / P25 / P50 / P75 / P90): Baseline S0 vs. Consolidare S1")
    s13.add_picture(0.55, 1.00, 6.20, 2.90, CHART_DIR / "chart_mc_debt.png")
    s13.add_picture(0.55, 4.02, 6.20, 2.90, CHART_DIR / "chart_mc_esa_gfn.png")
    s13.add_table(
        6.92,
        1.05,
        5.86,
        4.35,
        ["Metrică Risc 2031", "Baseline S0", "Mixt S1", "Δ S1–S0"],
        [
            ["P(Datorie > 60% PIB)", "82.8%", "65.6%", "-17.2 pp"],
            ["P(Datorie > 70% PIB)", "43.2%", "22.2%", "-21.0 pp"],
            ["P(Datorie > 75% PIB)", "23.8%", "10.6%", "-13.2 pp"],
            ["P(ESA ≤ 3.0% PIB)", "24.8%", "58.6%", "+33.8 pp"],
            ["P(ESA ≤ 2.8% PIB)", "21.0%", "56.0%", "+35.0 pp"],
            ["P(max GFN > 15% PIB)", "10.2%", "2.2%", "-8.0 pp"],
            ["Datorie P50 [P10;P90]", "68.6 [57.6;81.4]", "63.3 [52.5;75.8]", "-5.3 pp"],
            ["ESA P50 [P10;P90]", "-4.2 [-6.8;-2.0]", "-2.6 [-5.0;-0.4]", "+1.7 pp"],
        ],
        col_widths_in=[2.12, 1.32, 1.32, 1.10],
        font_pt=8.4,
        header_pt=8.8,
    )
    s13.add_rect(
        6.92,
        5.55,
        5.86,
        1.35,
        fill_hex=BG_TEAL,
        line_hex=TEAL,
        rounded=True,
        paragraphs=[
            {"text": "Consolidarea S1 inversează panta medianei datoriei după 2029 (vârf P50 la 63.91% → 63.29% în 2031) și înjumătățește riscul de depășire a pragului critic de 70% PIB (43.2% → 22.2%).", "size": 9.4, "bold": True, "color": NAVY, "space_after": 0},
        ],
    )
    slides.append(s13)

    # --- SLIDE 14: POLICY RECOMMENDATIONS ---
    s14 = SlideBuilder(14)
    s14.add_chrome("12. Recomandări Strategice de Politică Fiscală și Debt Management", "Foaie de parcurs 2026–2031 pentru convergența credibilă la ținta ESA 2.8% PIB și stabilizarea datoriei")
    recs = [
        ("1. Pachet mixt tip S1 (~1.4 pp PIB consolidare primară în 2027–2029)", BLUE, "Depășirea „iluziei de conformitate” cu regula netă a cheltuielilor primare: dobânzile exogene regulii urcă spre 4% PIB. Ajustarea mixtă atinge exact -2.80% PIB ESA și economisește 8.3 mld. RON/an la dobânzi până în 2031."),
        ("2. Colectare TVA digitalizată (-0.7 pp/an) + ajustare moderată vs. tăieri de capex", TEAL, "Combinarea reducerii gap-ului TVA (e-Factura / e-Transport) cu +1 pp TVA standard și disciplină moderată pe bunuri/personal are cel mai mic cost de creștere (-0.15 pp/an PIB real)."),
        ("3. Protejarea 100% a absorbției Coeziune și a finanțării concesionale PNRR/SAFE", AMBER, "Tăierea fondurilor UE este contraproductivă prin multiplicatorul FBCF (0.85), urcând datoria la ~69.9% PIB. Prioritizarea granturilor reduce deficitul net UE, iar împrumuturile IFI economisesc ~200–250 bps față de Eurobonduri."),
        ("4. Management activ FX, emisiuni Retail 40 mld./an și buffer Trezorerie ≥ 2.0 luni", RED, "Cu ~55% datorie în valută (+1.80 pp datorie la fiecare 5% depreciere) și 14–17 mld. €/an Eurobonduri în 2029–2031, menținerea Tezaur/Fidelis și reconstruirea buffer-ului reduc riscul de downgrade."),
        ("5. Ancorarea legislației pensiilor după 2026 în limitele sustenabilității r – g", NAVY, "Revenirea bruscă la indexarea L360/2023 + derapaj salarial ar urca datoria la 72.11% PIB; calibrarea graduală a indexării este esențială pentru menținerea traiectoriei descendente post-2029."),
    ]
    ry = 1.02
    for ttl, acc, desc in recs:
        s14.add_rect(0.55, ry, 12.23, 1.08, fill_hex=BG_LIGHT, line_hex=BORDER, rounded=True)
        s14.add_rect(0.55, ry, 0.10, 1.08, fill_hex=acc)
        s14.add_rect(
            0.74,
            ry + 0.05,
            11.95,
            0.98,
            paragraphs=[
                {"text": ttl, "size": 11.2, "bold": True, "color": NAVY, "space_after": 2},
                {"text": desc, "size": 9.3, "color": SLATE_DARK, "space_after": 0},
            ],
            pad_lr_in=0.04,
            pad_tb_in=0.02,
        )
        ry += 1.18
    slides.append(s14)

    return slides


def write_pptx(slides: list[SlideBuilder], out_path: Path) -> None:
    n = len(slides)
    media_files: dict[str, Path] = {}
    for s in slides:
        for _, target in s.img_rels:
            fname = Path(target).name
            media_files[fname] = CHART_DIR / fname

    content_overrides = [
        '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>',
        '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>',
        '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>',
        '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>',
    ]
    for i in range(1, n + 1):
        content_overrides.append(
            f'<Override PartName="/ppt/slides/slide{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        )

    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Default Extension="png" ContentType="image/png"/>'
        f'{"".join(content_overrides)}</Types>'
    )
    # Note: strictly standard Open Packaging Conventions rels MIME type:
    content_types_xml = content_types_xml.replace(
        "application/vnd.openxmlformats-package.relationships+xml",
        "application/vnd.openxmlformats-package.relationships+xml",
    )

    root_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>'
        '</Relationships>'
    )

    sld_ids = "".join(
        f'<p:sldId id="{255 + i}" r:id="rId{i + 1}"/>' for i in range(1, n + 1)
    )
    presentation_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" saveSubsetFonts="1">'
        '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
        f'<p:sldIdLst>{sld_ids}</p:sldIdLst>'
        f'<p:sldSz cx="{SLIDE_W}" cy="{SLIDE_H}"/>'
        f'<p:notesSz cx="{SLIDE_H}" cy="{SLIDE_W}"/>'
        '</p:presentation>'
    )

    pres_rels = [
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>'
    ]
    for i in range(1, n + 1):
        pres_rels.append(
            f'<Relationship Id="rId{i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{i}.xml"/>'
        )
    pres_rels.append(
        f'<Relationship Id="rId{n + 2}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="theme/theme1.xml"/>'
    )
    pres_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'{"".join(pres_rels)}</Relationships>'
    )

    theme_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="FiscalTheme">'
        '<a:themeElements>'
        '<a:clrScheme name="Fiscal">'
        '<a:dk1><a:srgbClr val="0F172A"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>'
        '<a:dk2><a:srgbClr val="1E293B"/></a:dk2><a:lt2><a:srgbClr val="F8FAFC"/></a:lt2>'
        '<a:accent1><a:srgbClr val="0284C7"/></a:accent1><a:accent2><a:srgbClr val="0F766E"/></a:accent2>'
        '<a:accent3><a:srgbClr val="B91C1C"/></a:accent3><a:accent4><a:srgbClr val="D97706"/></a:accent4>'
        '<a:accent5><a:srgbClr val="7C3AED"/></a:accent5><a:accent6><a:srgbClr val="475569"/></a:accent6>'
        '<a:hlink><a:srgbClr val="0284C7"/></a:hlink><a:folHlink><a:srgbClr val="0F766E"/></a:folHlink>'
        '</a:clrScheme>'
        '<a:fontScheme name="Office">'
        '<a:majorFont><a:latin typeface="Calibri"/><a:ea typeface=""/><a:cs typeface=""/></a:majorFont>'
        '<a:minorFont><a:latin typeface="Calibri"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont>'
        '</a:fontScheme>'
        '<a:fmtScheme name="Office"><a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst>'
        '<a:lnStyleLst><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="12700"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="19050"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst>'
        '<a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>'
        '<a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst>'
        '</a:fmtScheme>'
        '</a:themeElements></a:theme>'
    )

    slide_master_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:cSld><p:bg><p:bgRef idx="1001"><a:schemeClr val="bg1"/></p:bgRef></p:bg><p:spTree>'
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        '</p:spTree></p:cSld>'
        '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
        '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>'
        '</p:sldMaster>'
    )
    slide_master_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>'
        '</Relationships>'
    )
    slide_layout_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1">'
        '<p:cSld name="Blank"><p:spTree>'
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        '</p:spTree></p:cSld>'
        '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>'
        '</p:sldLayout>'
    )
    slide_layout_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>'
        '</Relationships>'
    )

    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", root_rels_xml)
        zf.writestr("ppt/presentation.xml", presentation_xml)
        zf.writestr("ppt/_rels/presentation.xml.rels", pres_rels_xml)
        zf.writestr("ppt/theme/theme1.xml", theme_xml)
        zf.writestr("ppt/slideMasters/slideMaster1.xml", slide_master_xml)
        zf.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", slide_master_rels_xml)
        zf.writestr("ppt/slideLayouts/slideLayout1.xml", slide_layout_xml)
        zf.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", slide_layout_rels_xml)

        for i, sb in enumerate(slides, start=1):
            zf.writestr(f"ppt/slides/slide{i}.xml", sb.to_xml())
            zf.writestr(f"ppt/slides/_rels/slide{i}.xml.rels", sb.to_rels_xml())

        for fname, fpath in media_files.items():
            zf.write(fpath, f"ppt/media/{fname}")

    print(f"Wrote {out_path} ({out_path.stat().st_size:,} bytes, {n} slides, {len(media_files)} charts)")


def main() -> None:
    slides = build_slides()
    write_pptx(slides, PPTX_OUT)


if __name__ == "__main__":
    main()
