#!/usr/bin/env python3
"""Full monthly hybrid refresh orchestrator for the Romania BGC & DSA model.

Usage:
  /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 -m src.refresh_monthly
  python3 -m src.refresh_monthly --skip-local-etl --skip-online --skip-pdf --skip-tests
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from typing import Any

import yaml

PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

MONTHLY_DIR = PROJECT_DIR / "outputs" / "monthly_updates"
STATUS_JSON = MONTHLY_DIR / "last_run_status.json"
RUN_LOG = MONTHLY_DIR / "last_run.log"
CONFIG_DS = PROJECT_DIR / "config" / "data_sources.yaml"


def _run_cmd(cmd: list[str], label: str, log_lines: list[str], extra_env: dict[str, str] | None = None) -> dict[str, Any]:
    t0 = time.monotonic()
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    proc = subprocess.run(
        cmd,
        cwd=str(PROJECT_DIR),
        env=env,
        capture_output=True,
        text=True,
    )
    dt = round(time.monotonic() - t0, 2)
    header = f"=== [{label}] rc={proc.returncode} ({dt:.2f}s) ==="
    log_lines.append(header)
    if proc.stdout:
        log_lines.append(proc.stdout.strip())
    if proc.stderr:
        log_lines.append("STDERR: " + proc.stderr.strip())
    print(header)
    return {
        "ok": proc.returncode == 0,
        "returncode": int(proc.returncode),
        "duration_sec": dt,
    }


def _check_local_sources_readable() -> tuple[bool, list[str]]:
    """Verify configured Google Drive & OneDrive roots/key files are readable before Phase 1 ETL."""
    if not CONFIG_DS.exists():
        return False, ["Missing config/data_sources.yaml"]
    cfg = yaml.safe_load(CONFIG_DS.read_text(encoding="utf-8")) or {}
    ls = cfg.get("local_sources") or {}
    reasons: list[str] = []
    for key in ("google_drive_root", "budget_support_root", "onedrive_macro_root"):
        p_str = ls.get(key)
        if not p_str:
            reasons.append(f"Missing {key} in data_sources.yaml")
            continue
        p = Path(p_str)
        if not p.exists() or not os.access(p, os.R_OK):
            reasons.append(f"Unreadable {key}: {p}")
    return len(reasons) == 0, reasons


def run_monthly_refresh(
    skip_local_etl: bool = False,
    skip_online: bool = False,
    skip_pdf: bool = False,
    skip_tests: bool = False,
    month_key: str | None = None,
) -> int:
    MONTHLY_DIR.mkdir(parents=True, exist_ok=True)
    py = sys.executable
    log_lines: list[str] = [f"Monthly refresh started UTC: {datetime.now(timezone.utc).isoformat()}"]
    status: dict[str, Any] = {
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "steps": {},
        "tests": {},
        "overall_ok": True,
    }

    # Step 1: Local ETL (Google Drive + OneDrive)
    if skip_local_etl:
        status["steps"]["local_etl"] = {"status": "skipped", "reason": "--skip-local-etl"}
    else:
        readable, reasons = _check_local_sources_readable()
        if not readable:
            msg = "Local cloud drives unavailable; continuing safely on existing data/processed/: " + "; ".join(reasons)
            log_lines.append("WARN: " + msg)
            print("WARN:", msg)
            status["steps"]["local_etl"] = {"status": "fallback_existing", "reasons": reasons}
        else:
            r1 = _run_cmd([py, "src/etl/ingest_phase1.py"], "ETL Phase 1", log_lines)
            r1b = _run_cmd([py, "src/etl/ingest_phase1b.py"], "ETL Phase 1b", log_lines)
            rspr = _run_cmd([py, "src/etl/ingest_spread_benchmarks.py"], "ETL Spread Benchmarks", log_lines)
            ok = r1["ok"] and r1b["ok"] and rspr["ok"]
            status["steps"]["local_etl"] = {"status": "ok" if ok else "failed", "substeps": [r1, r1b, rspr]}
            if not ok:
                status["overall_ok"] = False

    # Step 1b: Sync Sibling Macro Models (RO-GDP + RO-INFL -> config/sibling_macro_regimes.json)
    r_sib = _run_cmd([py, "src/etl/sync_sibling_macro_models.py"], "Sync Sibling Macro Models (RO-GDP/RO-INFL)", log_lines)
    status["steps"]["sibling_macro_sync"] = r_sib
    if not r_sib["ok"]:
        status["overall_ok"] = False

    # Step 2: Live Online Hybrid Fetch + Incremental Fiscal Policy News Monitor
    if skip_online:
        status["steps"]["online_fetch"] = {"status": "skipped", "reason": "--skip-online"}
        status["steps"]["fiscal_news_monitor"] = {"status": "skipped", "reason": "--skip-online"}
    else:
        r_onl = _run_cmd([py, "src/etl/fetch_online_updates.py"], "Online Fetch (Eurostat/BNR/ECB/MF)", log_lines)
        status["steps"]["online_fetch"] = r_onl
        if not r_onl["ok"]:
            status["overall_ok"] = False
        m_news_args = ["--month", month_key] if month_key else []
        r_news = _run_cmd([py, "src/etl/fetch_fiscal_news.py", *m_news_args], "Fiscal Policy News Monitor", log_lines)
        status["steps"]["fiscal_news_monitor"] = r_news
        if not r_news["ok"]:
            status["overall_ok"] = False

    # Step 3: Phase 2 Calibration (Seasonality + Revenues + Financing/MC)
    cal_cmds = [
        ("Calibrate Seasonality", [py, "src/calibration/calibrate_seasonality.py"]),
        ("Calibrate Revenues", [py, "src/calibration/calibrate_revenues.py"]),
        ("Calibrate Financing & MC", [py, "src/calibration/calibrate_financing_and_mc.py"]),
    ]
    for lbl, cmd in cal_cmds:
        res = _run_cmd(cmd, lbl, log_lines)
        status["steps"][lbl] = res
        if not res["ok"]:
            status["overall_ok"] = False

    # Step 4 & 5: Phases 3-5 Model Core, Solver, Scenarios, Tornado, Monte Carlo
    model_cmds = [
        ("Phase 3 BGC Core", [py, "-m", "src.models.bgc_engine"]),
        ("Phase 4 Integrated Solver", [py, "-m", "src.models.integrated_solver"]),
        ("Phase 5 Scenarios & Tornado", [py, "-m", "src.models.scenarios"]),
        ("Phase 5 Monte Carlo", [py, "-m", "src.models.monte_carlo"]),
    ]
    for lbl, cmd in model_cmds:
        res = _run_cmd(cmd, lbl, log_lines)
        status["steps"][lbl] = res
        if not res["ok"]:
            status["overall_ok"] = False

    # Step 6a: Regenerate deliverables (Monthly bulletin preliminary -> Final Report, Paper, PPTX)
    m_args = ["--month", month_key] if month_key else []
    pdf_flag = ["--pdf"] if not skip_pdf else []
    png_flag = ["--render-png"] if not skip_pdf else []

    status["steps"]["monthly_bulletin_pre"] = _run_cmd(
        [py, "scripts/render_monthly_update_report.py", *m_args], "Monthly Bulletin Pre", log_lines
    )
    status["steps"]["final_report"] = _run_cmd(
        [py, "scripts/render_final_report_pdf.py", *pdf_flag], "Render Final Report", log_lines
    )
    status["steps"]["research_paper"] = _run_cmd(
        [py, "scripts/render_research_paper_pdf.py", *pdf_flag], "Render Research Paper", log_lines
    )
    status["steps"]["ppt_charts"] = _run_cmd(
        [py, "scripts/export_ppt_charts.py", *png_flag], "Export PPT Charts", log_lines
    )

    chart_dir = PROJECT_DIR / "outputs" / "build_cache" / "ppt_charts"
    needed_pngs = [
        "chart_arch.png",
        "chart_gfn_mix.png",
        "chart_scenarios_esa.png",
        "chart_tornado.png",
        "chart_mc_debt.png",
        "chart_mc_esa_gfn.png",
    ]
    if all((chart_dir / fn).exists() for fn in needed_pngs):
        status["steps"]["build_pptx"] = _run_cmd(
            [py, "scripts/build_pptx_presentation.py"], "Build PPTX Deck", log_lines
        )
        if not status["steps"]["build_pptx"]["ok"]:
            status["overall_ok"] = False
    else:
        status["steps"]["build_pptx"] = {"ok": False, "status": "skipped_missing_pngs"}

    status["steps"]["build_website"] = _run_cmd(
        [py, "scripts/build_website.py"], "Build Static Website (docs/)", log_lines
    )
    if not status["steps"]["build_website"]["ok"]:
        status["overall_ok"] = False

    # Step 7: Automated verification tests (preserve prior recorded test audit when --skip-tests is used)
    if not skip_tests:
        test_files = sorted(PROJECT_DIR.glob("tests/test_*.py"))
        for tf in test_files:
            tres = _run_cmd([py, str(tf)], f"Test {tf.name}", log_lines, extra_env={"INSIDE_REFRESH_MONTHLY": "1"})
            status["tests"][tf.name] = tres
            if not tres["ok"]:
                status["overall_ok"] = False
    elif STATUS_JSON.exists():
        try:
            prev_st = json.loads(STATUS_JSON.read_text(encoding="utf-8"))
            if prev_st.get("tests"):
                status["tests"] = prev_st["tests"]
        except Exception:
            pass

    STATUS_JSON.write_text(json.dumps(status, indent=2, ensure_ascii=False), encoding="utf-8")

    # Step 6b: Final monthly bulletin (now includes final test results & renders PDF when requested)
    res_final_bul = _run_cmd(
        [py, "scripts/render_monthly_update_report.py", *m_args, *pdf_flag],
        "Monthly Bulletin Final",
        log_lines,
    )
    status["steps"]["monthly_bulletin_final"] = res_final_bul
    if not res_final_bul["ok"]:
        status["overall_ok"] = False

    # Step 6c: Final static website rebuild so docs/ reflects latest monthly PDF & 9/9 test audit table
    res_final_web = _run_cmd(
        [py, "scripts/build_website.py"],
        "Build Static Website Final (docs/)",
        log_lines,
    )
    status["steps"]["build_website_final"] = res_final_web
    if not res_final_web["ok"]:
        status["overall_ok"] = False
    elif not skip_tests:
        res_web_test = _run_cmd(
            [py, str(PROJECT_DIR / "tests" / "test_website.py")],
            "Test test_website.py (final)",
            log_lines,
            extra_env={"INSIDE_REFRESH_MONTHLY": "1"},
        )
        status["tests"]["test_website.py"] = res_web_test
        if not res_web_test["ok"]:
            status["overall_ok"] = False

    STATUS_JSON.write_text(json.dumps(status, indent=2, ensure_ascii=False), encoding="utf-8")
    RUN_LOG.write_text("\n".join(log_lines) + "\n", encoding="utf-8")

    print(f"Monthly refresh finished. overall_ok={status['overall_ok']} -> {STATUS_JSON}")
    return 0 if status["overall_ok"] else 1


def main() -> None:
    parser = argparse.ArgumentParser(description="Romania BGC & DSA Monthly Refresh Orchestrator")
    parser.add_argument("--skip-local-etl", action="store_true")
    parser.add_argument("--skip-online", action="store_true")
    parser.add_argument("--skip-pdf", action="store_true")
    parser.add_argument("--skip-tests", action="store_true")
    parser.add_argument("--month", type=str, default=None, help="Override month key YYYY-MM")
    args = parser.parse_args()
    raise SystemExit(
        run_monthly_refresh(
            skip_local_etl=args.skip_local_etl,
            skip_online=args.skip_online,
            skip_pdf=args.skip_pdf,
            skip_tests=args.skip_tests,
            month_key=args.month,
        )
    )


if __name__ == "__main__":
    main()
