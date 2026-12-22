"""Phase 1b ETL pipeline: integrates 'Date suport buget' and Fixed Income datasets,
and builds the master annual panel (2006-2025) ready for Phase 2 calibration.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

PROJECT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_DIR))

CONFIG_PATH = PROJECT_DIR / "config" / "data_sources.yaml"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"


def load_config() -> dict[str, Any]:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    gd_root = cfg["local_sources"]["google_drive_root"]
    bs_root = cfg["local_sources"]["budget_support_root"]
    od_root = cfg["local_sources"]["onedrive_macro_root"]
    for _, meta in cfg["local_sources"]["datasets"].items():
        p = (
            meta["path"]
            .replace("${google_drive_root}", gd_root)
            .replace("${budget_support_root}", bs_root)
            .replace("${onedrive_macro_root}", od_root)
        )
        meta["resolved_path"] = p
    return cfg


def ingest_eurostat_and_ebe(cfg: dict[str, Any]) -> dict[str, Any]:
    """Ingest ESA annual/quarterly, EDP, COFOG, and EBE (nasa_10_nf_tr)."""
    metrics: dict[str, Any] = {}
    ds = cfg["local_sources"]["datasets"]

    # 1. gov_10a_main (S13 annual ESA)
    gmain = pd.read_csv(ds["eurostat_gov_10a_main"]["resolved_path"], low_memory=False)
    gmain["time"] = pd.to_numeric(gmain["time"], errors="coerce")
    gmain["value"] = pd.to_numeric(gmain["value"], errors="coerce")
    items_main = [
        "TR", "TE", "B9", "D2REC", "D211REC", "D5REC", "D51A_C1REC", "D51B_C2REC",
        "D61REC", "D4REC", "D74REC_S212", "D92REC",
        "D1PAY", "P2", "D41PAY", "D3PAY", "D62PAY", "P51G", "P3",
    ]
    sub_m = gmain[
        (gmain["sector"] == "S13")
        & (gmain["unit"].isin(["MIO_NAC", "PC_GDP"]))
        & (gmain["na_item"].isin(items_main))
    ].copy()
    piv_mnac = (
        sub_m[sub_m["unit"] == "MIO_NAC"]
        .pivot_table(index="time", columns="na_item", values="value", aggfunc="first")
        .add_prefix("ESA_")
        .add_suffix("_MRON")
    )
    piv_gdp = (
        sub_m[sub_m["unit"] == "PC_GDP"]
        .pivot_table(index="time", columns="na_item", values="value", aggfunc="first")
        .add_prefix("ESA_")
        .add_suffix("_PCT_GDP")
    )
    esa_ann = pd.concat([piv_mnac, piv_gdp], axis=1).reset_index().rename(columns={"time": "An"})
    esa_ann["An"] = esa_ann["An"].astype(int)
    esa_ann = esa_ann.sort_values("An")
    esa_ann.to_csv(PROCESSED_DIR / "esa_annual_s13.csv", index=False)
    metrics["esa_annual_s13.csv"] = {
        "rows": int(len(esa_ann)),
        "first_year": int(esa_ann["An"].min()),
        "last_year": int(esa_ann["An"].max()),
        "cols": int(len(esa_ann.columns)),
    }

    # 2. gov_10dd_edpt1 (EDP deficit, debt, GDP)
    edp = pd.read_csv(ds["eurostat_gov_10dd_edpt1"]["resolved_path"], low_memory=False)
    edp["time"] = pd.to_numeric(edp["time"], errors="coerce")
    edp["value"] = pd.to_numeric(edp["value"], errors="coerce")
    s13_edp = edp[(edp["sector"] == "S13") & (edp["unit"].isin(["MIO_NAC", "PC_GDP"])) & (edp["na_item"].isin(["B9", "GD", "D41PAY", "P51G"]))]
    s1_gdp = edp[(edp["sector"] == "S1") & (edp["unit"] == "MIO_NAC") & (edp["na_item"] == "B1GQ")]
    p1 = s13_edp[s13_edp["unit"] == "MIO_NAC"].pivot_table(index="time", columns="na_item", values="value", aggfunc="first").add_prefix("EDP_").add_suffix("_MRON")
    p2 = s13_edp[s13_edp["unit"] == "PC_GDP"].pivot_table(index="time", columns="na_item", values="value", aggfunc="first").add_prefix("EDP_").add_suffix("_PCT_GDP")
    p3 = s1_gdp.pivot_table(index="time", columns="na_item", values="value", aggfunc="first").rename(columns={"B1GQ": "ESA_GDP_MRON"})
    edp_ann = pd.concat([p1, p2, p3], axis=1).reset_index().rename(columns={"time": "An"})
    edp_ann["An"] = edp_ann["An"].astype(int)
    edp_ann = edp_ann.sort_values("An")
    edp_ann.to_csv(PROCESSED_DIR / "edp_annual_deficit_debt.csv", index=False)
    metrics["edp_annual_deficit_debt.csv"] = {
        "rows": int(len(edp_ann)),
        "first_year": int(edp_ann["An"].min()),
        "last_year": int(edp_ann["An"].max()),
        "latest_2025": {
            c: float(edp_ann.loc[edp_ann["An"] == 2025, c].iloc[0])
            for c in ["EDP_B9_PCT_GDP", "EDP_GD_PCT_GDP", "EDP_B9_MRON", "EDP_GD_MRON", "ESA_GDP_MRON"]
            if c in edp_ann.columns and not edp_ann[edp_ann["An"] == 2025].empty
        },
    }

    # 3. gov_10q_ggnfa (Quarterly ESA S13)
    qesa = pd.read_csv(ds["eurostat_gov_10q_ggnfa"]["resolved_path"], low_memory=False)
    qesa["value"] = pd.to_numeric(qesa["value"], errors="coerce")
    q_sub = qesa[(qesa["sector"] == "S13") & (qesa["unit"] == "MIO_NAC") & (qesa["s_adj"] == "NSA")]
    q_piv = q_sub.pivot_table(index="time", columns="na_item", values="value", aggfunc="first").reset_index().rename(columns={"time": "Trimestru"})
    q_piv = q_piv.sort_values("Trimestru")
    q_piv.to_csv(PROCESSED_DIR / "esa_quarterly_s13.csv", index=False)
    metrics["esa_quarterly_s13.csv"] = {
        "rows": int(len(q_piv)),
        "cols": int(len(q_piv.columns)),
        "first_quarter": str(q_piv["Trimestru"].iloc[0]),
        "last_quarter": str(q_piv["Trimestru"].iloc[-1]),
    }

    # 4. gov_10a_exp (COFOG S13)
    cof = pd.read_csv(ds["eurostat_gov_10a_exp"]["resolved_path"], low_memory=False)
    cof["time"] = pd.to_numeric(cof["time"], errors="coerce")
    cof["value"] = pd.to_numeric(cof["value"], errors="coerce")
    top_divs = ["TOTAL", "GF01", "GF02", "GF03", "GF04", "GF05", "GF06", "GF07", "GF08", "GF09", "GF10"]
    c_sub = cof[(cof["sector"] == "S13") & (cof["na_item"] == "TE") & (cof["cofog99"].isin(top_divs)) & (cof["unit"].isin(["MIO_NAC", "PC_GDP"]))]
    cp1 = c_sub[c_sub["unit"] == "MIO_NAC"].pivot_table(index="time", columns="cofog99", values="value", aggfunc="first").add_prefix("COFOG_").add_suffix("_MRON")
    cp2 = c_sub[c_sub["unit"] == "PC_GDP"].pivot_table(index="time", columns="cofog99", values="value", aggfunc="first").add_prefix("COFOG_").add_suffix("_PCT_GDP")
    cof_out = pd.concat([cp1, cp2], axis=1).reset_index().rename(columns={"time": "An"})
    cof_out["An"] = cof_out["An"].astype(int)
    cof_out = cof_out.sort_values("An")
    cof_out.to_csv(PROCESSED_DIR / "cofog_annual_s13.csv", index=False)
    metrics["cofog_annual_s13.csv"] = {
        "rows": int(len(cof_out)),
        "first_year": int(cof_out["An"].min()),
        "last_year": int(cof_out["An"].max()),
    }

    # 5. nasa_10_nf_tr (EBE / Gross Operating Surplus)
    nasa = pd.read_csv(ds["eurostat_nasa_10_nf_tr"]["resolved_path"], low_memory=False)
    nasa["time"] = pd.to_numeric(nasa["time"], errors="coerce")
    nasa["value"] = pd.to_numeric(nasa["value"], errors="coerce")
    n_sub = nasa[(nasa["unit"] == "CP_MNAC") & (nasa["direct"] == "PAID") & (nasa["na_item"].isin(["B2A3G", "B2G", "D1"])) & (nasa["sector"].isin(["S1", "S11", "S12"]))]
    n_piv = n_sub.pivot_table(index="time", columns=["na_item", "sector"], values="value", aggfunc="first")
    n_piv.columns = [f"NASA_{a}_{s}_MRON" for a, s in n_piv.columns]
    ebe_out = n_piv.reset_index().rename(columns={"time": "An"})
    ebe_out["An"] = ebe_out["An"].astype(int)
    ebe_out = ebe_out.sort_values("An")
    ebe_out.to_csv(PROCESSED_DIR / "ebe_annual_national.csv", index=False)
    metrics["ebe_annual_national.csv"] = {
        "rows": int(len(ebe_out)),
        "first_year": int(ebe_out["An"].min()),
        "last_year": int(ebe_out["An"].max()),
        "cols": list(ebe_out.columns),
    }

    return metrics


def ingest_ameco_fiscal_forecasts(cfg: dict[str, Any]) -> dict[str, Any]:
    """Ingest AMECO, Cash-ESA Bridge, Net Expenditure, PBSNTM ceilings, VAT Gap, DRM, CNSP."""
    metrics: dict[str, Any] = {}
    ds = cfg["local_sources"]["datasets"]

    # 1. AMECO
    am = pd.read_csv(ds["ameco_romania"]["resolved_path"])
    am["year"] = pd.to_numeric(am["year"], errors="coerce")
    am["value"] = pd.to_numeric(am["value"], errors="coerce")
    # Select canonical unit per variable to avoid multi-unit duplicates
    unit_rules = {
        "AVGDGP": "(Percentage of potential gross domestic product at constant prices)",
        "OVGD": "Mrd RON",
        "OVGDP": "Mrd RON",
        "UBLG": "(Percentage of GDP at current prices (excessive deficit procedure))",
        "UBLGAP": "(Percentage of potential GDP at current prices)",
        "UBLGAPS": "(Percentage of potential GDP at current prices)",
    }
    frames = []
    for var, u in unit_rules.items():
        s = am[(am["ameco_variable"] == var) & (am["unit"] == u)].set_index("year")["value"]
        s.name = f"AMECO_{var}"
        frames.append(s)
    am_out = pd.concat(frames, axis=1).reset_index().rename(columns={"year": "An"}).sort_values("An")
    am_out.to_csv(PROCESSED_DIR / "ameco_output_gap_cab.csv", index=False)
    metrics["ameco_output_gap_cab.csv"] = {
        "rows": int(len(am_out)),
        "first_year": int(am_out["An"].min()),
        "last_year": int(am_out["An"].max()),
    }

    # 2. Cash-ESA Bridge, EC Net Expenditure, PBSNTM Ceilings, DRM, VAT Gap
    for key, out_name in [
        ("edp_cash_esa_bridge", "cash_esa_bridge_edp.csv"),
        ("ce_net_expenditure_drm", "net_expenditure_ec_pbsntm.csv"),
        ("pbsntm_edp_ceilings", "pbsntm_edp_ceilings.csv"),
        ("fiscal_drm_inventory", "drm_measures_inventory.csv"),
        ("vat_compliance_gap", "vat_gap_annual.csv"),
    ]:
        df = pd.read_csv(ds[key]["resolved_path"])
        df.to_csv(PROCESSED_DIR / out_name, index=False)
        metrics[out_name] = {"rows": int(len(df)), "cols": list(df.columns)}

    # 3. CNSP vintages
    cnsp = pd.read_csv(ds["cnsp_macro_vintages"]["resolved_path"])
    cnsp.to_csv(PROCESSED_DIR / "cnsp_baseline_vintages.csv", index=False)
    latest_v = str(cnsp["vintage"].dropna().astype(str).max())
    cnsp_latest = cnsp[cnsp["vintage"].astype(str) == latest_v].copy()
    cnsp_latest.to_csv(PROCESSED_DIR / "cnsp_latest_vintage.csv", index=False)
    metrics["cnsp_baseline_vintages.csv"] = {
        "rows": int(len(cnsp)),
        "latest_vintage": latest_v,
        "latest_rows": int(len(cnsp_latest)),
    }

    return metrics


def ingest_labor_pensions_demographics(cfg: dict[str, Any]) -> dict[str, Any]:
    """Ingest gross payroll, public posts, pensions, Pillar II ASF, and EUROPOP2023."""
    metrics: dict[str, Any] = {}
    ds = cfg["local_sources"]["datasets"]

    # 1. Gross payroll monthly + annual aggregation
    gp = pd.read_csv(ds["ins_gross_payroll_monthly"]["resolved_path"])
    gp.to_csv(PROCESSED_DIR / "labor_gross_payroll_monthly.csv", index=False)
    gp["An"] = pd.to_numeric(gp["period"].str.slice(0, 4), errors="coerce")
    gp["months_cnt"] = 1
    gp_ann = (
        gp.groupby("An", as_index=False)
        .agg(
            EMPLOYEES_AVG=("salariati_sfarsit_luna_persoane", "mean"),
            AVG_GROSS_WAGE_RON=("salariu_brut_mediu_lei", "mean"),
            GROSS_PAYROLL_ANNUAL_MRON=("baza_salariala_bruta_proxy_lei", lambda x: x.sum() / 1e6),
            MONTHS_COVERED=("months_cnt", "sum"),
        )
    )
    gp_ann = gp_ann[gp_ann["MONTHS_COVERED"] == 12].copy()
    gp_ann.to_csv(PROCESSED_DIR / "labor_gross_payroll_annual.csv", index=False)
    metrics["labor_gross_payroll"] = {
        "monthly_rows": int(len(gp)),
        "monthly_range": [str(gp["period"].iloc[0]), str(gp["period"].iloc[-1])],
        "annual_full_years": [int(y) for y in gp_ann["An"].tolist()],
    }

    # 2. Public sector occupied posts
    posts = pd.read_csv(ds["mf_public_posts_monthly"]["resolved_path"])
    posts.to_csv(PROCESSED_DIR / "public_sector_posts_monthly.csv", index=False)
    metrics["public_sector_posts_monthly.csv"] = {
        "rows": int(len(posts)),
        "range": [str(posts["month"].min()), str(posts["month"].max())],
    }

    # 3. Pensions summary (INS PNS101A + CNPP monthly + CNPP republished + BASS params)
    pns = pd.read_csv(ds["ins_pensioners_annual"]["resolved_path"])
    pns.to_csv(PROCESSED_DIR / "pensions_ins_annual.csv", index=False)
    cnpp_m = pd.read_csv(ds["cnpp_pensioners_monthly"]["resolved_path"], low_memory=False)
    cnpp_rep = pd.read_csv(ds["cnpp_totals_republished"]["resolved_path"])
    cnpp_bass = pd.read_csv(ds["cnpp_bass_parameters"]["resolved_path"])
    cnpp_rep.to_csv(PROCESSED_DIR / "pensions_cnpp_republished.csv", index=False)
    cnpp_bass.to_csv(PROCESSED_DIR / "pensions_bass_parameters.csv", index=False)

    # Extract national total pensioner series from CNPP monthly (rows where category contains TOTAL and table == 'bass' or 'total')
    cnpp_tot = cnpp_m[cnpp_m["category"].astype(str).str.contains("TOTAL", case=False, na=False)].copy()
    cnpp_tot.to_csv(PROCESSED_DIR / "pensions_cnpp_totals_monthly.csv", index=False)
    metrics["pensions"] = {
        "ins_pns101a_rows": int(len(pns)),
        "cnpp_monthly_rows": int(len(cnpp_m)),
        "cnpp_republished_rows": int(len(cnpp_rep)),
        "cnpp_bass_params_rows": int(len(cnpp_bass)),
    }

    # 4. Pillar II ASF
    p2 = pd.read_csv(ds["asf_pillar2_portfolio"]["resolved_path"])
    p2.to_csv(PROCESSED_DIR / "pillar2_asf_monthly.csv", index=False)
    p2["An"] = pd.to_numeric(p2["month"].str.slice(0, 4), errors="coerce")
    p2_ann = (
        p2.groupby("An", as_index=False)
        .agg(
            PILLAR2_ACTIVE_END_MRON=("active_total_lei", lambda x: x.dropna().iloc[-1] / 1e6 if x.notna().any() else np.nan),
            PILLAR2_GOV_BONDS_MRON=("titluri_stat_lei", lambda x: x.dropna().iloc[-1] / 1e6 if x.notna().any() else np.nan),
            PILLAR2_GOV_SHARE_PCT=("pondere_titluri_stat_pct", lambda x: x.dropna().iloc[-1] if x.notna().any() else np.nan),
            PILLAR2_TRANSFERS_MRON=("viramente_brute_lei", lambda x: x.sum() / 1e6 if x.notna().any() else np.nan),
        )
    )
    p2_ann.to_csv(PROCESSED_DIR / "pillar2_asf_annual.csv", index=False)
    metrics["pillar2_asf"] = {
        "monthly_rows": int(len(p2)),
        "range": [str(p2["month"].min()), str(p2["month"].max())],
        "annual_rows": int(len(p2_ann)),
    }

    # 5. Demographics EUROPOP2023 (proj_23np)
    proj = pd.read_csv(ds["eurostat_proj_23np"]["resolved_path"], low_memory=False)
    proj["time"] = pd.to_numeric(proj["time"], errors="coerce")
    proj["value"] = pd.to_numeric(proj["value"], errors="coerce")
    pt = proj[(proj["sex"] == "T") & (proj["time"].between(2022, 2045))].copy()
    ages_0_14 = ["Y_LT1"] + [f"Y{i}" for i in range(1, 15)]
    ages_65_plus = [f"Y{i}" for i in range(65, 100)] + ["Y_GE100"]

    tot = pt[pt["age"] == "TOTAL"].set_index("time")["value"]
    w15_64 = pt[pt["age"] == "Y15-64"].set_index("time")["value"]
    c0_14 = pt[pt["age"].isin(ages_0_14)].groupby("time")["value"].sum()
    c65p = pt[pt["age"].isin(ages_65_plus)].groupby("time")["value"].sum()

    demo = pd.DataFrame({
        "An": tot.index.astype(int),
        "POP_TOTAL": tot.values,
        "POP_0_14": c0_14.reindex(tot.index).values,
        "POP_15_64": w15_64.reindex(tot.index).values,
        "POP_65_PLUS": c65p.reindex(tot.index).values,
    })
    demo["OLD_AGE_DEPENDENCY_PCT"] = (demo["POP_65_PLUS"] / demo["POP_15_64"]) * 100.0
    demo["COHORT_SUM_DIFF"] = (demo["POP_0_14"] + demo["POP_15_64"] + demo["POP_65_PLUS"]) - demo["POP_TOTAL"]
    demo.to_csv(PROCESSED_DIR / "demographics_cohorts_2022_2045.csv", index=False)
    metrics["demographics_cohorts_2022_2045.csv"] = {
        "rows": int(len(demo)),
        "max_abs_cohort_diff": float(demo["COHORT_SUM_DIFF"].abs().max()),
    }

    return metrics


def ingest_eu_funds_and_financing(cfg: dict[str, Any]) -> dict[str, Any]:
    """Ingest EU funds (PNRR/SAFE & Cohesion), merge EUR/USD curves, check Fixed Income."""
    metrics: dict[str, Any] = {}
    ds = cfg["local_sources"]["datasets"]

    # 1. PNRR & SAFE calendar
    pnrr = pd.read_csv(ds["eu_pnrr_safe_calendar"]["resolved_path"])
    pnrr.to_csv(PROCESSED_DIR / "eu_funds_pnrr_safe.csv", index=False)
    metrics["eu_funds_pnrr_safe.csv"] = {"rows": int(len(pnrr))}

    # 2. Cohesion cumulative annual by fund
    coh = pd.read_csv(ds["eu_cohesion_cumulative"]["resolved_path"])
    coh_ann = (
        coh.groupby(["year", "fund"], as_index=False)
        .agg(
            planned_eu_amt=("actual_plan_eu_amt_latest_adop", "sum"),
            total_net_payments=("total_net_payments", "sum"),
            net_pre_financing=("net_pre_financing", "sum"),
            net_interim_payments=("net_interim_payments", "sum"),
        )
    )
    coh_ann.to_csv(PROCESSED_DIR / "eu_funds_cohesion_annual.csv", index=False)
    metrics["eu_funds_cohesion_annual.csv"] = {
        "rows": int(len(coh_ann)),
        "years": sorted(coh_ann["year"].unique().tolist()),
    }

    # 3. Merge RON daily financial with EUR & USD sovereign curves
    daily_ron = pd.read_csv(ds["macro_daily_csv"]["resolved_path"])
    eur_usd = pd.read_csv(ds["sovereign_eur_usd_curves_daily"]["resolved_path"])
    eur_usd_cols = [c for c in eur_usd.columns if c != "date"]
    daily_base = daily_ron.drop(columns=[c for c in eur_usd_cols if c in daily_ron.columns], errors="ignore")
    merged = daily_base.merge(eur_usd, left_on="Data", right_on="date", how="outer")
    merged["Data"] = merged["Data"].fillna(merged["date"])
    merged = merged.drop(columns=["date"]).sort_values("Data").reset_index(drop=True)
    merged.to_csv(PROCESSED_DIR / "sovereign_curves_daily_full.csv", index=False)

    merged["Luna"] = merged["Data"].str.slice(0, 7)
    num_cols = [c for c in merged.columns if c not in ("Data", "Luna")]
    monthly_curves = merged.groupby("Luna", as_index=False)[num_cols].mean(numeric_only=True)
    monthly_curves.to_csv(PROCESSED_DIR / "sovereign_curves_monthly_full.csv", index=False)

    metrics["sovereign_curves_daily_full.csv"] = {
        "rows": int(len(merged)),
        "first_date": str(merged["Data"].iloc[0]),
        "last_date": str(merged["Data"].iloc[-1]),
        "non_null_eur_10y": int(merged["RO_YIELD_EUR_10Y"].notna().sum()),
        "non_null_usd_10y": int(merged["RO_YIELD_USD_10Y"].notna().sum()),
        "non_null_ron_10y": int(merged["RO_YIELD_RON_10Y"].notna().sum()),
    }

    # 4. Treasury buffer public anchors
    buf = pd.read_csv(ds["treasury_buffer_observations"]["resolved_path"])
    buf.to_csv(PROCESSED_DIR / "treasury_buffer_anchors.csv", index=False)
    metrics["treasury_buffer_anchors.csv"] = {"rows": int(len(buf))}

    # 5. Inspect Fixed Income benchmark availability (CDS & Swaps)
    fi_root = Path(cfg["local_sources"]["google_drive_root"]) / "Fixed Income"
    fi_summary: dict[str, Any] = {}
    for label, rel in [
        ("cds_sovereign", "cds/cds_sovereign_usd_daily.csv"),
        ("eur_irs_6m", "curbe_swap/eur_irs_6m_daily.csv"),
        ("usd_ois_sofr", "curbe_swap/usd_ois_sofr_daily.csv"),
        ("ron_irs_3m", "curbe_swap/ron_irs_3m_icap_daily.csv"),
    ]:
        fp = fi_root / rel
        if fp.exists():
            df_fi = pd.read_csv(fp, nrows=5)
            row_cnt = sum(1 for _ in open(fp, encoding="utf-8", errors="ignore")) - 1
            fi_summary[label] = {"rows": row_cnt, "cols": list(df_fi.columns)[:12]}
    metrics["fixed_income_benchmarks"] = fi_summary

    return metrics


def build_master_annual_panel() -> dict[str, Any]:
    """Assemble master_annual_panel_2006_2025.csv from processed tables."""
    bgc = pd.read_csv(PROCESSED_DIR / "bgc_annual_cash.csv")
    esa = pd.read_csv(PROCESSED_DIR / "esa_annual_s13.csv")
    edp = pd.read_csv(PROCESSED_DIR / "edp_annual_deficit_debt.csv")
    ameco = pd.read_csv(PROCESSED_DIR / "ameco_output_gap_cab.csv")
    gdp = pd.read_csv(PROCESSED_DIR / "macro_annual_gdp.csv")
    ebe = pd.read_csv(PROCESSED_DIR / "ebe_annual_national.csv")
    pay = pd.read_csv(PROCESSED_DIR / "labor_gross_payroll_annual.csv")
    macro_m = pd.read_csv(PROCESSED_DIR / "macro_monthly.csv")
    curves_m = pd.read_csv(PROCESSED_DIR / "sovereign_curves_monthly_full.csv")
    vat = pd.read_csv(PROCESSED_DIR / "vat_gap_annual.csv")
    p2 = pd.read_csv(PROCESSED_DIR / "pillar2_asf_annual.csv")

    # Annual averages from monthly macro and sovereign curves
    macro_m["An"] = pd.to_numeric(macro_m["Luna"].str.slice(0, 4), errors="coerce")
    mac_ann = (
        macro_m.groupby("An", as_index=False)
        .agg(
            CPI_YOY_AVG=("RO_CPI_YOY", "mean"),
            HICP_YOY_AVG=("RO_HICP", "mean"),
            NET_WAGE_AVG=("RO_NET_WAGE", "mean"),
            EURRON_AVG=("EURRON", "mean"),
            ROBOR_3M_AVG=("ROBOR_3M", "mean"),
            UNEMPLOYMENT_SA_AVG=("RO_UNEMPLOYMENT_SA", "mean"),
        )
    )
    curves_m["An"] = pd.to_numeric(curves_m["Luna"].str.slice(0, 4), errors="coerce")
    cur_ann = (
        curves_m.groupby("An", as_index=False)
        .agg(
            RO_YIELD_RON_10Y_AVG=("RO_YIELD_RON_10Y", "mean"),
            RO_YIELD_EUR_10Y_AVG=("RO_YIELD_EUR_10Y", "mean"),
            RO_YIELD_USD_10Y_AVG=("RO_YIELD_USD_10Y", "mean"),
        )
    )

    panel = bgc.drop(columns=["SOLD_CALC", "SOLD_DIFF"], errors="ignore").copy()
    panel = panel.merge(
        esa[["An", "ESA_TR_MRON", "ESA_TE_MRON", "ESA_B9_MRON", "ESA_B9_PCT_GDP",
             "ESA_D211REC_MRON", "ESA_D5REC_MRON", "ESA_D61REC_MRON", "ESA_D1PAY_MRON",
             "ESA_D41PAY_MRON", "ESA_D62PAY_MRON", "ESA_P51G_MRON"]],
        on="An",
        how="left",
    )
    panel = panel.merge(
        edp[["An", "EDP_B9_MRON", "EDP_B9_PCT_GDP", "EDP_GD_MRON", "EDP_GD_PCT_GDP", "ESA_GDP_MRON"]],
        on="An",
        how="left",
    )
    panel = panel.merge(
        ameco[["An", "AMECO_AVGDGP", "AMECO_OVGD", "AMECO_OVGDP", "AMECO_UBLG", "AMECO_UBLGAP", "AMECO_UBLGAPS"]],
        on="An",
        how="left",
    )
    panel = panel.merge(
        gdp[[c for c in ["An", "Q_NSA_NOM_GDP", "Q_NSA_NOM_HH_CONS", "Q_NSA_NOM_GFCF", "REAL_GDP_GROWTH_PCT", "GDP_DEFLATOR_PCT"] if c in gdp.columns]],
        on="An",
        how="left",
    )
    panel = panel.merge(
        ebe[[c for c in ["An", "NASA_B2A3G_S1_MRON", "NASA_B2A3G_S11_MRON"] if c in ebe.columns]],
        on="An",
        how="left",
    )
    panel = panel.merge(
        pay[["An", "EMPLOYEES_AVG", "AVG_GROSS_WAGE_RON", "GROSS_PAYROLL_ANNUAL_MRON"]],
        on="An",
        how="left",
    )
    panel = panel.merge(mac_ann, on="An", how="left")
    panel = panel.merge(cur_ann, on="An", how="left")
    panel = panel.merge(vat[["year", "gap_pct_vttl"]].rename(columns={"year": "An", "gap_pct_vttl": "VAT_GAP_PCT_VTTL"}), on="An", how="left")
    panel = panel.merge(p2[["An", "PILLAR2_GOV_BONDS_MRON", "PILLAR2_TRANSFERS_MRON"]], on="An", how="left")

    # Derived Cash vs ESA reconciliation columns
    panel["CASH_B9_PCT_GDP"] = (panel["SOLD"] / panel["ESA_GDP_MRON"]) * 100.0
    panel["CASH_MINUS_ESA_B9_MRON"] = panel["SOLD"] - panel["EDP_B9_MRON"]
    panel["CASH_MINUS_ESA_PCT_GDP"] = panel["CASH_B9_PCT_GDP"] - panel["EDP_B9_PCT_GDP"]

    panel = panel.sort_values("An").reset_index(drop=True)
    out_path = PROCESSED_DIR / "master_annual_panel_2006_2025.csv"
    panel.to_csv(out_path, index=False)

    # Check completeness in 2010-2025 calibration window
    cal = panel[panel["An"].between(2010, 2025)]
    null_counts_2010_2025 = {c: int(cal[c].isna().sum()) for c in cal.columns if cal[c].isna().any()}
    return {
        "rows": int(len(panel)),
        "cols": int(len(panel.columns)),
        "years": [int(panel["An"].min()), int(panel["An"].max())],
        "nulls_in_2010_2025": null_counts_2010_2025,
    }


def main() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    cfg = load_config()

    audit = {
        "eurostat_and_ebe": ingest_eurostat_and_ebe(cfg),
        "ameco_fiscal_forecasts": ingest_ameco_fiscal_forecasts(cfg),
        "labor_pensions_demographics": ingest_labor_pensions_demographics(cfg),
        "eu_funds_and_financing": ingest_eu_funds_and_financing(cfg),
        "master_annual_panel": build_master_annual_panel(),
    }

    audit_path = PROCESSED_DIR / "phase1b_audit_metrics.json"
    with open(audit_path, "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=2, ensure_ascii=False)

    print("Phase 1b ETL completed successfully.")
    print(f"Audit metrics saved to: {audit_path}")
    print("Master panel summary:", audit["master_annual_panel"])


if __name__ == "__main__":
    main()
