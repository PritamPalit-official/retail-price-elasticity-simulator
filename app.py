"""Streamlit Interactive Retail Price Elasticity & Cross-Cannibalization Simulator."""

from __future__ import annotations

import streamlit as st
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from elasticitykit.config import EXCEL_PATH, PRICE_CHANGE_GRID
from elasticitykit.data_loader import load_dunnhumby_or_simulate
from elasticitykit.econometrics import fit_log_log_elasticities, simulate_price_grid
from elasticitykit.etl import clean_and_compute_net_price

st.set_page_config(
    page_title="Retail Price Elasticity & Margin Simulator",
    page_icon="📊",
    layout="wide",
)


@st.cache_data(show_spinner="Running Dunnhumby ETL & Log-Log Elasticity OLS...")
def load_model_state():
    raw_df, source = load_dunnhumby_or_simulate()
    etl_res = clean_and_compute_net_price(raw_df)
    coef_df = fit_log_log_elasticities(etl_res.store_week_panel)
    sim_df, rec_df = simulate_price_grid(etl_res.subcategory_summary, coef_df)
    return source, etl_res, coef_df, sim_df, rec_df


source, etl_res, coef_df, sim_df, rec_df = load_model_state()

st.title("Retail Price Elasticity, Cross-Cannibalization & Margin Simulator")
st.caption(
    f"Source: `{source}` | {etl_res.raw_rows:,} Raw Baskets -> {etl_res.valid_rows:,} Valid Net-Price Baskets "
    f"({etl_res.stockout_rows_removed:,} Stockouts Filtered) | {etl_res.n_stores} Stores × {etl_res.n_weeks} Weeks"
)

# Portfolio KPI bar
base_rev = rec_df["BASE_REVENUE"].sum()
opt_rev = rec_df["OPT_REVENUE"].sum()
base_mgn = rec_df["BASE_MARGIN"].sum()
opt_mgn = rec_df["OPT_MARGIN"].sum()
lift_mgn = rec_df["MARGIN_LIFT"].sum()
lift_pct = (lift_mgn / base_mgn) * 100.0

k1, k2, k3, k4 = st.columns(4)
k1.metric("Baseline Portfolio Revenue", f"₹{base_rev:,.0f}")
k2.metric("Baseline Rupee Margin", f"₹{base_mgn:,.0f}")
k3.metric("Optimal Rupee Margin", f"₹{opt_mgn:,.0f}", delta=f"+₹{lift_mgn:,.0f}")
k4.metric("Portfolio Margin Lift", f"+{lift_pct:.2f}%", delta=f"Optimal Rev: ₹{opt_rev:,.0f}")

st.divider()

# Sidebar interactive controls
st.sidebar.header("Interactive Price Simulator")
selected_cat = st.sidebar.selectbox(
    "Select Subcategory",
    options=rec_df["SUB_COMMODITY_DESC"].tolist(),
)
price_delta_pct = st.sidebar.slider(
    "Test Price Change (%)",
    min_value=-15.0,
    max_value=15.0,
    value=float(rec_df.loc[rec_df["SUB_COMMODITY_DESC"] == selected_cat, "OPT_PCT_CHANGE"].iloc[0] * 100.0),
    step=1.0,
)
sub_price_delta_pct = st.sidebar.slider(
    "Substitute Category Price Change (%)",
    min_value=-15.0,
    max_value=15.0,
    value=0.0,
    step=1.0,
)

