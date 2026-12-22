#!/usr/bin/env python3
"""
Verification suite for the academic research paper (MD + PDF) and PowerPoint deck (.pptx).
Checks structural validity, zero unresolved markers/raw LaTeX, OOXML schema sanity,
unique shape IDs per slide, embedded PNG assets, and presence of key verified metrics.
"""

from __future__ import annotations

import re
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAPER_MD = ROOT / "Research_Paper_Romania_Fiscal_DSA_Model.md"
PAPER_PDF = ROOT / "Research_Paper_Romania_Fiscal_DSA_Model.pdf"
PPTX_PATH = ROOT / "Prezentare_Model_Buget_Romania_2024_2031.pptx"

P_NS = "{http://schemas.openxmlformats.org/presentationml/2006/main}"


class TestDeliverablesPaperAndPPT(unittest.TestCase):
    def test_research_paper_pdf_exists_and_valid(self) -> None:
        self.assertTrue(PAPER_PDF.exists(), f"Missing {PAPER_PDF}")
        size = PAPER_PDF.stat().st_size
        self.assertGreater(size, 500_000, f"PDF too small: {size} bytes")
        with PAPER_PDF.open("rb") as f:
            header = f.read(5)
        self.assertEqual(header, b"%PDF-", f"Unexpected PDF header: {header!r}")

    def test_research_paper_md_clean(self) -> None:
        self.assertTrue(PAPER_MD.exists(), f"Missing {PAPER_MD}")
        text = PAPER_MD.read_text(encoding="utf-8")
        # Every placeholder tag in Markdown must be a known chart or equation block
        found_tags = set(re.findall(r"\[\[(?:CHART|EQ)_[^\]]+\]\]", text))
        expected_tags = {
            "[[CHART_0_ARCH]]",
            "[[CHART_1_SCENARIOS_ESA]]",
            "[[CHART_2_MC_DEBT]]",
            "[[CHART_3_MC_ESA_GFN]]",
            "[[CHART_4_GFN_MIX]]",
            "[[CHART_5_TORNADO]]",
            "[[EQ_BLOCK_REV]]",
            "[[EQ_BLOCK_EXP]]",
            "[[EQ_BLOCK_EU]]",
            "[[EQ_BLOCK_ESA_PBSNTM]]",
            "[[EQ_BLOCK_GFN_SPREAD]]",
            "[[EQ_BLOCK_DEBT_SNOWBALL]]",
            "[[EQ_BLOCK_MACRO_MC]]",
        }
        self.assertEqual(found_tags, expected_tags)
        # Ensure no raw LaTeX delimiters $...$ or $$...$$ in markdown prose
        self.assertNotRegex(text, r"\$\$[^$]+\$\$")
        self.assertNotRegex(text, r"(?<!\\)\$[^$\n]{1,120}(?<!\\)\$")

        html_out = ROOT / "outputs" / "build_cache" / "research_paper.html"
        if html_out.exists():
            html_text = html_out.read_text(encoding="utf-8")
            self.assertNotIn("[[CHART_", html_text)
            self.assertNotIn("[[EQ_", html_text)
            self.assertNotRegex(html_text, r"\$\$[^$]+\$\$")

    def test_pptx_zip_and_ooxml_structure(self) -> None:
        self.assertTrue(PPTX_PATH.exists(), f"Missing {PPTX_PATH}")
        self.assertGreater(PPTX_PATH.stat().st_size, 100_000)

        with zipfile.ZipFile(PPTX_PATH, "r") as zf:
            bad = zf.testzip()
            self.assertIsNone(bad, f"Corrupt zip entry: {bad}")
            names = set(zf.namelist())

            required_parts = [
                "[Content_Types].xml",
                "_rels/.rels",
                "ppt/presentation.xml",
                "ppt/_rels/presentation.xml.rels",
                "ppt/theme/theme1.xml",
                "ppt/slideMasters/slideMaster1.xml",
                "ppt/slideMasters/_rels/slideMaster1.xml.rels",
                "ppt/slideLayouts/slideLayout1.xml",
                "ppt/slideLayouts/_rels/slideLayout1.xml.rels",
            ]
            for part in required_parts:
                self.assertIn(part, names, f"Missing OOXML part: {part}")
                ET.fromstring(zf.read(part))

            # Verify 14 slides and their relationships parse as well-formed XML
            # and every p:cNvPr id on each slide is unique.
            all_slide_text = []
            for idx in range(1, 15):
                slide_part = f"ppt/slides/slide{idx}.xml"
                rels_part = f"ppt/slides/_rels/slide{idx}.xml.rels"
                self.assertIn(slide_part, names, f"Missing {slide_part}")
                self.assertIn(rels_part, names, f"Missing {rels_part}")

                ET.fromstring(zf.read(rels_part))
                slide_bytes = zf.read(slide_part)
                root = ET.fromstring(slide_bytes)
                all_slide_text.append(slide_bytes.decode("utf-8"))

                ids = [
                    el.attrib.get("id")
                    for el in root.iter(f"{P_NS}cNvPr")
                ]
                self.assertTrue(ids, f"No cNvPr elements on {slide_part}")
                self.assertEqual(
                    len(ids),
                    len(set(ids)),
                    f"Duplicate cNvPr ids on {slide_part}: {ids}",
                )

            # Verify no 15th slide
            self.assertNotIn("ppt/slides/slide15.xml", names)

            # Verify all 6 embedded media PNGs exist and have valid PNG signature
            media_pngs = sorted(n for n in names if n.startswith("ppt/media/") and n.endswith(".png"))
            self.assertEqual(len(media_pngs), 6, f"Expected 6 PNGs, found {media_pngs}")
            for mp in media_pngs:
                data = zf.read(mp)
                self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n", f"Invalid PNG header: {mp}")

            # Verify key verified metrics appear inside the slides
            combined_xml = "\n".join(all_slide_text)
            for metric in ("-2.80%", "68.60%", "64.66%", "0.845"):
                self.assertIn(metric, combined_xml, f"Metric {metric} missing from slides")


if __name__ == "__main__":
    unittest.main(verbosity=2)
