"""End-to-end execution pipeline for Dunnhumby Price Elasticity, Workbook & Charts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from elasticitykit.config import (
    ASSETS_DIR,
    DATA_RAW_DIR,
    EXCEL_PATH,
    IMAGES_DIR,
    N_SYNTHETIC_ROWS,
    RANDOM_SEED,
    SNAPSHOT_PATH,
)
from elasticitykit.data_loader import load_dunnhumby_or_simulate
from elasticitykit.econometrics import fit_log_log_elasticities, simulate_price_grid
from elasticitykit.etl import clean_and_compute_net_price
from elasticitykit.viz import generate_all_charts
from elasticitykit.workbook import build_pricing_workbook


def run_pipeline(
    raw_dir: Path | str = DATA_RAW_DIR,
    excel_path: Path | str = EXCEL_PATH,
    images_dir: Path | str = IMAGES_DIR,
    snapshot_path: Path | str = SNAPSHOT_PATH,
    n_rows: int = N_SYNTHETIC_ROWS,
    seed: int = RANDOM_SEED,
) -> dict[str, Any]:
    """Run ETL, log-log OLS, -10%..+10% simulation, OpenPyXL workbook, charts, and JSON snapshot."""
    raw_df, data_source = load_dunnhumby_or_simulate(raw_dir=raw_dir, n_rows=n_rows, seed=seed)
    etl_res = clean_and_compute_net_price(raw_df)

    coef_df = fit_log_log_elasticities(etl_res.store_week_panel)
    sim_df, rec_df = simulate_price_grid(etl_res.subcategory_summary, coef_df)

    metadata = {
        "data_source": data_source,
        "seed": seed,
        "raw_rows": etl_res.raw_rows,
        "stockout_rows_removed": etl_res.stockout_rows_removed,
        "valid_rows": etl_res.valid_rows,
        "n_households": etl_res.n_households,
        "n_stores": etl_res.n_stores,
        "n_weeks": etl_res.n_weeks,
        "n_subcategories": etl_res.n_subcategories,
    }

    wb_path = build_pricing_workbook(
        output_path=excel_path,
        summary_df=etl_res.subcategory_summary,
        coef_df=coef_df,
        sim_df=sim_df,
        rec_df=rec_df,
        metadata=metadata,
    )

    chart_paths = generate_all_charts(
        images_dir=images_dir,
        store_week_df=etl_res.store_week_panel,
        coef_df=coef_df,
        sim_df=sim_df,
        rec_df=rec_df,
    )

    base_rev = float(rec_df["BASE_REVENUE"].sum())
    opt_rev = float(rec_df["OPT_REVENUE"].sum())
    base_margin = float(rec_df["BASE_MARGIN"].sum())
    opt_margin = float(rec_df["OPT_MARGIN"].sum())
    total_lift = float(rec_df["MARGIN_LIFT"].sum())
    lift_pct = (total_lift / base_margin) if base_margin else 0.0

    inelastic_df = coef_df[coef_df["DEMAND_REGIME"] == "Inelastic"]
    elastic_df = coef_df[coef_df["DEMAND_REGIME"] == "Elastic"]

    snapshot = {
        "metadata": metadata,
        "portfolio": {
            "baseline_revenue_inr": round(base_rev, 2),
            "optimal_revenue_inr": round(opt_rev, 2),
            "baseline_margin_inr": round(base_margin, 2),
            "optimal_margin_inr": round(opt_margin, 2),
            "total_margin_lift_inr": round(total_lift, 2),
            "portfolio_margin_lift_pct": round(lift_pct * 100.0, 2),
            "inelastic_count": int(len(inelastic_df)),
            "elastic_count": int(len(elastic_df)),
            "mean_inelastic_eps": round(float(inelastic_df["ELASTICITY_EPS"].mean()), 4),
            "mean_elastic_eps": round(float(elastic_df["ELASTICITY_EPS"].mean()), 4),
            "mean_r_squared": round(float(coef_df["R_SQUARED"].mean()), 4),
            "mean_cross_gamma": round(float(coef_df["CROSS_ELASTICITY_GAMMA"].mean()), 4),
        },
        "subcategories": [
            {
                "sub_commodity": str(r["SUB_COMMODITY_DESC"]),
                "segment": str(r["SEGMENT"]),
                "demand_regime": str(r["DEMAND_REGIME"]),
                "elasticity_eps": round(float(r["ELASTICITY_EPS"]), 4),
                "r_squared": round(float(r["R_SQUARED"]), 4),
                "cross_gamma": round(float(r["CROSS_ELASTICITY_GAMMA"]), 4),
                "substitute": str(r["SUBSTITUTE_CATEGORY"]),
                "base_net_price_inr": round(float(r["BASE_NET_PRICE"]), 2),
                "unit_cost_inr": round(float(r["UNIT_COST"]), 2),
                "opt_pct_change": round(float(r["OPT_PCT_CHANGE"] * 100.0), 1),
                "opt_price_inr": round(float(r["OPT_PRICE"]), 2),
                "base_margin_inr": round(float(r["BASE_MARGIN"]), 2),
                "opt_margin_inr": round(float(r["OPT_MARGIN"]), 2),
                "margin_lift_inr": round(float(r["MARGIN_LIFT"]), 2),
                "margin_lift_pct": round(float(r["MARGIN_LIFT_PCT"] * 100.0), 2),
                "action": str(r["ACTION"]),
            }
            for _, r in rec_df.iterrows()
        ],
        "artifacts": {
            "workbook": str(wb_path),
            "charts": [str(p) for p in chart_paths],
        },
    }

    snap_out = Path(snapshot_path)
    snap_out.parent.mkdir(parents=True, exist_ok=True)
    snap_out.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
    return snapshot


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    snap = run_pipeline()
    port = snap["portfolio"]
    print(f"Pipeline complete ({snap['metadata']['data_source']})")
    print(
        f"Rows: {snap['metadata']['raw_rows']:,} raw | "
        f"{snap['metadata']['stockout_rows_removed']:,} stockouts removed | "
        f"{snap['metadata']['valid_rows']:,} valid"
    )
    print(
        f"Portfolio Baseline Margin: INR {port['baseline_margin_inr']:,.0f} -> "
        f"Optimal: INR {port['optimal_margin_inr']:,.0f} "
        f"(+INR {port['total_margin_lift_inr']:,.0f}, +{port['portfolio_margin_lift_pct']:.2f}%)"
    )


if __name__ == "__main__":
    main()
