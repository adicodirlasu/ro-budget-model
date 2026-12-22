"""BGC fiscal projection modules (Phases 3-5: BGC Core, Financing, Debt/DSA, ESA, Scenarios & MC)."""

from .eu_funds import project_eu_funds
from .revenues import project_revenues
from .expenditures import project_expenditures
from .bgc_engine import (
    run_bgc_projection,
    run_insample_validation,
    build_monthly_path_2026_2027,
)
from .esa_bridge_and_rules import compute_esa_bridge_and_rules
from .financing import solve_financing_and_interest
from .debt_dsa import project_debt_dsa
from .integrated_solver import run_integrated_model
from .scenarios import build_scenario_catalog, run_all_scenarios, compute_tornado_sensitivities
from .monte_carlo import run_monte_carlo_simulation

__all__ = [
    "project_eu_funds",
    "project_revenues",
    "project_expenditures",
    "run_bgc_projection",
    "run_insample_validation",
    "build_monthly_path_2026_2027",
    "compute_esa_bridge_and_rules",
    "solve_financing_and_interest",
    "project_debt_dsa",
    "run_integrated_model",
    "build_scenario_catalog",
    "run_all_scenarios",
    "compute_tornado_sensitivities",
    "run_monte_carlo_simulation",
]
