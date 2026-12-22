"""Ingest EUR IRS, USD OIS SOFR, and Sovereign CDS benchmarks from Google Drive Fixed Income."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent.parent
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
FI_ROOT = Path("/Users/adicodirlasu/Library/CloudStorage/GoogleDrive-adicodirlasu@gmail.com/My Drive/AI/Data/Fixed Income")


def _pick_mid(df: pd.DataFrame, mid_col: str, bid_col: str, ask_col: str) -> pd.Series:
    mid = pd.to_numeric(df[mid_col], errors="coerce") if mid_col in df.columns else pd.Series(np.nan, index=df.index)
    bid = pd.to_numeric(df[bid_col], errors="coerce") if bid_col in df.columns else pd.Series(np.nan, index=df.index)
    ask = pd.to_numeric(df[ask_col], errors="coerce") if ask_col in df.columns else pd.Series(np.nan, index=df.index)
    fallback = (bid + ask) / 2.0
    return mid.fillna(fallback).fillna(bid)


def main() -> None:
    # 1. EUR IRS 6M (5Y, 10Y)
    eur_irs = pd.read_csv(FI_ROOT / "curbe_swap/eur_irs_6m_daily.csv", usecols=["date", "tenor_years", "MID_PRICE", "BID", "ASK"], low_memory=False)
    eur_irs["val"] = _pick_mid(eur_irs, "MID_PRICE", "BID", "ASK")
    eur_piv = (
        eur_irs[eur_irs["tenor_years"].isin([5, 10])]
        .pivot_table(index="date", columns="tenor_years", values="val", aggfunc="mean")
        .rename(columns={5: "EUR_IRS_5Y", 10: "EUR_IRS_10Y"})
        .reset_index()
    )

    # 2. USD OIS SOFR (5Y, 10Y)
    usd_sofr = pd.read_csv(FI_ROOT / "curbe_swap/usd_ois_sofr_daily.csv", usecols=["date", "tenor_years", "MID_PRICE", "BID", "ASK"], low_memory=False)
    usd_sofr["val"] = _pick_mid(usd_sofr, "MID_PRICE", "BID", "ASK")
    usd_piv = (
        usd_sofr[usd_sofr["tenor_years"].isin([5, 10])]
        .pivot_table(index="date", columns="tenor_years", values="val", aggfunc="mean")
        .rename(columns={5: "USD_SOFR_5Y", 10: "USD_SOFR_10Y"})
        .reset_index()
    )

    # 3. Sovereign CDS 5Y (Romania + CEE Peers)
    cds = pd.read_csv(FI_ROOT / "cds/cds_sovereign_usd_daily.csv", usecols=["date", "country", "tenor_years", "MID_SPREAD", "BID_SPREAD", "ASK_SPREAD"], low_memory=False)
    cds["val"] = _pick_mid(cds, "MID_SPREAD", "BID_SPREAD", "ASK_SPREAD")
    cds5 = cds[cds["tenor_years"] == 5].copy()
    ro_cds = cds5[cds5["country"] == "Romania"].groupby("date", as_index=False)["val"].mean().rename(columns={"val": "RO_CDS_5Y"})
    peers_cds = (
        cds5[cds5["country"].isin(["Hungary", "Poland", "Bulgaria"])]
        .groupby("date", as_index=False)["val"]
        .mean()
        .rename(columns={"val": "PEER_CEE_CDS_5Y_AVG"})
    )

    # 4. Merge with sovereign_curves_daily_full.csv
    curves = pd.read_csv(PROCESSED_DIR / "sovereign_curves_daily_full.csv", low_memory=False)
    df = curves.merge(eur_piv, left_on="Data", right_on="date", how="left").drop(columns=["date"], errors="ignore")
    df = df.merge(usd_piv, left_on="Data", right_on="date", how="left").drop(columns=["date"], errors="ignore")
    df = df.merge(ro_cds, left_on="Data", right_on="date", how="left").drop(columns=["date"], errors="ignore")
    df = df.merge(peers_cds, left_on="Data", right_on="date", how="left").drop(columns=["date"], errors="ignore")

    # Compute spreads in bps (yields are in % p.a., e.g. 5.5 -> *100 for bps)
    df["RO_EUR_10Y_ASW_BPS"] = (df["RO_YIELD_EUR_10Y"] - df["EUR_IRS_10Y"]) * 100.0
    df["RO_EUR_5Y_ASW_BPS"] = (df["RO_YIELD_EUR_5Y"] - df["EUR_IRS_5Y"]) * 100.0
    df["RO_USD_10Y_SOFR_BPS"] = (df["RO_YIELD_USD_10Y"] - df["USD_SOFR_10Y"]) * 100.0
    df["RO_RON_EUR_10Y_DIFF_BPS"] = (df["RO_YIELD_RON_10Y"] - df["RO_YIELD_EUR_10Y"]) * 100.0

    df.to_csv(PROCESSED_DIR / "spread_benchmarks_daily.csv", index=False)

    # Monthly and Quarterly aggregations
    df["Luna"] = df["Data"].str.slice(0, 7)
    dt = pd.to_datetime(df["Data"])
    df["Trimestru"] = dt.dt.year.astype(str) + "-Q" + dt.dt.quarter.astype(str)
    num_cols = [c for c in df.columns if c not in ("Data", "Luna", "Trimestru")]

    m_df = df.groupby("Luna", as_index=False)[num_cols].mean(numeric_only=True)
    m_df.to_csv(PROCESSED_DIR / "spread_benchmarks_monthly.csv", index=False)

    q_df = df.groupby("Trimestru", as_index=False)[num_cols].mean(numeric_only=True)
    q_df.to_csv(PROCESSED_DIR / "spread_benchmarks_quarterly.csv", index=False)

    # Print diagnostics including unit sanity checks
    recent = m_df.tail(3)[["Luna", "RO_YIELD_EUR_10Y", "EUR_IRS_10Y", "RO_EUR_10Y_ASW_BPS", "RO_CDS_5Y", "PEER_CEE_CDS_5Y_AVG"]]
    print("Recent monthly spread benchmarks:")
    print(recent.round(2).to_string(index=False))
    print(f"Saved daily ({len(df)}), monthly ({len(m_df)}), quarterly ({len(q_df)}) spread benchmark tables.")


if __name__ == "__main__":
    main()
