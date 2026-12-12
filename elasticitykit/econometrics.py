"""Log-Log OLS elasticity estimation, cross-cannibalization, and -10% to +10% margin simulation."""

from __future__ import annotations

from typing import Iterable

import numpy as np
import pandas as pd
from scipy import stats

from elasticitykit.config import PRICE_CHANGE_GRID, SPEC_BY_NAME


def fit_log_log_elasticities(store_week_df: pd.DataFrame) -> pd.DataFrame:
    """Fit ln(Q) = ln(b0) + epsilon * ln(P) per subcategory via scipy.stats.linregress.

    Also estimates cross-price cannibalization gamma against the designated substitute category
    using multivariate OLS on aligned (STORE_ID, WEEK_NO) observations.
    """
    # Build pivot of ln(P) by (STORE_ID, WEEK_NO, SUB_COMMODITY_DESC) for cross-price lookup
    price_pivot = store_week_df.pivot_table(
        index=["STORE_ID", "WEEK_NO"],
        columns="SUB_COMMODITY_DESC",
        values="LN_PRICE",
        aggfunc="mean",
    )

    records = []
    for subcat, grp in store_week_df.groupby("SUB_COMMODITY_DESC"):
        x = grp["LN_PRICE"].to_numpy(dtype=float)
        y = grp["LN_QTY"].to_numpy(dtype=float)
        res = stats.linregress(x, y)

        n_obs = len(grp)
        dof = max(n_obs - 2, 1)
        t_stat = float(res.slope / res.stderr) if res.stderr > 0 else 0.0
        t_crit = float(stats.t.ppf(0.975, df=dof))
        ci_low = float(res.slope - t_crit * res.stderr)
        ci_high = float(res.slope + t_crit * res.stderr)

        # Cross-price cannibalization estimation: ln(Q_i) = a + eps*ln(P_i) + gamma*ln(P_sub)
        spec = SPEC_BY_NAME.get(subcat)
        substitute_name = spec.substitute if spec else ""
        cross_gamma = 0.0
        cross_p_value = 1.0
        if substitute_name and substitute_name in price_pivot.columns:
            merged = grp[["STORE_ID", "WEEK_NO", "LN_PRICE", "LN_QTY"]].merge(
                price_pivot[[substitute_name]].reset_index().rename(columns={substitute_name: "LN_PRICE_SUB"}),
                on=["STORE_ID", "WEEK_NO"],
                how="inner",
            ).dropna()
            if len(merged) >= 20:
                X = np.column_stack(
                    [
                        np.ones(len(merged)),
                        merged["LN_PRICE"].to_numpy(dtype=float),
                        merged["LN_PRICE_SUB"].to_numpy(dtype=float),
                    ]
                )
                y_m = merged["LN_QTY"].to_numpy(dtype=float)
                beta, *_ = np.linalg.lstsq(X, y_m, rcond=None)
                resid = y_m - X @ beta
                s2 = float((resid @ resid) / max(len(y_m) - 3, 1))
                cov = s2 * np.linalg.inv(X.T @ X)
                se_gamma = float(np.sqrt(cov[2, 2]))
                cross_gamma = float(beta[2])
                t_cross = cross_gamma / se_gamma if se_gamma > 0 else 0.0
                cross_p_value = float(2 * (1 - stats.t.cdf(abs(t_cross), df=max(len(y_m) - 3, 1))))

        records.append(
            {
                "SUB_COMMODITY_DESC": subcat,
                "SEGMENT": grp["SEGMENT"].iloc[0],
                "N_STORE_WEEKS": int(n_obs),
                "INTERCEPT_LN_B0": float(res.intercept),
                "ELASTICITY_EPS": float(res.slope),
                "STD_ERR": float(res.stderr),
                "CI_95_LOW": ci_low,
                "CI_95_HIGH": ci_high,
                "R_SQUARED": float(res.rvalue ** 2),
                "T_STAT": t_stat,
                "P_VALUE": float(res.pvalue),
                "DEMAND_REGIME": "Inelastic" if res.slope > -1.0 else "Elastic",
                "SUBSTITUTE_CATEGORY": substitute_name,
                "CROSS_ELASTICITY_GAMMA": cross_gamma,
                "CROSS_P_VALUE": cross_p_value,
            }
        )

    coef_df = pd.DataFrame(records).sort_values("ELASTICITY_EPS", ascending=False).reset_index(drop=True)
    return coef_df


