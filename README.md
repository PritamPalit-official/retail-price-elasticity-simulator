# Retail Price Elasticity, Cross-Cannibalization & Margin Simulator (Dunnhumby)

**Live Streamlit App:** [https://pritampalit-official-retail-price-elasticity-simulat-app-r3pcl9.streamlit.app/](https://pritampalit-official-retail-price-elasticity-simulat-app-r3pcl9.streamlit.app/)

End-to-end retail pricing analytics, econometric demand estimation, cross-category cannibalization modeling, and live-formula financial workbook generator built on **Dunnhumby Complete Journey** basket mechanics.

![Elasticity Forest Plot](images/elasticity_forest_plot.png)

## Executive Summary & Verified Results

Running `python -m elasticitykit.pipeline` across **120,000** grocery basket rows (`2,500` households, `40` stores, `102` weeks, `12` subcategories, `seed=42`) yields:

| Metric | Verified Value |
| --- | --- |
| Raw Basket Transactions | `120,000` |
| Stockouts Removed (`QUANTITY <= 0`) | `2,183` |
| Valid Net-Price Transactions | `117,817` |
| Portfolio Baseline Revenue | `₹202,402,752` |
| Portfolio Optimal Revenue | `₹208,847,984` |
| Portfolio Baseline Rupee Margin | `₹78,207,657` |
| Portfolio Optimal Rupee Margin | `₹87,064,202` |
| **Total Rupee Margin Lift** | **`+₹8,856,545` (`+11.32%`)** |
| Inelastic Categories (`ε > -1.0`) | `5` (Mean `ε = -0.4350`) |
| Elastic Categories (`ε <= -1.0`) | `7` (Mean `ε = -1.8253`) |
| Mean Cross-Cannibalization (`γ`) | `+0.3083` |

## Methodology & Architecture

1. **Data Ingestion & Power Query (`elasticitykit/data_loader.py`, `elasticitykit/etl.py`, `powerquery/dunnhumby_net_price.m`)**:
   - Auto-loads Kaggle Dunnhumby CSVs (`transaction_data.csv`, `product.csv`) from `data/raw/` when present; otherwise deterministically simulates `120,000` store-week basket rows (`seed=42`).
   - Filters stockouts (`QUANTITY <= 0`) and computes effective realized net unit price: `(SALES_VALUE - COUPON_DISC) / QUANTITY`.
   - Includes a ready-to-use Power Query M transformation script ([`powerquery/dunnhumby_net_price.m`](powerquery/dunnhumby_net_price.m)).
2. **Log-Log Demand & Cross-Cannibalization OLS (`elasticitykit/econometrics.py`)**:
   - Estimates `ln(Q) = ln(b0) + ε * ln(P)` per subcategory via `scipy.stats.linregress` (`ε`, `R²`, `t-stat`, `p-value`, 95% CI).
   - Estimates cross-price cannibalization spillover `γ` between substitute pairs (`ln(Q_i) = a + ε_i * ln(P_i) + γ * ln(P_sub)`).
   - Simulates a `-10%` to `+10%` price grid (`2%` increments) to identify margin-optimal pricing actions.
3. **Live-Formula OpenPyXL Workbook (`excel/Retail_Price_Elasticity_Simulator.xlsx`)**:
   - **4 styled tabs**: `Executive_Summary`, `Elasticity_Coefficients`, `Sensitivity_Matrix_-10_to_+10`, and `Top_Recommendations`.
   - Uses real live Excel formulas (`=INDEX/MATCH`, `=POWER(1+Pct, ε)`, `=SUMIF`, `=AVERAGEIF`, `=IF(...)`), `₹#,##0` / `0.0%` formatting, freeze panes, and conditional highlights.
4. **Interactive Simulator & Visuals (`app.py`, `images/`)**:
   - Interactive Streamlit pricing & cross-cannibalization simulator with downloadable `.xlsx` workbook.

## Subcategory Elasticity & Optimal Pricing Table

| Subcategory | Regime | Own Elasticity (`ε`) | Cross-Price (`γ`) | Substitute | Base Net Price | Optimal Δ | Margin Lift (`₹`) | Action |
| --- | --- | ---: | ---: | --- | ---: | ---: | ---: | --- |
| Baby Formula | Inelastic | -0.3013 | +0.3034 | Fluid Milk | ₹678.41 | +10.0% | +₹2,958,512 | Take Price Up |
| Eggs | Inelastic | -0.4152 | +0.1539 | Sandwich Bread | ₹93.97 | +10.0% | +₹1,259,951 | Take Price Up |
| Fluid Milk | Inelastic | -0.3334 | +0.1688 | Greek Yogurt | ₹66.71 | +10.0% | +₹1,173,348 | Take Price Up |
| Sandwich Bread | Inelastic | -0.4149 | +0.1076 | Eggs | ₹52.88 | +10.0% | +₹820,160 | Take Price Up |
| Fresh Bananas | Inelastic | -0.7104 | +0.1898 | Greek Yogurt | ₹60.29 | +10.0% | +₹781,474 | Take Price Up |
| Greek Yogurt | Elastic | -1.0713 | +0.2285 | Fluid Milk | ₹121.15 | +10.0% | +₹707,700 | Take Price Up |
| Carbonated Soft Drinks | Elastic | -2.3499 | +0.4954 | Sparkling Water | ₹85.58 | -10.0% | +₹385,004 | Tactical Promo / Cut |
| Specialty Coffee | Elastic | -1.8285 | +0.2469 | Carbonated Soft Drinks | ₹364.15 | +10.0% | +₹274,172 | Take Price Up |
| Sparkling Water | Elastic | -1.6314 | +0.5071 | Carbonated Soft Drinks | ₹72.24 | +10.0% | +₹248,520 | Take Price Up |
| Tortilla Chips | Elastic | -1.7468 | +0.3795 | Potato Chips | ₹105.70 | +10.0% | +₹194,930 | Take Price Up |
| Premium Ice Cream | Elastic | -2.1081 | +0.4191 | Specialty Coffee | ₹246.40 | -6.0% | +₹51,959 | Tactical Promo / Cut |
| Potato Chips | Elastic | -2.0412 | +0.4992 | Tortilla Chips | ₹47.70 | -2.0% | +₹814 | Tactical Promo / Cut |

## Diagnostic Charts

| Log-Log Demand Curves | Margin Sensitivity (-10% to +10%) |
| :---: | :---: |
| ![Log-Log Demand Curves](images/demand_loglog_curves.png) | ![Margin Sensitivity Curves](images/margin_sensitivity_curves.png) |

![Cross-Cannibalization and Margin Lift](images/cannibalization_and_lift.png)

## Quickstart & Testing

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 1. Run ETL, Econometrics, Workbook & Chart Generation
python -m elasticitykit.pipeline

# 2. Run Pytest Verification Suite (4/4 passing)
pytest -v

# 3. Launch Interactive Streamlit Pricing Simulator
streamlit run app.py
```
