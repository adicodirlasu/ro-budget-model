"""Zero-dependency XLSX reader built on zipfile and ElementTree.

Correctly maps cell coordinates (e.g. 'AA5') to 0-based column indices so
omitted blank cells in Excel XML never cause column shifts.
"""

from __future__ import annotations

import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Iterable

import pandas as pd

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
COL_RE = re.compile(r"^([A-Z]+)")


def _col_to_idx(ref: str) -> int:
    m = COL_RE.match(ref)
    if not m:
        return -1
    col = 0
    for ch in m.group(1):
        col = col * 26 + (ord(ch) - ord("A") + 1)
    return col - 1


def list_sheets(path: str | Path) -> list[str]:
    with zipfile.ZipFile(path) as z:
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        return [s.attrib["name"] for s in wb.findall(".//m:sheet", NS)]


def _load_shared_strings(z: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in z.namelist():
        return []
    root = ET.fromstring(z.read("xl/sharedStrings.xml"))
    sst: list[str] = []
    for si in root.findall("m:si", NS):
        sst.append("".join(t.text or "" for t in si.findall(".//m:t", NS)))
    return sst


def read_sheet_rows(path: str | Path, sheet_name: str) -> list[list[str]]:
    with zipfile.ZipFile(path) as z:
        sst = _load_shared_strings(z)
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        rmap = {r.attrib["Id"]: r.attrib["Target"] for r in rels}

        target_path = None
        for s in wb.findall(".//m:sheet", NS):
            if s.attrib["name"] == sheet_name:
                rid = s.attrib[REL_NS]
                tgt = rmap[rid].lstrip("/")
                if not tgt.startswith("xl/"):
                    tgt = "xl/" + tgt
                target_path = tgt
                break
        if target_path is None:
            raise ValueError(f"Sheet '{sheet_name}' not found in {path}")

        sroot = ET.fromstring(z.read(target_path))
        parsed_rows: list[list[str]] = []
        max_col = 0
        raw_dicts: list[dict[int, str]] = []

        for row in sroot.findall(".//m:row", NS):
            row_map: dict[int, str] = {}
            fallback_idx = 0
            for c in row.findall("m:c", NS):
                ref = c.attrib.get("r", "")
                idx = _col_to_idx(ref) if ref else fallback_idx
                fallback_idx = idx + 1
                if idx > max_col:
                    max_col = idx

                t = c.attrib.get("t")
                if t == "inlineStr":
                    is_el = c.find("m:is", NS)
                    val = (
                        "".join(tx.text or "" for tx in is_el.findall(".//m:t", NS))
                        if is_el is not None
                        else ""
                    )
                else:
                    v = c.find("m:v", NS)
                    if v is None or v.text is None:
                        val = ""
                    elif t == "s":
                        val = sst[int(v.text)]
                    else:
                        val = v.text
                if val != "":
                    row_map[idx] = val
            raw_dicts.append(row_map)

        width = max_col + 1 if raw_dicts else 0
        for row_map in raw_dicts:
            arr = [""] * width
            for idx, val in row_map.items():
                arr[idx] = val
            parsed_rows.append(arr)
        return parsed_rows


def read_sheet_df(
    path: str | Path,
    sheet_name: str,
    header_row: int = 0,
    drop_empty_rows: bool = True,
) -> pd.DataFrame:
    rows = read_sheet_rows(path, sheet_name)
    if not rows or header_row >= len(rows):
        return pd.DataFrame()
    raw_headers = rows[header_row]
    # Trim trailing empty header columns
    last_non_empty = -1
    for i, h in enumerate(raw_headers):
        if str(h).strip() != "":
            last_non_empty = i
    if last_non_empty < 0:
        return pd.DataFrame()
    cols = [str(h).strip() or f"col_{i}" for i, h in enumerate(raw_headers[: last_non_empty + 1])]
    # Deduplicate column names if needed
    seen: dict[str, int] = {}
    unique_cols: list[str] = []
    for c in cols:
        if c in seen:
            seen[c] += 1
            unique_cols.append(f"{c}_{seen[c]}")
        else:
            seen[c] = 0
            unique_cols.append(c)

    data_rows: list[list[str]] = []
    ncols = len(unique_cols)
    for r in rows[header_row + 1 :]:
        padded = (r + [""] * ncols)[:ncols]
        if drop_empty_rows and not any(str(x).strip() != "" for x in padded):
            continue
        data_rows.append(padded)

    return pd.DataFrame(data_rows, columns=unique_cols)


def coerce_numeric_columns(df: pd.DataFrame, exclude: Iterable[str] = ()) -> pd.DataFrame:
    excl = set(exclude)
    out = df.copy()
    for col in out.columns:
        if col in excl:
            continue
        out[col] = pd.to_numeric(out[col], errors="coerce")
    return out