def simulate_price_grid(
    summary_df: pd.DataFrame,
    coef_df: pd.DataFrame,
    pct_grid: Iterable[float] = PRICE_CHANGE_GRID,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Simulate -10% to +10% price scenarios and extract margin-optimal recommendation per category.

    Constant-elasticity demand law:
        Q_new = Q_base * (1 + pct_change) ** epsilon
        P_new = P_base * (1 + pct_change)
        Revenue = Q_new * P_new
        Margin = Q_new * (P_new - UnitCost)
    """
    merged = summary_df.merge(
        coef_df[
            [
                "SUB_COMMODITY_DESC",
                "ELASTICITY_EPS",
                "R_SQUARED",
                "T_STAT",
                "P_VALUE",
                "DEMAND_REGIME",
                "SUBSTITUTE_CATEGORY",
                "CROSS_ELASTICITY_GAMMA",
            ]
        ],
        on="SUB_COMMODITY_DESC",
        how="inner",
    )

    sim_rows = []
    rec_rows = []
    grid = list(pct_grid)

    for _, row in merged.iterrows():
        base_qty = float(row["BASE_QTY"])
        base_price = float(row["BASE_NET_PRICE"])
        unit_cost = float(row["UNIT_COST"])
        base_rev = float(row["BASE_REVENUE"])
        base_margin = float(row["BASE_MARGIN"])
        eps = float(row["ELASTICITY_EPS"])

        best_margin = -np.inf
        best_rec = None

        for pct in grid:
            new_price = base_price * (1.0 + pct)
            new_qty = base_qty * ((1.0 + pct) ** eps)
            new_rev = new_qty * new_price
            new_margin = new_qty * (new_price - unit_cost)
            margin_lift = new_margin - base_margin
            margin_lift_pct = margin_lift / base_margin if base_margin != 0 else 0.0
            rev_lift = new_rev - base_rev

            rec_dict = {
                "SUB_COMMODITY_DESC": row["SUB_COMMODITY_DESC"],
                "SEGMENT": row["SEGMENT"],
                "PCT_CHANGE": float(pct),
                "BASE_QTY": base_qty,
                "BASE_NET_PRICE": base_price,
                "UNIT_COST": unit_cost,
                "ELASTICITY_EPS": eps,
                "NEW_PRICE": new_price,
                "NEW_QTY": new_qty,
                "NEW_REVENUE": new_rev,
                "NEW_MARGIN": new_margin,
                "BASE_REVENUE": base_rev,
                "BASE_MARGIN": base_margin,
                "REVENUE_LIFT": rev_lift,
                "MARGIN_LIFT": margin_lift,
                "MARGIN_LIFT_PCT": margin_lift_pct,
            }
            sim_rows.append(rec_dict)
            if new_margin > best_margin:
                best_margin = new_margin
                best_rec = rec_dict

        assert best_rec is not None
        opt_pct = best_rec["PCT_CHANGE"]
        if opt_pct > 0:
            action = "Take Price Up"
        elif opt_pct < 0:
            action = "Tactical Promo / Cut"
        else:
            action = "Hold Price"

        rec_rows.append(
            {
                "SUB_COMMODITY_DESC": row["SUB_COMMODITY_DESC"],
                "SEGMENT": row["SEGMENT"],
                "DEMAND_REGIME": row["DEMAND_REGIME"],
                "ELASTICITY_EPS": eps,
                "R_SQUARED": float(row["R_SQUARED"]),
                "CROSS_ELASTICITY_GAMMA": float(row["CROSS_ELASTICITY_GAMMA"]),
                "SUBSTITUTE_CATEGORY": row["SUBSTITUTE_CATEGORY"],
                "BASE_QTY": base_qty,
                "BASE_NET_PRICE": base_price,
                "UNIT_COST": unit_cost,
                "BASE_REVENUE": base_rev,
                "BASE_MARGIN": base_margin,
                "OPT_PCT_CHANGE": opt_pct,
                "OPT_PRICE": best_rec["NEW_PRICE"],
                "OPT_QTY": best_rec["NEW_QTY"],
                "OPT_REVENUE": best_rec["NEW_REVENUE"],
                "OPT_MARGIN": best_rec["NEW_MARGIN"],
                "MARGIN_LIFT": best_rec["MARGIN_LIFT"],
                "MARGIN_LIFT_PCT": best_rec["MARGIN_LIFT_PCT"],
                "ACTION": action,
            }
        )

    sim_df = pd.DataFrame(sim_rows)
    rec_df = pd.DataFrame(rec_rows).sort_values("MARGIN_LIFT", ascending=False).reset_index(drop=True)
    return sim_df, rec_df
