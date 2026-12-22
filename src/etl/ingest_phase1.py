"""Phase 1 ETL pipeline: ingests and standardizes existing Google Drive and OneDrive data."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

PROJECT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_DIR))

from src.etl.xlsx_reader import coerce_numeric_columns, list_sheets, read_sheet_df, read_sheet_rows

CONFIG_PATH = PROJECT_DIR / "config" / "data_sources.yaml"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"


def load_config() -> dict[str, Any]:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    gd_root = cfg["local_sources"]["google_drive_root"]
    od_root = cfg["local_sources"]["onedrive_macro_root"]
    for _, meta in cfg["local_sources"]["datasets"].items():
        p = meta["path"]
        p = p.replace("${google_drive_root}", gd_root).replace("${onedrive_macro_root}", od_root)
        meta["resolved_path"] = p
    return cfg


def ingest_bgc(xlsx_path: str) -> dict[str, Any]:
    """Ingest BGC cash execution (Anual, Lunar, Cumulat, Detalii BGC)."""
    metrics: dict[str, Any] = {}

    for sheet_name, out_name, time_col in [
        ("Anual", "bgc_annual_cash.csv", "An"),
        ("Lunar", "bgc_monthly_cash.csv", "Luna"),
        ("Cumulat", "bgc_cumulat_cash.csv", "Luna"),
    ]:
        df = read_sheet_df(xlsx_path, sheet_name, header_row=0)
        df = coerce_numeric_columns(df, exclude=[time_col])
        df = df[df[time_col].astype(str).str.strip() != ""].copy()
        if time_col == "An":
            df[time_col] = pd.to_numeric(df[time_col], errors="coerce").astype("Int64")
        df["SOLD_CALC"] = df["VENITURI"] - df["CHELTUIELI"]
        df["SOLD_DIFF"] = df["SOLD_CALC"] - df["SOLD"]
        out_path = PROCESSED_DIR / out_name
        df.to_csv(out_path, index=False)
        max_abs_diff = float(df["SOLD_DIFF"].abs().max())
        metrics[out_name] = {
            "rows": int(len(df)),
            "cols": list(df.columns),
            "first_period": str(df[time_col].iloc[0]),
            "last_period": str(df[time_col].iloc[-1]),
            "max_abs_sold_identity_diff_mron": round(max_abs_diff, 6),
        }

    # Detalii BGC catalog + EU/extra extraction
    det = read_sheet_df(xlsx_path, "Detalii BGC", header_row=0)
    det["Cumul_mil_RON"] = pd.to_numeric(det["Cumul mil. RON"], errors="coerce")
    det["Pondere_PIB"] = pd.to_numeric(det["Pondere PIB"], errors="coerce")
    det["Indicator_clean"] = det["Indicator publicat"].astype(str).str.strip()
    det = det[det["Indicator_clean"] != ""].copy()

    cat = (
        det.groupby("Indicator_clean", as_index=False)
        .agg(
            observations=("Luna", "count"),
            first_month=("Luna", "min"),
            last_month=("Luna", "max"),
            latest_cumul_mron=("Cumul_mil_RON", "last"),
        )
        .sort_values(["observations", "Indicator_clean"], ascending=[False, True])
    )
    cat.to_csv(PROCESSED_DIR / "bgc_details_catalog.csv", index=False)

    # Extract key supplementary series (EU funds, PNRR, property tax, other transfers)
    kw_pattern = r"(PNRR|Redresare|Uniunea European|NERAMBURSABILE|FEN|proprietate|Alte transferuri|Alte cheltuieli)"
    extra = det[det["Indicator_clean"].str.contains(kw_pattern, case=False, regex=True)].copy()
    extra_out = extra[["Luna", "Indicator_clean", "Cumul_mil_RON", "Pondere_PIB"]]
    extra_out.to_csv(PROCESSED_DIR / "bgc_details_eu_and_extra.csv", index=False)

    metrics["bgc_details_catalog.csv"] = {
        "distinct_indicators": int(len(cat)),
        "total_rows": int(len(det)),
        "eu_and_extra_rows": int(len(extra_out)),
    }
    return metrics


def ingest_macro(cfg: dict[str, Any]) -> dict[str, Any]:
    """Ingest OneDrive macro monthly, daily financial, and quarterly/annual GDP."""
    metrics: dict[str, Any] = {}
    ds = cfg["local_sources"]["datasets"]

    # 1. Monthly macro CSV
    m_df = pd.read_csv(ds["macro_monthly_csv"]["resolved_path"])
    m_df = m_df.dropna(how="all")
    m_df = m_df[m_df["Luna"].astype(str).str.match(r"^\d{4}-\d{2}$", na=False)].copy()
    m_df.to_csv(PROCESSED_DIR / "macro_monthly.csv", index=False)
    last_non_null = {
        c: str(m_df.loc[m_df[c].notna(), "Luna"].iloc[-1]) if m_df[c].notna().any() else None
        for c in m_df.columns
        if c != "Luna"
    }
    metrics["macro_monthly.csv"] = {
        "rows": int(len(m_df)),
        "cols": int(len(m_df.columns)),
        "first_month": str(m_df["Luna"].iloc[0]),
        "last_month": str(m_df["Luna"].iloc[-1]),
        "last_valid_by_col": last_non_null,
    }

    # 2. Daily financial CSV + monthly aggregation
    d_df = pd.read_csv(ds["macro_daily_csv"]["resolved_path"])
    d_df = d_df[d_df["Data"].astype(str).str.match(r"^\d{4}-\d{2}-\d{2}$", na=False)].copy()
    d_df.to_csv(PROCESSED_DIR / "macro_daily_financial.csv", index=False)

    non_empty_daily = [c for c in d_df.columns if c != "Data" and d_df[c].notna().any()]
    empty_daily = [c for c in d_df.columns if c != "Data" and not d_df[c].notna().any()]

    d_df["Luna"] = d_df["Data"].str.slice(0, 7)
    num_cols = [c for c in non_empty_daily]
    m_yields = d_df.groupby("Luna", as_index=False)[num_cols].mean(numeric_only=True)
    m_yields.to_csv(PROCESSED_DIR / "macro_monthly_yields_fx.csv", index=False)

    metrics["macro_daily_financial.csv"] = {
        "rows": int(len(d_df)),
        "first_date": str(d_df["Data"].iloc[0]),
        "last_date": str(d_df["Data"].iloc[-1]),
        "populated_cols": non_empty_daily,
        "empty_cols": empty_daily,
    }

    # 3. Quarterly GDP from Date_macro_financiare.xlsx -> Date trimestriale (header row = 1)
    q_df = read_sheet_df(ds["macro_workbook_xlsx"]["resolved_path"], "Date trimestriale", header_row=1)
    q_df = q_df[q_df["Trimestru"].astype(str).str.match(r"^\d{4}-Q[1-4]$", na=False)].copy()
    q_df = coerce_numeric_columns(q_df, exclude=["Trimestru"])
    q_df.to_csv(PROCESSED_DIR / "macro_quarterly_gdp.csv", index=False)

    # Aggregate full years (where 4 quarters exist) into macro_annual_gdp.csv
    q_df["An"] = q_df["Trimestru"].str.slice(0, 4).astype(int)
    q_counts = q_df.groupby("An")["Trimestru"].count()
    full_years = q_counts[q_counts == 4].index
    ann_cols = [
        c
        for c in [
            "Q_NSA_NOM_GDP",
            "Q_NSA_NOM_FINAL_CONS",
            "Q_NSA_NOM_HH_CONS",
            "Q_NSA_NOM_GOV_COLL_CONS",
            "Q_NSA_NOM_GOV_INDIV_CONS",
            "Q_NSA_NOM_GFCF",
            "Q_NSA_NOM_GCF",
            "Q_NSA_NOM_EXPORTS",
            "Q_NSA_NOM_IMPORTS",
            "Q_NSA_NOM_TAXES",
            "Q_NSA_NOM_SUBSIDIES",
            "Q_NSA_NOM_NET_TAXES",
            "Q_NSA_NOM_GVA",
        ]
        if c in q_df.columns
    ]
    ann_gdp = q_df[q_df["An"].isin(full_years)].groupby("An", as_index=False)[ann_cols].sum()
    # Real GDP growth derived from annual sum of Q_NSA_REAL_GDP if available (chain-linked approx / NSA real)
    if "Q_NSA_REAL_GDP" in q_df.columns:
        real_sum = q_df[q_df["An"].isin(full_years)].groupby("An", as_index=False)["Q_NSA_REAL_GDP"].sum()
        ann_gdp = ann_gdp.merge(real_sum, on="An", how="left")
        ann_gdp["REAL_GDP_GROWTH_PCT"] = ann_gdp["Q_NSA_REAL_GDP"].pct_change() * 100.0
    ann_gdp["NOM_GDP_GROWTH_PCT"] = ann_gdp["Q_NSA_NOM_GDP"].pct_change() * 100.0
    if "REAL_GDP_GROWTH_PCT" in ann_gdp.columns:
        ann_gdp["GDP_DEFLATOR_PCT"] = (
            ((1 + ann_gdp["NOM_GDP_GROWTH_PCT"] / 100.0) / (1 + ann_gdp["REAL_GDP_GROWTH_PCT"] / 100.0) - 1)
            * 100.0
        )
    ann_gdp.to_csv(PROCESSED_DIR / "macro_annual_gdp.csv", index=False)

    metrics["macro_quarterly_gdp.csv"] = {
        "rows": int(len(q_df)),
        "cols": int(len(q_df.columns)),
        "first_quarter": str(q_df["Trimestru"].iloc[0]),
        "last_quarter": str(q_df["Trimestru"].iloc[-1]),
        "annual_full_years": [int(y) for y in full_years],
    }
    return metrics


def ingest_debt_and_financing(cfg: dict[str, Any]) -> dict[str, Any]:
    """Ingest public debt, projections, retail Tezaur/Fidelis, Eurobonds, BNR holders & LSEG curves."""
    metrics: dict[str, Any] = {}
    ds = cfg["local_sources"]["datasets"]

    # 1. Eurostat quarterly debt by instruments
    eu_debt = pd.read_csv(ds["debt_eurostat_quarterly_csv"]["resolved_path"])
    eu_debt.to_csv(PROCESSED_DIR / "debt_quarterly_esa.csv", index=False)
    time_col = next((c for c in ["TIME_PERIOD", "time", "period", "quarter"] if c in eu_debt.columns), None)
    metrics["debt_quarterly_esa.csv"] = {
        "rows": int(len(eu_debt)),
        "cols": list(eu_debt.columns),
        "first": str(eu_debt[time_col].min()) if time_col else None,
        "last": str(eu_debt[time_col].max()) if time_col else None,
    }

    # 2. MF Debt Service Projections 2026-2035
    proj = pd.read_csv(ds["debt_service_projections"]["resolved_path"])
    proj["value_num"] = pd.to_numeric(proj["value"], errors="coerce")
    proj.to_csv(PROCESSED_DIR / "debt_service_projections_2026_2035.csv", index=False)
    metrics["debt_service_projections_2026_2035.csv"] = {
        "rows": int(len(proj)),
        "as_of_dates": sorted(proj["as_of_date"].dropna().astype(str).unique().tolist())[-5:],
        "forecast_years": sorted(proj["forecast_year"].dropna().astype(str).unique().tolist()),
        "dimensions": sorted(proj["classification_dimension"].dropna().astype(str).unique().tolist()),
    }

    # 3. Retail Tezaur & Fidelis subscriptions
    ret = pd.read_csv(ds["retail_tezaur_fidelis"]["resolved_path"])
    ret["subscribed_amount_num"] = pd.to_numeric(ret["subscribed_amount"], errors="coerce")
    ret.to_csv(PROCESSED_DIR / "financing_retail_tezaur_fidelis.csv", index=False)
    metrics["financing_retail_tezaur_fidelis.csv"] = {
        "rows": int(len(ret)),
        "programs": ret["program"].value_counts(dropna=False).to_dict() if "program" in ret.columns else {},
        "years": sorted(ret["year_source"].dropna().astype(str).unique().tolist()) if "year_source" in ret.columns else [],
    }

    # 4. Eurobonds issuance & reopenings
    eb = pd.read_csv(ds["eurobonds_issuance"]["resolved_path"])
    eb.to_csv(PROCESSED_DIR / "financing_eurobonds.csv", index=False)
    metrics["financing_eurobonds.csv"] = {
        "rows": int(len(eb)),
        "currencies": eb["currency"].value_counts(dropna=False).to_dict() if "currency" in eb.columns else {},
        "last_event_date": str(eb["event_date"].dropna().astype(str).max()) if "event_date" in eb.columns else None,
    }

    # 5. BNR quarterly debt holders
    hold = pd.read_csv(ds["debt_holders_bnr"]["resolved_path"])
    hold.to_csv(PROCESSED_DIR / "debt_holders_bnr.csv", index=False)
    metrics["debt_holders_bnr.csv"] = {
        "rows": int(len(hold)),
        "cols": int(len(hold.columns)),
        "first_period": str(hold["period"].iloc[0]),
        "last_period": str(hold["period"].iloc[-1]),
    }

    # 6. Check Treasury buffer / cash reserve mentions in rapoarte_lunare_celule.csv & strategii_celule.csv
    buffer_hits: dict[str, int] = {}
    for key in ("debt_monthly_reports_cells", "debt_strategies_cells"):
        p = ds[key]["resolved_path"]
        hits = 0
        sample_vals: list[str] = []
        for chunk in pd.read_csv(p, chunksize=50000, dtype=str, on_bad_lines="skip"):
            text_series = chunk.fillna("").agg(" ".join, axis=1)
            mask = text_series.str.contains(r"(buffer|rezerva valutara|rezervă valutară)", case=False, regex=True)
            if mask.any():
                hits += int(mask.sum())
                if len(sample_vals) < 5:
                    sample_vals.extend(text_series[mask].head(5 - len(sample_vals)).tolist())
        buffer_hits[key] = hits
        if sample_vals:
            metrics[f"{key}_buffer_samples"] = [s[:220] for s in sample_vals]
    metrics["treasury_buffer_keyword_hits"] = buffer_hits

    # 7. LSEG RON benchmarks & Eurobond coverage summary
    ron_bmk = pd.read_csv(ds["ron_benchmarks_daily"]["resolved_path"], nrows=5)
    eb_cov = pd.read_csv(ds["fixed_income_coverage"]["resolved_path"])
    metrics["lseg_fixed_income"] = {
        "ron_benchmark_cols": list(ron_bmk.columns),
        "eurobond_coverage_rows": int(len(eb_cov)),
        "eurobond_last_obs": str(eb_cov["last"].dropna().max()) if "last" in eb_cov.columns else None,
    }

    return metrics


def ingest_banking_and_external(cfg: dict[str, Any]) -> dict[str, Any]:
    """Ingest Banking Sector and External Sector catalogs & summary tables."""
    metrics: dict[str, Any] = {}
    ds = cfg["local_sources"]["datasets"]

    # Banking Sector
    b_path = ds["banking_sector_xlsx"]["resolved_path"]
    b_cat = read_sheet_df(b_path, "Catalog", header_row=0)
    b_cat.to_csv(PROCESSED_DIR / "banking_sector_catalog.csv", index=False)

    b_ann = read_sheet_df(b_path, "Anual", header_row=0)
    b_ann.to_csv(PROCESSED_DIR / "banking_sector_annual.csv", index=False)

    b_mon = read_sheet_df(b_path, "Lunar", header_row=0)
    b_mon.to_csv(PROCESSED_DIR / "banking_sector_monthly.csv", index=False)

    gov_claim_cols = [
        c for c in b_mon.columns if re.search(r"(guvern|admin|stat|titlu|public)", c, re.IGNORECASE)
    ]
    metrics["banking_sector"] = {
        "catalog_rows": int(len(b_cat)),
        "annual_rows": int(len(b_ann)),
        "monthly_rows": int(len(b_mon)),
        "monthly_cols_count": int(len(b_mon.columns)),
        "gov_claim_matching_cols": gov_claim_cols[:20],
        "monthly_range": [str(b_mon.iloc[0, 0]), str(b_mon.iloc[-1, 0])] if len(b_mon) else [],
    }

    # External Sector
    e_path = ds["external_sector_xlsx"]["resolved_path"]
    e_cat = read_sheet_df(e_path, "Catalog", header_row=0)
    e_cat.to_csv(PROCESSED_DIR / "external_sector_catalog.csv", index=False)
    e_ann = read_sheet_df(e_path, "Anual", header_row=0)
    e_ann.to_csv(PROCESSED_DIR / "external_sector_annual.csv", index=False)
    metrics["external_sector"] = {
        "catalog_rows": int(len(e_cat)),
        "annual_rows": int(len(e_ann)),
        "annual_cols_count": int(len(e_ann.columns)),
    }
    return metrics


def main() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    cfg = load_config()

    audit: dict[str, Any] = {
        "bgc": ingest_bgc(cfg["local_sources"]["datasets"]["bgc_execution_xlsx"]["resolved_path"]),
        "macro": ingest_macro(cfg),
        "debt_and_financing": ingest_debt_and_financing(cfg),
        "banking_and_external": ingest_banking_and_external(cfg),
    }

    audit_path = PROCESSED_DIR / "phase1_audit_metrics.json"
    with open(audit_path, "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=2, ensure_ascii=False)

    print("Phase 1 ETL completed successfully.")
    print(f"Audit metrics saved to: {audit_path}")
    for k, v in audit.items():
        print(f"  [{k}] keys: {list(v.keys())}")


if __name__ == "__main__":
    main()