if EXCEL_PATH.exists():
    st.sidebar.download_button(
        label="Download Styled Excel Workbook (.xlsx)",
        data=EXCEL_PATH.read_bytes(),
        file_name=EXCEL_PATH.name,
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

# Selected category simulation with cross-cannibalization
cat_row = rec_df[rec_df["SUB_COMMODITY_DESC"] == selected_cat].iloc[0]
sub_name = cat_row["SUBSTITUTE_CATEGORY"]
sub_row = rec_df[rec_df["SUB_COMMODITY_DESC"] == sub_name].iloc[0] if sub_name in rec_df["SUB_COMMODITY_DESC"].values else None

pct = price_delta_pct / 100.0
sub_pct = sub_price_delta_pct / 100.0
eps = float(cat_row["ELASTICITY_EPS"])
gamma = float(cat_row["CROSS_ELASTICITY_GAMMA"])

new_price = float(cat_row["BASE_NET_PRICE"]) * (1.0 + pct)
# Combined demand impact: own elasticity + cross-price spillover from substitute
new_qty = float(cat_row["BASE_QTY"]) * ((1.0 + pct) ** eps) * ((1.0 + sub_pct) ** gamma)
new_rev = new_qty * new_price
new_margin = new_qty * (new_price - float(cat_row["UNIT_COST"]))
margin_delta = new_margin - float(cat_row["BASE_MARGIN"])
margin_delta_pct = (margin_delta / float(cat_row["BASE_MARGIN"])) * 100.0

# Cannibalization / Halo impact on substitute category
sub_spillover_qty_delta = 0.0
sub_spillover_margin_delta = 0.0
if sub_row is not None:
    sub_gamma = float(sub_row["CROSS_ELASTICITY_GAMMA"])
    sub_eps = float(sub_row["ELASTICITY_EPS"])
    sub_new_price = float(sub_row["BASE_NET_PRICE"]) * (1.0 + sub_pct)
    sub_new_qty = float(sub_row["BASE_QTY"]) * ((1.0 + sub_pct) ** sub_eps) * ((1.0 + pct) ** sub_gamma)
    sub_base_qty = float(sub_row["BASE_QTY"]) * ((1.0 + sub_pct) ** sub_eps)
    sub_spillover_qty_delta = sub_new_qty - sub_base_qty
    sub_spillover_margin_delta = sub_spillover_qty_delta * (sub_new_price - float(sub_row["UNIT_COST"]))

c1, c2 = st.columns([1.2, 1.0])

with c1:
    st.subheader(f"{selected_cat} — Scenario Readout")
    m1, m2, m3 = st.columns(3)
    m1.metric("Simulated Net Price", f"₹{new_price:,.2f}", delta=f"{price_delta_pct:+.1f}%")
    m2.metric("Projected Units", f"{new_qty:,.0f}", delta=f"{((new_qty / cat_row['BASE_QTY']) - 1)*100:+.1f}%")
    m3.metric("Projected Rupee Margin", f"₹{new_margin:,.0f}", delta=f"{margin_delta:+,.0f} ({margin_delta_pct:+.2f}%)")

    st.markdown(
        f"- **Demand Regime:** `{cat_row['DEMAND_REGIME']}` (Own Elasticity `ε = {eps:.3f}`, `R² = {cat_row['R_SQUARED']:.3f}`)\n"
        f"- **Unit Cost:** `₹{cat_row['UNIT_COST']:,.2f}` | **Baseline Net Price:** `₹{cat_row['BASE_NET_PRICE']:,.2f}`\n"
        f"- **Linked Substitute:** `{sub_name}` (`γ = +{gamma:.3f}`) -> Cross-Category Margin Spillover: `₹{sub_spillover_margin_delta:+,.0f}` "
        f"({sub_spillover_qty_delta:+,.0f} units)"
    )

with c2:
    st.subheader("Margin Curve (-10% to +10%)")
    cat_sim = sim_df[sim_df["SUB_COMMODITY_DESC"] == selected_cat].sort_values("PCT_CHANGE")
    fig, ax = plt.subplots(figsize=(6.2, 3.6))
    ax.plot(cat_sim["PCT_CHANGE"] * 100.0, cat_sim["MARGIN_LIFT"] / 100_000.0, marker="o", color="#1B4965", linewidth=2)
    ax.axvline(price_delta_pct, color="#D1495B", linestyle="--", label=f"Selected ({price_delta_pct:+.0f}%)")
    ax.axhline(0, color="#64748B", linestyle=":", linewidth=1)
    ax.set_xlabel("Price Change (%)")
    ax.set_ylabel("Margin Lift (₹ Lakhs)")
    ax.set_title(f"{selected_cat} Margin Curve")
    ax.legend()
    ax.grid(True, alpha=0.4)
    st.pyplot(fig)
    plt.close(fig)

st.subheader("Portfolio Optimal Recommendations (-10% to +10% Grid)")
display_cols = [
    "SUB_COMMODITY_DESC",
    "SEGMENT",
    "DEMAND_REGIME",
    "ELASTICITY_EPS",
    "R_SQUARED",
    "CROSS_ELASTICITY_GAMMA",
    "BASE_NET_PRICE",
    "OPT_PCT_CHANGE",
    "OPT_PRICE",
    "MARGIN_LIFT",
    "MARGIN_LIFT_PCT",
    "ACTION",
]
st.dataframe(
    rec_df[display_cols].style.format(
        {
            "ELASTICITY_EPS": "{:.3f}",
            "R_SQUARED": "{:.3f}",
            "CROSS_ELASTICITY_GAMMA": "{:.3f}",
            "BASE_NET_PRICE": "₹{:,.2f}",
            "OPT_PCT_CHANGE": "{:+.1%}",
            "OPT_PRICE": "₹{:,.2f}",
            "MARGIN_LIFT": "₹{:,.0f}",
            "MARGIN_LIFT_PCT": "{:+.2%}",
        }
    ),
    use_container_width=True,
)
