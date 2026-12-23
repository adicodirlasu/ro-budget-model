#!/usr/bin/env python3
"""Hybrid live online data fetcher & non-destructive overlay for Romania BGC & DSA model.

Adapters (stdlib + pandas only, isolated error handling, 20s timeout):
1. Eurostat JSON-stat 2.0 REST API (gov_10q_ggdebt, gov_10q_ggnfa, gov_10dd_edpt1, prc_hicp_manr)
2. BNR XML daily FX rates (EUR/RON, USD/RON)
3. ECB Data Portal CSV (RO 10Y Harmonised LTIR, EURIBOR 3M)
4. Ministerul Finantelor (mfinante.gov.ro) BGC execution & public debt release monitor
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import html as html_lib
import io
import itertools
import json
import os
from pathlib import Path
import re
import ssl
import sys
from typing import Any
from urllib.parse import urljoin
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from src.etl.xlsx_reader import coerce_numeric_columns, list_sheets, read_sheet_df

PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
RAW_ONLINE_DIR = PROJECT_DIR / "data" / "raw_online"
LOG_OUT = PROCESSED_DIR / "online_refresh_log.json"

USER_AGENT = "Romania-BGC-DSA-Model/1.0 (+local-research)"
TIMEOUT_SEC = 20

RO_MONTHS = {
    "ianuarie": 1,
    "februarie": 2,
    "martie": 3,
    "aprilie": 4,
    "mai": 5,
    "iunie": 6,
    "iulie": 7,
    "august": 8,
    "septembrie": 9,
    "octombrie": 10,
    "noiembrie": 11,
    "decembrie": 12,
}


def _build_ssl_context() -> ssl.SSLContext:
    """Build a strictly verified TLS context using certifi or macOS/system CA bundle."""
    try:
        import certifi  # type: ignore

        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        pass
    if os.path.exists("/etc/ssl/cert.pem"):
        return ssl.create_default_context(cafile="/etc/ssl/cert.pem")
    return ssl.create_default_context()


def _http_get(url: str, timeout: int = TIMEOUT_SEC) -> bytes:
    req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    with urlopen(req, timeout=timeout, context=_build_ssl_context()) as resp:
        return resp.read()


def parse_jsonstat2(payload: dict[str, Any]) -> pd.DataFrame:
    """Decode an Eurostat JSON-stat 2.0 response into a tidy DataFrame."""
    ids = payload.get("id") or []
    sizes = payload.get("size") or []
    dims = payload.get("dimension") or {}
    values = payload.get("value")
    statuses = payload.get("status") or {}

    if not ids or not sizes or values is None:
        return pd.DataFrame()

    # Build ordered category code lists for each dimension
    dim_codes: list[list[str]] = []
    for dim_id in ids:
        cat = (dims.get(dim_id) or {}).get("category") or {}
        idx = cat.get("index")
        if isinstance(idx, dict):
            ordered = [k for k, _ in sorted(idx.items(), key=lambda kv: kv[1])]
        elif isinstance(idx, list):
            ordered = list(idx)
        else:
            labels = cat.get("label") or {}
            ordered = list(labels.keys())
        dim_codes.append(ordered)

    # Support both sparse dict {"0": val, ...} and dense list [val, ...]
    if isinstance(values, list):
        val_iter = [(i, v) for i, v in enumerate(values) if v is not None]
    elif isinstance(values, dict):
        val_iter = [(int(k), v) for k, v in values.items() if v is not None]
    else:
        return pd.DataFrame()

    # Compute strides for flat index decoding
    strides = [1] * len(sizes)
    for j in range(len(sizes) - 2, -1, -1):
        strides[j] = strides[j + 1] * sizes[j + 1]

    rows: list[dict[str, Any]] = []
    for flat_idx, val in val_iter:
        rec: dict[str, Any] = {}
        rem = flat_idx
        valid = True
        for d_i, dim_id in enumerate(ids):
            pos = rem // strides[d_i]
            rem = rem % strides[d_i]
            if pos >= len(dim_codes[d_i]):
                valid = False
                break
            rec[dim_id] = dim_codes[d_i][pos]
        if not valid:
            continue
        rec["value"] = float(val)
        st = statuses.get(str(flat_idx)) if isinstance(statuses, dict) else None
        rec["status"] = st if st is not None else ""
        rows.append(rec)

    return pd.DataFrame(rows)


def parse_bnr_fx_xml(xml_bytes: bytes) -> pd.DataFrame:
    """Parse BNR XML exchange rates (single-day or 10-days feed) into DataFrame[Data, EUR_RON, USD_RON]."""
    root = ET.fromstring(xml_bytes)
    # Handle namespace cleanly by inspecting tag suffix
    rows_by_date: dict[str, dict[str, Any]] = {}
    for elem in root.iter():
        if elem.tag.endswith("Cube"):
            d_str = elem.attrib.get("date")
            if not d_str:
                continue
            rec = rows_by_date.setdefault(d_str, {"Data": d_str})
            for rate in elem:
                if rate.tag.endswith("Rate"):
                    ccy = (rate.attrib.get("currency") or "").strip().upper()
                    mult = float(rate.attrib.get("multiplier", "1") or 1.0)
                    if ccy in ("EUR", "USD") and rate.text:
                        try:
                            val = float(rate.text.strip()) / mult
                            rec[f"{ccy}_RON"] = round(val, 6)
                        except ValueError:
                            pass
    if not rows_by_date:
        return pd.DataFrame(columns=["Data", "EUR_RON", "USD_RON"])
    df = pd.DataFrame(sorted(rows_by_date.values(), key=lambda r: r["Data"]))
    for col in ("EUR_RON", "USD_RON"):
        if col not in df.columns:
            df[col] = float("nan")
    return df[["Data", "EUR_RON", "USD_RON"]]


def parse_ecb_csv(csv_text: str, value_name: str) -> pd.DataFrame:
    """Parse ECB Data Portal CSV response into DataFrame[TIME_PERIOD, <value_name>]."""
    raw = pd.read_csv(io.StringIO(csv_text))
    if "TIME_PERIOD" not in raw.columns or "OBS_VALUE" not in raw.columns:
        return pd.DataFrame(columns=["TIME_PERIOD", value_name])
    out = pd.DataFrame(
        {
            "TIME_PERIOD": raw["TIME_PERIOD"].astype(str).str.strip(),
            value_name: pd.to_numeric(raw["OBS_VALUE"], errors="coerce"),
        }
    ).dropna(subset=[value_name])
    return out.sort_values("TIME_PERIOD").reset_index(drop=True)


def _infer_ym_from_text(text: str) -> str | None:
    low = text.lower()
    # Explicit YYYY-MM or YYYY_MM
    m_iso = re.search(r"(20[2-3]\d)[-_/](0[1-9]|1[0-2])", low)
    if m_iso:
        return f"{m_iso.group(1)}-{m_iso.group(2)}"
    # Romanian month name + year
    m_yr = re.search(r"\b(20[2-3]\d)\b", low)
    if m_yr:
        yr = m_yr.group(1)
        for m_name, m_nr in RO_MONTHS.items():
            if m_name in low:
                return f"{yr}-{m_nr:02d}"
    return None


def extract_mf_release_links(html_text: str, base_url: str) -> list[dict[str, str]]:
    """Extract relevant BGC / public debt links (.xlsx, .xls, .pdf, announcements) from MF HTML."""
    links: list[dict[str, str]] = []
    seen_urls: set[str] = set()
    anchor_re = re.compile(
        r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',
        re.IGNORECASE | re.DOTALL,
    )
    for m in anchor_re.finditer(html_text):
        href = html_lib.unescape(m.group(1)).strip()
        if not href or href.startswith("#") or href.lower().startswith("javascript:"):
            continue
        label_raw = re.sub(r"<[^>]+>", " ", m.group(2))
        label = re.sub(r"\s+", " ", html_lib.unescape(label_raw)).strip()
        abs_url = urljoin(base_url, href)
        combined = f"{label} {abs_url}".lower()
        is_doc = any(ext in abs_url.lower() for ext in (".xlsx", ".xls", ".pdf", ".csv"))
        has_kw = any(
            kw in combined
            for kw in (
                "execut",
                "buget",
                "sinteza",
                "datori",
                "trimestr",
                "ianuarie",
                "februarie",
                "martie",
                "aprilie",
                "mai",
                "iunie",
                "iulie",
                "august",
                "septembrie",
                "octombrie",
                "noiembrie",
                "decembrie",
            )
        )
        if is_doc or has_kw:
            if abs_url in seen_urls:
                continue
            seen_urls.add(abs_url)
            ym = _infer_ym_from_text(f"{label} {href}")
            ext = "other"
            for cand in (".xlsx", ".xls", ".pdf", ".csv"):
                if cand in abs_url.lower():
                    ext = cand.lstrip(".")
                    break
            links.append(
                {
                    "url": abs_url,
                    "label": label[:180],
                    "ext": ext,
                    "detected_ym": ym or "",
                }
            )
    return links


def _apply_eurostat_overlays(
    ggdebt_df: pd.DataFrame,
    ggnfa_df: pd.DataFrame,
    edp_df: pd.DataFrame,
) -> dict[str, Any]:
    """Append strictly newer Eurostat periods to processed CSVs without disturbing history."""
    overlay_info: dict[str, Any] = {}

    # 1. Quarterly Debt (debt_quarterly_esa.csv)
    debt_path = PROCESSED_DIR / "debt_quarterly_esa.csv"
    if not ggdebt_df.empty and debt_path.exists():
        cur_debt = pd.read_csv(debt_path, low_memory=False)
        existing_keys = set(
            zip(
                cur_debt["na_item"].astype(str),
                cur_debt["unit"].astype(str),
                cur_debt["time"].astype(str),
            )
        )
        new_rows = []
        for _, r in ggdebt_df.iterrows():
            key = (str(r.get("na_item", "")), str(r.get("unit", "")), str(r.get("time", "")))
            if key not in existing_keys and re.match(r"^\d{4}-Q[1-4]$", key[2]):
                new_rows.append(
                    {
                        "freq": r.get("freq", "Q"),
                        "na_item": key[0],
                        "sector": r.get("sector", "S13"),
                        "unit": key[1],
                        "geo": r.get("geo", "RO"),
                        "time": key[2],
                        "value": r["value"],
                        "status": r.get("status", ""),
                        "source_updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "definition": "ESA2010_EDP_consolidated_general_government_gross_debt",
                        "source_url": "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/gov_10q_ggdebt",
                    }
                )
        if new_rows:
            merged = pd.concat([cur_debt, pd.DataFrame(new_rows)], ignore_index=True)
            merged.to_csv(debt_path, index=False)
        overlay_info["debt_quarterly_esa_added_rows"] = len(new_rows)
        overlay_info["debt_quarterly_latest_quarter"] = str(ggdebt_df["time"].max())

    # 2. Quarterly ESA S13 (esa_quarterly_s13.csv)
    qesa_path = PROCESSED_DIR / "esa_quarterly_s13.csv"
    if not ggnfa_df.empty and qesa_path.exists():
        cur_q = pd.read_csv(qesa_path, low_memory=False)
        max_existing_q = str(cur_q["Trimestru"].max())
        piv_new = (
            ggnfa_df.pivot_table(index="time", columns="na_item", values="value", aggfunc="first")
            .reset_index()
            .rename(columns={"time": "Trimestru"})
        )
        piv_new = piv_new[piv_new["Trimestru"].astype(str) > max_existing_q].copy()
        if not piv_new.empty:
            aligned = piv_new.reindex(columns=cur_q.columns)
            merged_q = pd.concat([cur_q, aligned], ignore_index=True).sort_values("Trimestru")
            merged_q.to_csv(qesa_path, index=False)
        overlay_info["esa_quarterly_added_quarters"] = (
            piv_new["Trimestru"].tolist() if not piv_new.empty else []
        )
        overlay_info["esa_quarterly_latest_online"] = str(ggnfa_df["time"].max())

    # 3. Annual EDP Deficit & Debt (edp_annual_deficit_debt.csv)
    edp_path = PROCESSED_DIR / "edp_annual_deficit_debt.csv"
    if not edp_df.empty and edp_path.exists():
        cur_edp = pd.read_csv(edp_path, low_memory=False)
        edp_df = edp_df.copy()
        edp_df["time_num"] = pd.to_numeric(edp_df["time"], errors="coerce")
        edp_df = edp_df.dropna(subset=["time_num"])
        max_existing_yr = int(cur_edp["An"].max())
        newer = edp_df[edp_df["time_num"] > max_existing_yr].copy()
        added_yrs: list[int] = []
        if not newer.empty:
            for yr in sorted(newer["time_num"].astype(int).unique()):
                sub = newer[newer["time_num"].astype(int) == yr]
                row = {"An": yr}
                for item in ("B9", "D41PAY", "GD", "P51G"):
                    m_mron = sub[(sub["na_item"] == item) & (sub["unit"] == "MIO_NAC")]["value"]
                    m_pct = sub[(sub["na_item"] == item) & (sub["unit"] == "PC_GDP")]["value"]
                    row[f"EDP_{item}_MRON"] = float(m_mron.iloc[0]) if not m_mron.empty else float("nan")
                    row[f"EDP_{item}_PCT_GDP"] = float(m_pct.iloc[0]) if not m_pct.empty else float("nan")
                row["ESA_GDP_MRON"] = float("nan")
                if pd.notna(row.get("EDP_GD_MRON")) and pd.notna(row.get("EDP_GD_PCT_GDP")) and row["EDP_GD_PCT_GDP"] > 0:
                    row["ESA_GDP_MRON"] = round(row["EDP_GD_MRON"] / (row["EDP_GD_PCT_GDP"] / 100.0), 1)
                cur_edp = pd.concat([cur_edp, pd.DataFrame([row]).reindex(columns=cur_edp.columns)], ignore_index=True)
                added_yrs.append(yr)
            cur_edp.sort_values("An").to_csv(edp_path, index=False)
        overlay_info["edp_annual_added_years"] = added_yrs
        overlay_info["edp_annual_latest_online"] = int(edp_df["time_num"].max())

    return overlay_info


def _apply_bnr_fx_overlay(bnr_df: pd.DataFrame) -> dict[str, Any]:
    """Append newer BNR daily EURRON observations into macro_daily_financial.csv."""
    daily_path = PROCESSED_DIR / "macro_daily_financial.csv"
    if bnr_df.empty or not daily_path.exists():
        return {"added_rows": 0}
    cur = pd.read_csv(daily_path, low_memory=False)
    max_dt = str(cur["Data"].max())
    newer = bnr_df[bnr_df["Data"].astype(str) > max_dt].copy()
    added = 0
    if not newer.empty:
        add_rows = pd.DataFrame(
            {
                "Data": newer["Data"].astype(str),
                "EURRON_D": pd.to_numeric(newer["EUR_RON"], errors="coerce"),
            }
        ).reindex(columns=cur.columns)
        pd.concat([cur, add_rows], ignore_index=True).sort_values("Data").to_csv(daily_path, index=False)
        added = int(len(newer))
    return {
        "added_rows": added,
        "latest_date": str(bnr_df["Data"].max()),
        "latest_eur_ron": float(bnr_df.sort_values("Data").iloc[-1]["EUR_RON"]),
    }


def _apply_mf_bgc_overlay(target_ym: str, vals: dict[str, Any]) -> bool:
    """Append verified MF cumulative BGC execution row to bgc_cumulat_cash.csv when missing."""
    cum_path = PROCESSED_DIR / "bgc_cumulat_cash.csv"
    if not cum_path.exists():
        return False
    cur = pd.read_csv(cum_path)
    if (cur["Luna"].astype(str) == target_ym).any():
        return False
    row = {c: float("nan") for c in cur.columns}
    row["Luna"] = target_ym
    row["VENITURI"] = float(vals["VENITURI"])
    row["CHELTUIELI"] = float(vals["CHELTUIELI"])
    row["SOLD"] = float(vals["SOLD"])
    row["SOLD_CALC"] = row["VENITURI"] - row["CHELTUIELI"]
    row["SOLD_DIFF"] = row["SOLD_CALC"] - row["SOLD"]
    merged = pd.concat([cur, pd.DataFrame([row]).reindex(columns=cur.columns)], ignore_index=True)
    merged.sort_values("Luna").to_csv(cum_path, index=False)
    return True


def _try_extract_mf_xlsx(xlsx_path: Path, target_ym: str) -> dict[str, Any]:
    """Best-effort strict extraction of VENITURI/CHELTUIELI/SOLD from a downloaded MF synthesis XLSX."""
    sheets = list_sheets(str(xlsx_path))
    for sh in sheets:
        if sh.lower() in ("cumulat", "sinteza", "bgc", "anexa"):
            try:
                df = read_sheet_df(str(xlsx_path), sh, header_row=0)
                if "Luna" in df.columns and {"VENITURI", "CHELTUIELI", "SOLD"}.issubset(df.columns):
                    df = coerce_numeric_columns(df, exclude=["Luna"])
                    row = df[df["Luna"].astype(str).str.strip() == target_ym]
                    if not row.empty:
                        r = row.iloc[0]
                        ven, che, sol = float(r["VENITURI"]), float(r["CHELTUIELI"]), float(r["SOLD"])
                        if abs((ven - che) - sol) < 1.0:
                            return {"valid": True, "VENITURI": ven, "CHELTUIELI": che, "SOLD": sol, "sheet": sh}
            except Exception:
                continue
    return {"valid": False, "sheets": sheets}


def fetch_all_online_updates(apply_overlay: bool = True) -> dict[str, Any]:
    """Fetch live updates from Eurostat, BNR, ECB, and mfinante.gov.ro."""
    RAW_ONLINE_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    log: dict[str, Any] = {
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "apply_overlay": apply_overlay,
        "sources": {},
    }

    # 1. Eurostat REST API v1.0
    eu_urls = {
        "gov_10q_ggdebt": "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/gov_10q_ggdebt?format=JSON&lang=EN&geo=RO&sector=S13&na_item=GD&unit=MIO_NAC&unit=PC_GDP",
        "gov_10q_ggnfa": "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/gov_10q_ggnfa?format=JSON&lang=EN&geo=RO&sector=S13&s_adj=NSA&unit=MIO_NAC",
        "gov_10dd_edpt1": "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/gov_10dd_edpt1?format=JSON&lang=EN&geo=RO&sector=S13&unit=MIO_NAC&unit=PC_GDP",
        "prc_hicp_manr": "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_manr?format=JSON&lang=EN&geo=RO&coicop=CP00",
    }
    eu_frames: dict[str, pd.DataFrame] = {}
    eu_status: dict[str, Any] = {}
    for ds_name, url in eu_urls.items():
        try:
            payload = json.loads(_http_get(url).decode("utf-8"))
            df_ds = parse_jsonstat2(payload)
            df_ds.to_csv(RAW_ONLINE_DIR / f"eurostat_{ds_name}.csv", index=False)
            eu_frames[ds_name] = df_ds
            eu_status[ds_name] = {
                "status": "ok",
                "rows": int(len(df_ds)),
                "latest_period": str(df_ds["time"].max()) if not df_ds.empty and "time" in df_ds.columns else None,
            }
        except Exception as exc:
            eu_frames[ds_name] = pd.DataFrame()
            eu_status[ds_name] = {"status": "error", "error": str(exc)[:200]}

    overlay_eu = (
        _apply_eurostat_overlays(
            eu_frames.get("gov_10q_ggdebt", pd.DataFrame()),
            eu_frames.get("gov_10q_ggnfa", pd.DataFrame()),
            eu_frames.get("gov_10dd_edpt1", pd.DataFrame()),
        )
        if apply_overlay
        else {}
    )
    log["sources"]["eurostat"] = {"datasets": eu_status, "overlay": overlay_eu}

    # 2. Daily FX (BNR XML primary -> ECB EXR daily fallback)
    try:
        bnr_df = pd.DataFrame(columns=["Data", "EUR_RON", "USD_RON"])
        fx_provider = "bnr_xml"
        try:
            xml_bytes = _http_get("https://www.bnr.ro/nbrfxrates10days.xml")
            if xml_bytes.lstrip().startswith(b"<"):
                cand = parse_bnr_fx_xml(xml_bytes)
                if not cand.empty:
                    bnr_df = cand
        except Exception:
            pass

        if bnr_df.empty:
            fx_provider = "ecb_exr_daily_fallback"
            eur_ron_csv = _http_get(
                "https://data-api.ecb.europa.eu/service/data/EXR/D.RON.EUR.SP00.A?lastNObservations=60&format=csvdata"
            ).decode("utf-8")
            usd_eur_csv = _http_get(
                "https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?lastNObservations=60&format=csvdata"
            ).decode("utf-8")
            df_er = parse_ecb_csv(eur_ron_csv, "EUR_RON").rename(columns={"TIME_PERIOD": "Data"})
            df_ue = parse_ecb_csv(usd_eur_csv, "EUR_USD").rename(columns={"TIME_PERIOD": "Data"})
            merged_fx = df_er.merge(df_ue, on="Data", how="left")
            merged_fx["USD_RON"] = (merged_fx["EUR_RON"] / merged_fx["EUR_USD"]).round(6)
            bnr_df = merged_fx[["Data", "EUR_RON", "USD_RON"]].dropna(subset=["EUR_RON"])

        bnr_df.to_csv(RAW_ONLINE_DIR / "bnr_fx_latest.csv", index=False)
        bnr_ov = _apply_bnr_fx_overlay(bnr_df) if apply_overlay else {"added_rows": 0}
        log["sources"]["bnr_fx"] = {
            "status": "ok",
            "provider": fx_provider,
            "rows": int(len(bnr_df)),
            "overlay": bnr_ov,
        }
    except Exception as exc:
        log["sources"]["bnr_fx"] = {"status": "error", "error": str(exc)[:200]}

    # 3. ECB Data Portal CSV
    try:
        ro10y_csv = _http_get(
            "https://data-api.ecb.europa.eu/service/data/IRS/M.RO.L.L40.CI.0000.RON.N.Z?format=csvdata"
        ).decode("utf-8")
        eur3m_csv = _http_get(
            "https://data-api.ecb.europa.eu/service/data/FM/M.U2.EUR.RT.MM.EURIBOR3MD_.HSTA?format=csvdata"
        ).decode("utf-8")
        df_ro10y = parse_ecb_csv(ro10y_csv, "RO_10Y_HARMONISED_LTIR")
        df_eur3m = parse_ecb_csv(eur3m_csv, "EURIBOR_3M")
        ecb_merged = df_ro10y.merge(df_eur3m, on="TIME_PERIOD", how="outer").sort_values("TIME_PERIOD")
        ecb_merged.to_csv(RAW_ONLINE_DIR / "ecb_ro_10y_and_euribor.csv", index=False)
        log["sources"]["ecb"] = {
            "status": "ok",
            "rows": int(len(ecb_merged)),
            "latest_ro_10y": df_ro10y.tail(1).to_dict(orient="records"),
            "latest_euribor_3m": df_eur3m.tail(1).to_dict(orient="records"),
        }
    except Exception as exc:
        log["sources"]["ecb"] = {"status": "error", "error": str(exc)[:200]}

    # 4. Ministerul Finantelor (mfinante.gov.ro)
    mf_pages = {
        "executie_bgc": "https://mfinante.gov.ro/domenii/bugetul-de-stat/informatii-executie-bugetara",
        "datorie_publica": "https://mfinante.gov.ro/ro/web/trezor",
    }
    bgc_cum_path = PROCESSED_DIR / "bgc_cumulat_cash.csv"
    current_max_ym = ""
    if bgc_cum_path.exists():
        cur_bgc = pd.read_csv(bgc_cum_path, usecols=["Luna"])
        valid_yms = sorted(x for x in cur_bgc["Luna"].dropna().astype(str) if re.match(r"^\d{4}-\d{2}$", x))
        current_max_ym = valid_yms[-1] if valid_yms else ""

    mf_info: dict[str, Any] = {"current_local_bgc_max_ym": current_max_ym, "pages": {}}
    mf_raw_dir = RAW_ONLINE_DIR / "mfinante"
    mf_raw_dir.mkdir(parents=True, exist_ok=True)
    for key, page_url in mf_pages.items():
        try:
            page_html = _http_get(page_url).decode("utf-8", errors="replace")
            links = extract_mf_release_links(page_html, page_url)
            newer_links = [lk for lk in links if lk["detected_ym"] and lk["detected_ym"] > current_max_ym]
            latest_detected = max((lk["detected_ym"] for lk in links if lk["detected_ym"]), default="")
            downloaded_xlsx: list[dict[str, Any]] = []
            if apply_overlay and key == "executie_bgc":
                for lk in newer_links:
                    if lk["ext"] in ("xlsx", "xls"):
                        try:
                            blob = _http_get(lk["url"])
                            fname = Path(lk["url"].split("?")[0]).name or f"mf_{lk['detected_ym']}.{lk['ext']}"
                            dest = mf_raw_dir / fname
                            dest.write_bytes(blob)
                            chk = _try_extract_mf_xlsx(dest, lk["detected_ym"]) if lk["ext"] == "xlsx" else {"valid": False}
                            applied = _apply_mf_bgc_overlay(lk["detected_ym"], chk) if chk.get("valid") else False
                            downloaded_xlsx.append({"file": str(dest), "detected_ym": lk["detected_ym"], "overlay_applied": applied, **chk})
                        except Exception as dl_exc:
                            downloaded_xlsx.append({"url": lk["url"], "error": str(dl_exc)[:150]})
            mf_info["pages"][key] = {
                "status": "ok",
                "total_links": len(links),
                "latest_detected_ym": latest_detected,
                "newer_than_local_count": len(newer_links),
                "top_links": links[:8],
                "downloaded_xlsx": downloaded_xlsx,
            }
        except Exception as exc:
            mf_info["pages"][key] = {"status": "error", "error": str(exc)[:200]}

    log["sources"]["mfinante"] = mf_info

    with open(LOG_OUT, "w", encoding="utf-8") as fh:
        json.dump(log, fh, indent=2, ensure_ascii=False)
    print(f"Online refresh log written to {LOG_OUT}")
    return log


def main() -> None:
    parser = argparse.ArgumentParser(description="Hybrid live online fetcher for Romania BGC & DSA model")
    parser.add_argument("--no-overlay", action="store_true", help="Download to data/raw_online without overlaying data/processed")
    args = parser.parse_args()
    log = fetch_all_online_updates(apply_overlay=not args.no_overlay)
    for src, detail in log["sources"].items():
        print(f"  [{src}] -> {json.dumps(detail, ensure_ascii=False)[:180]}")


if __name__ == "__main__":
    main()
