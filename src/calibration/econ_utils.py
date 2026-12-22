"""Reusable econometric utilities (OLS with HC1 robust SE, DW, log-diff elasticities)."""

from __future__ import annotations

from typing import Any, Sequence

import numpy as np
import pandas as pd
from scipy import stats


def ols_hc1(
    y: np.ndarray | pd.Series,
    X: np.ndarray | pd.DataFrame,
    col_names: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Fit OLS y = X @ beta + u and compute White HC1 heteroskedasticity-robust SEs."""
    y_arr = np.asarray(y, dtype=float).reshape(-1)
    X_arr = np.asarray(X, dtype=float)
    if X_arr.ndim == 1:
        X_arr = X_arr.reshape(-1, 1)

    n, k = X_arr.shape
    if n <= k:
        raise ValueError(f"Insufficient observations ({n}) for {k} regressors")

    names = list(col_names) if col_names is not None else [f"x{i}" for i in range(k)]
    xtx_inv = np.linalg.pinv(X_arr.T @ X_arr)
    beta = xtx_inv @ (X_arr.T @ y_arr)
    resid = y_arr - X_arr @ beta

    rss = float(np.sum(resid ** 2))
    tss = float(np.sum((y_arr - np.mean(y_arr)) ** 2))
    r2 = 1.0 - rss / tss if tss > 0 else np.nan
    adj_r2 = 1.0 - (1.0 - r2) * (n - 1) / (n - k) if not np.isnan(r2) else np.nan
    rmse = float(np.sqrt(rss / n))

    # Classical OLS SEs
    s2 = rss / (n - k)
    cov_ols = s2 * xtx_inv
    se_ols = np.sqrt(np.maximum(np.diag(cov_ols), 0.0))

    # White HC1 robust covariance: (n / (n - k)) * (X'X)^-1 (sum u_i^2 x_i x_i') (X'X)^-1
    meat = X_arr.T @ ((resid[:, None] ** 2) * X_arr)
    cov_hc1 = (n / (n - k)) * (xtx_inv @ meat @ xtx_inv)
    se_hc1 = np.sqrt(np.maximum(np.diag(cov_hc1), 0.0))

    t_hc1 = np.where(se_hc1 > 0, beta / se_hc1, np.nan)
    p_hc1 = 2.0 * (1.0 - stats.t.cdf(np.abs(t_hc1), df=n - k))

    # Durbin-Watson
    dw = float(np.sum(np.diff(resid) ** 2) / rss) if rss > 0 else np.nan

    coef_table = {}
    for i, name in enumerate(names):
        coef_table[name] = {
            "beta": float(beta[i]),
            "se_ols": float(se_ols[i]),
            "se_hc1": float(se_hc1[i]),
            "t_hc1": float(t_hc1[i]),
            "p_hc1": float(p_hc1[i]),
        }

    return {
        "n_obs": int(n),
        "k": int(k),
        "r2": float(r2),
        "adj_r2": float(adj_r2),
        "rmse": rmse,
        "dw": dw,
        "coefs": coef_table,
        "residuals": resid.tolist(),
    }


def log_diff_elasticity(
    df: pd.DataFrame,
    rev_col: str,
    base_col: str,
    start_year: int = 2010,
    end_year: int = 2025,
    dummy_years: dict[str, list[int]] | None = None,
    rate_col: str | None = None,
) -> dict[str, Any]:
    """Estimate dln(R) = c + eps * dln(B) [+ dln(rate)] [+ dummies] via OLS-HC1."""
    sub = df.sort_values("An").copy()
    sub["dln_R"] = np.log(sub[rev_col]).diff()
    sub["dln_B"] = np.log(sub[base_col]).diff()
    if rate_col is not None:
        # Rate-adjusted revenue growth: dln(R / rate)
        sub["dln_R_rate_adj"] = np.log(sub[rev_col] / sub[rate_col]).diff()
        target_col = "dln_R_rate_adj"
    else:
        target_col = "dln_R"

    sub = sub[sub["An"].between(start_year, end_year)].dropna(subset=[target_col, "dln_B"]).copy()
    X_cols = ["const", "dln_B"]
    sub["const"] = 1.0
    if dummy_years:
        for dname, yrs in dummy_years.items():
            sub[dname] = sub["An"].isin(yrs).astype(float)
            if sub[dname].sum() > 0:
                X_cols.append(dname)

    res = ols_hc1(sub[target_col].values, sub[X_cols].values, col_names=X_cols)
    return {
        "rev_col": rev_col,
        "base_col": base_col,
        "window": f"{int(sub['An'].min())}-{int(sub['An'].max())}",
        "rate_adjusted": rate_col is not None,
        "elasticity": res["coefs"]["dln_B"]["beta"],
        "se_hc1": res["coefs"]["dln_B"]["se_hc1"],
        "t_hc1": res["coefs"]["dln_B"]["t_hc1"],
        "p_hc1": res["coefs"]["dln_B"]["p_hc1"],
        "r2": res["r2"],
        "adj_r2": res["adj_r2"],
        "dw": res["dw"],
        "n_obs": res["n_obs"],
        "all_coefs": res["coefs"],
    }
