"""Phase 2 Calibration: Monthly seasonal profiles (2014-2025) & 2026 Full-Year Nowcast from 10M YTD."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

PROJECT_DIR = Path(__file__).resolve().parent.parent.parent
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
MACRO_CFG_PATH = PROJECT_DIR / "config" / "macro_baseline.yaml"

LINES = [
    "VENITURI",
    "CHELTUIELI",
    "TVA",
    "ACCIZE",
    "CONTRIBUTII",
    "IMPOZIT_VENIT",
    "IMPOZIT_PROFIT",
    "VEN_NEFISCALE",
    "PERSONAL",
    "BUNURI_SERVICII",
    "DOBANZI",
    "SUBVENTII",
    "ASISTENTA_SOCIALA",
    "CAPITAL",
]

GDP_2026_EST_MRON = 2_050_000.0  # Anchor midpoint (~2.037 - 2.086 mld RON CNSP/rectification)


def compute_weights(df_m: pd.DataFrame, years: list[int]) -> pd.DataFrame:
    sub = df_m[df_m["An"].isin(years)].copy()
    # Keep only complete 12-month years
    full_yrs = sub.groupby("An")["Luna_nr"].count()
    valid_yrs = full_yrs[full_yrs == 12].index
    sub = sub[sub["An"].isin(valid_yrs)].copy()

    rows = []
    for line in LINES:
        # Compute share within each year, then average across years
        ann = sub.groupby("An")[line].transform("sum")
        sub["share"] = np.where(ann.abs() > 1e-6, sub[line] / ann, np.nan)
        m_means = sub.groupby("Luna_nr")["share"].mean()
        # Normalize exactly to 1.0
        m_norm = m_means / m_means.sum()
        ytd_10m = float(m_norm.loc[1:10].sum())
        dec_share = float(m_norm.loc[12])
        row = {
            "line": line,
            "ytd_10m_share": ytd_10m,
            "dec_share": dec_share,
            "nov_dec_share": float(m_norm.loc[11:12].sum()),
        }
        for m in range(1, 13):
            row[f"m{m:02d}"] = float(m_norm.loc[m])
        rows.append(row)
    return pd.DataFrame(rows)


def _load_macro_gdp_by_year() -> dict[int, float]:
    """Load nominal GDP (mil. RON) per year from config/macro_baseline.yaml."""
    if not MACRO_CFG_PATH.exists():
        return {2026: GDP_2026_EST_MRON}
    with open(MACRO_CFG_PATH, encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    out: dict[int, float] = {}
    for yr, vals in (cfg.get("annual") or {}).items():
        if isinstance(vals, dict) and "nominal_gdp_mron" in vals:
            out[int(yr)] = float(vals["nominal_gdp_mron"])
    return out or {2026: GDP_2026_EST_MRON}


def _ytd_share_for_month(prof_df: pd.DataFrame, line: str, month_nr: int) -> float:
    row = prof_df.loc[prof_df["line"] == line].iloc[0]
    cols = [f"m{m:02d}" for m in range(1, month_nr + 1)]
    return float(row[cols].sum())


def compute_dynamic_ytd_nowcast(
    df_c: pd.DataFrame,
    prof_ex: pd.DataFrame,
    prof_rec: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Compute YTD seasonal full-year nowcast for the latest YYYY-MM in bgc_cumulat_cash.csv."""
    valid_months = sorted(
        m for m in df_c["Luna"].dropna().astype(str).unique() if len(m) == 7 and m[4] == "-"
    )
    if not valid_months:
        raise ValueError("No valid YYYY-MM rows found in bgc_cumulat_cash.csv")

    latest_ym = valid_months[-1]
    latest_year = int(latest_ym[:4])
    latest_m = int(latest_ym[5:7])
    prev_ym = f"{latest_year - 1}-{latest_m:02d}"

    gdp_map = _load_macro_gdp_by_year()
    gdp_est = float(gdp_map.get(latest_year, gdp_map[max(gdp_map)]))

    ytd_cur = df_c[df_c["Luna"].astype(str) == latest_ym].iloc[0]
    has_prev = (df_c["Luna"].astype(str) == prev_ym).any()
    ytd_prev = df_c[df_c["Luna"].astype(str) == prev_ym].iloc[0] if has_prev else None

    nc_rows = []
    for line in LINES:
        cur_val = float(ytd_cur[line])
        prev_val = float(ytd_prev[line]) if ytd_prev is not None else np.nan
        yoy_pct = (
            ((cur_val / prev_val) - 1.0) * 100.0
            if ytd_prev is not None and abs(prev_val) > 1e-6
            else np.nan
        )
        sh_hist = _ytd_share_for_month(prof_ex, line, latest_m)
        sh_rec = _ytd_share_for_month(prof_rec, line, latest_m)
        nc_rows.append(
            {
                "line": line,
                "latest_ym": latest_ym,
                "ytd_cur_mron": cur_val,
                "yoy_pct": yoy_pct,
                "ytd_share_2014_2025": sh_hist,
                "ytd_share_2022_2025": sh_rec,
                "nowcast_hist_mron": cur_val / sh_hist,
                "nowcast_recent_mron": cur_val / sh_rec,
            }
        )

    nc_df = pd.DataFrame(nc_rows)
    ven_row = nc_df[nc_df["line"] == "VENITURI"].iloc[0]
    che_row = nc_df[nc_df["line"] == "CHELTUIELI"].iloc[0]
    sold_cur = float(ytd_cur["SOLD"])
    sold_prev = float(ytd_prev["SOLD"]) if ytd_prev is not None else np.nan
    sold_yoy = (
        ((sold_cur / sold_prev) - 1.0) * 100.0
        if ytd_prev is not None and abs(sold_prev) > 1e-6
        else np.nan
    )
    nc_df = pd.concat(
        [
            nc_df,
            pd.DataFrame(
                [
                    {
                        "line": "SOLD",
                        "latest_ym": latest_ym,
                        "ytd_cur_mron": sold_cur,
                        "yoy_pct": sold_yoy,
                        "ytd_share_2014_2025": np.nan,
                        "ytd_share_2022_2025": np.nan,
                        "nowcast_hist_mron": ven_row["nowcast_hist_mron"] - che_row["nowcast_hist_mron"],
                        "nowcast_recent_mron": ven_row["nowcast_recent_mron"] - che_row["nowcast_recent_mron"],
                    }
                ]
            ),
        ],
        ignore_index=True,
    )
    nc_df["nowcast_hist_pct_gdp"] = (nc_df["nowcast_hist_mron"] / gdp_est) * 100.0
    nc_df["nowcast_recent_pct_gdp"] = (nc_df["nowcast_recent_mron"] / gdp_est) * 100.0

    rec_map = nc_df.set_index("line")["nowcast_recent_mron"].to_dict()
    sold_check = abs((rec_map["VENITURI"] - rec_map["CHELTUIELI"]) - rec_map["SOLD"])
    meta = {
        "latest_ym": latest_ym,
        "latest_year": latest_year,
        "latest_month_nr": latest_m,
        "prev_ym": prev_ym if has_prev else None,
        "nominal_gdp_ref_mron": gdp_est,
        "sold_identity_diff_mron": round(float(sold_check), 9),
        "nowcast_recent_mron": {k: round(float(v), 2) for k, v in rec_map.items()},
        "nowcast_recent_pct_gdp": {
            r["line"]: round(float(r["nowcast_recent_pct_gdp"]), 3) for _, r in nc_df.iterrows()
        },
    }
    return nc_df, meta


