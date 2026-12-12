"""Pytest verification suite for Dunnhumby ETL, Econometrics, Margin Simulation & OpenPyXL Workbook."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
import pytest

from elasticitykit.config import N_HOUSEHOLDS, N_STORES, N_SYNTHETIC_ROWS, N_WEEKS
from elasticitykit.data_loader import load_dunnhumby_or_simulate
from elasticitykit.econometrics import fit_log_log_elasticities, simulate_price_grid
from elasticitykit.etl import clean_and_compute_net_price
from elasticitykit.pipeline import run_pipeline


@pytest.fixture(scope="module")
def pipeline_outputs(tmp_path_factory):
    out_dir = tmp_path_factory.mktemp("elasticity_run")
    excel_path = out_dir / "Retail_Price_Elasticity_Simulator.xlsx"
    images_dir = out_dir / "images"
    snapshot_path = out_dir / "readout_snapshot.json"

    snapshot = run_pipeline(
        excel_path=excel_path,
        images_dir=images_dir,
        snapshot_path=snapshot_path,
    )
    return {
        "snapshot": snapshot,
        "excel_path": excel_path,
        "images_dir": images_dir,
        "snapshot_path": snapshot_path,
    }


def test_deterministic_data_generation_dimensions():
    raw_df, source = load_dunnhumby_or_simulate(raw_dir=Path("non_existent_dir"))
    assert source == "deterministic_dunnhumby_sim"
    assert len(raw_df) == N_SYNTHETIC_ROWS
    assert raw_df["HOUSEHOLD_KEY"].nunique() == N_HOUSEHOLDS
    assert raw_df["STORE_ID"].nunique() == N_STORES
    assert raw_df["WEEK_NO"].nunique() == N_WEEKS
    assert raw_df["SUB_COMMODITY_DESC"].nunique() == 12
    assert (raw_df["QUANTITY"] <= 0).sum() > 0  # Stockouts exist for ETL filtering


def test_effective_net_price_and_stockout_filter():
    sample = pd.DataFrame(
        {
            "HOUSEHOLD_KEY": [1, 2, 3],
            "BASKET_ID": [101, 102, 103],
            "STORE_ID": [1, 1, 1],
            "WEEK_NO": [1, 1, 1],
            "SUB_COMMODITY_DESC": ["Fluid Milk", "Fluid Milk", "Fluid Milk"],
            "SEGMENT": ["Staple - Inelastic"] * 3,
            "QUANTITY": [0, 2, 4],
            "SALES_VALUE": [0.0, 150.0, 290.0],
            "COUPON_DISC": [0.0, 14.0, 10.0],
            "UNIT_COST": [52.0, 52.0, 52.0],
        }
    )
    etl_res = clean_and_compute_net_price(sample)
    assert etl_res.raw_rows == 3
    assert etl_res.stockout_rows_removed == 1
    assert etl_res.valid_rows == 2

    prices = etl_res.cleaned_transactions["NET_UNIT_PRICE"].tolist()
    assert prices[0] == pytest.approx((150.0 - 14.0) / 2.0)
    assert prices[1] == pytest.approx((290.0 - 10.0) / 4.0)


def test_inelastic_vs_elastic_and_cross_cannibalization():
    raw_df, _ = load_dunnhumby_or_simulate(raw_dir=Path("non_existent_dir"))
    etl_res = clean_and_compute_net_price(raw_df)
    coef_df = fit_log_log_elasticities(etl_res.store_week_panel)

    eps_map = coef_df.set_index("SUB_COMMODITY_DESC")["ELASTICITY_EPS"].to_dict()
    gamma_map = coef_df.set_index("SUB_COMMODITY_DESC")["CROSS_ELASTICITY_GAMMA"].to_dict()

    # Inelastic staples: eps in [-0.65, -0.25]
    for staple in ["Fluid Milk", "Eggs", "Sandwich Bread", "Baby Formula"]:
        assert -0.65 <= eps_map[staple] <= -0.25, f"{staple} eps={eps_map[staple]}"

    # Elastic discretionary categories: eps in [-2.50, -1.25]
    for disc in ["Carbonated Soft Drinks", "Premium Ice Cream", "Potato Chips", "Specialty Coffee"]:
        assert -2.50 <= eps_map[disc] <= -1.25, f"{disc} eps={eps_map[disc]}"

    # Cross-price cannibalization coefficients must be positive for substitute pairs
    assert all(g > 0.0 for g in gamma_map.values())

    # Margin-optimal -10% to +10% grid produces positive portfolio lift
    _, rec_df = simulate_price_grid(etl_res.subcategory_summary, coef_df)
    assert rec_df["MARGIN_LIFT"].sum() > 0.0
    assert (rec_df["MARGIN_LIFT"] >= 0.0).all()

    # Inelastic staples recommend price increases; highly elastic soft drinks / ice cream recommend promo cuts
    opt_map = rec_df.set_index("SUB_COMMODITY_DESC")["OPT_PCT_CHANGE"].to_dict()
    assert opt_map["Fluid Milk"] > 0.0
    assert opt_map["Baby Formula"] > 0.0
    assert opt_map["Carbonated Soft Drinks"] < 0.0


def test_openpyxl_workbook_structure_formulas_and_formatting(pipeline_outputs):
    excel_path = pipeline_outputs["excel_path"]
    assert excel_path.exists()

    wb = openpyxl.load_workbook(excel_path, data_only=False)
    expected_sheets = [
        "Executive_Summary",
        "Elasticity_Coefficients",
        "Sensitivity_Matrix_-10_to_+10",
        "Top_Recommendations",
    ]
    assert wb.sheetnames == expected_sheets

    ws_exec = wb["Executive_Summary"]
    ws_coef = wb["Elasticity_Coefficients"]
    ws_sens = wb["Sensitivity_Matrix_-10_to_+10"]
    ws_rec = wb["Top_Recommendations"]

    # Check live Excel formulas across all 4 tabs
    assert str(ws_exec["E5"].value).startswith("=Elasticity_Coefficients!")
    assert str(ws_exec["E9"].value).startswith("=Top_Recommendations!")
    assert str(ws_coef["G5"].value) == "=E5-F5"
    assert str(ws_coef["O5"].value).startswith("=IF(")
    assert "POWER(" in str(ws_sens["C5"].value)
    assert "INDEX(" in str(ws_sens["C5"].value)
    assert str(ws_sens["O5"].value).startswith("=INDEX(")
    assert "POWER(" in str(ws_rec["H5"].value)
    assert str(ws_rec["M5"].value).startswith("=IF(")

    # Check currency and percent formatting
    assert ws_coef["E5"].number_format == "₹#,##0.00"
    assert ws_coef["H5"].number_format == "₹#,##0"
    assert ws_sens["C4"].number_format == "+0.0%;-0.0%;0.0%"
    assert ws_rec["K5"].number_format == "₹#,##0"

    # Check charts exist in temp run
    for chart_path in pipeline_outputs["snapshot"]["artifacts"]["charts"]:
        assert Path(chart_path).exists()