def main() -> None:
    df_m = pd.read_csv(PROCESSED_DIR / "bgc_monthly_cash.csv")
    df_c = pd.read_csv(PROCESSED_DIR / "bgc_cumulat_cash.csv")

    df_m["An"] = df_m["Luna"].str.slice(0, 4).astype(int)
    df_m["Luna_nr"] = df_m["Luna"].str.slice(5, 7).astype(int)

    years_ex_covid = [y for y in range(2014, 2026) if y != 2020]
    years_recent = [2022, 2023, 2024, 2025]

    prof_ex = compute_weights(df_m, years_ex_covid)
    prof_ex["regime"] = "2014_2025_excl_2020"
    prof_rec = compute_weights(df_m, years_recent)
    prof_rec["regime"] = "2022_2025_recent"

    profiles = pd.concat([prof_ex, prof_rec], ignore_index=True)
    profiles.to_csv(PROCESSED_DIR / "seasonal_profiles_monthly.csv", index=False)

    # Dynamic latest YTD full-year nowcast (used by monthly refresh & reports)
    dyn_df, dyn_meta = compute_dynamic_ytd_nowcast(df_c, prof_ex, prof_rec)
    dyn_df.to_csv(PROCESSED_DIR / "nowcast_latest_ytd.csv", index=False)
    with open(PROCESSED_DIR / "nowcast_latest_meta.json", "w", encoding="utf-8") as fh:
        json.dump(dyn_meta, fh, indent=2, ensure_ascii=False)

    # Legacy 2026-10 anchor nowcast (preserved when 2026-10 exists for regression tests)
    if (df_c["Luna"] == "2026-10").any() and (df_c["Luna"] == "2025-10").any():
        ytd_2026 = df_c[df_c["Luna"] == "2026-10"].iloc[0]
        ytd_2025 = df_c[df_c["Luna"] == "2025-10"].iloc[0]

        nc_rows = []
        for line in LINES:
            y26_10m = float(ytd_2026[line])
            y25_10m = float(ytd_2025[line])
            yoy_10m_pct = ((y26_10m / y25_10m) - 1.0) * 100.0 if abs(y25_10m) > 1e-6 else np.nan
            sh_hist = float(prof_ex.loc[prof_ex["line"] == line, "ytd_10m_share"].iloc[0])
            sh_rec = float(prof_rec.loc[prof_rec["line"] == line, "ytd_10m_share"].iloc[0])
            nc_rows.append({
                "line": line,
                "ytd_2026_10m_mron": y26_10m,
                "yoy_10m_pct": yoy_10m_pct,
                "ytd_10m_share_2014_2025": sh_hist,
                "ytd_10m_share_2022_2025": sh_rec,
                "nowcast_2026_hist_mron": y26_10m / sh_hist,
                "nowcast_2026_recent_mron": y26_10m / sh_rec,
            })

        nc_df = pd.DataFrame(nc_rows)
        ven_row = nc_df[nc_df["line"] == "VENITURI"].iloc[0]
        che_row = nc_df[nc_df["line"] == "CHELTUIELI"].iloc[0]
        sold_ytd26 = float(ytd_2026["SOLD"])
        sold_hist = ven_row["nowcast_2026_hist_mron"] - che_row["nowcast_2026_hist_mron"]
        sold_rec = ven_row["nowcast_2026_recent_mron"] - che_row["nowcast_2026_recent_mron"]
        nc_df = pd.concat([
            nc_df,
            pd.DataFrame([{
                "line": "SOLD",
                "ytd_2026_10m_mron": sold_ytd26,
                "yoy_10m_pct": ((sold_ytd26 / float(ytd_2025["SOLD"])) - 1.0) * 100.0,
                "ytd_10m_share_2014_2025": np.nan,
                "ytd_10m_share_2022_2025": np.nan,
                "nowcast_2026_hist_mron": sold_hist,
                "nowcast_2026_recent_mron": sold_rec,
            }])
        ], ignore_index=True)
        nc_df["nowcast_2026_hist_pct_gdp"] = (nc_df["nowcast_2026_hist_mron"] / GDP_2026_EST_MRON) * 100.0
        nc_df["nowcast_2026_recent_pct_gdp"] = (nc_df["nowcast_2026_recent_mron"] / GDP_2026_EST_MRON) * 100.0
        nc_df.to_csv(PROCESSED_DIR / "nowcast_2026_from_10m.csv", index=False)

    print(f"Seasonality & Dynamic YTD Nowcast ({dyn_meta['latest_ym']}) completed:")
    print(dyn_df[["line", "ytd_cur_mron", "yoy_pct", "nowcast_recent_mron", "nowcast_recent_pct_gdp"]].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
