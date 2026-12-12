"""ETL pipeline for stockout filtering, effective net unit price, and store-week aggregation."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class ETLResult:
    """Outputs and audit counts from the ETL stage."""

    raw_rows: int
    stockout_rows_removed: int
    valid_rows: int
    n_households: int
    n_stores: int
    n_weeks: int
    n_subcategories: int
    cleaned_transactions: pd.DataFrame
    store_week_panel: pd.DataFrame
    subcategory_summary: pd.DataFrame


def clean_and_compute_net_price(df: pd.DataFrame) -> ETLResult:
    """Filter stockouts (QUANTITY <= 0) and compute effective net unit price.

    Effective realized net unit price = (SALES_VALUE - COUPON_DISC) / QUANTITY.
    """
    raw_rows = int(len(df))
    coupon = df["COUPON_DISC"] if "COUPON_DISC" in df.columns else 0.0

    net_spend_raw = df["SALES_VALUE"] - coupon
    valid_mask = (df["QUANTITY"] > 0) & (net_spend_raw > 0)

    cleaned = df.loc[valid_mask].copy()
    cleaned["NET_SPEND"] = cleaned["SALES_VALUE"] - cleaned["COUPON_DISC"]
    cleaned["NET_UNIT_PRICE"] = cleaned["NET_SPEND"] / cleaned["QUANTITY"]
    cleaned["TOTAL_COST"] = cleaned["QUANTITY"] * cleaned["UNIT_COST"]
    cleaned["GROSS_MARGIN"] = cleaned["NET_SPEND"] - cleaned["TOTAL_COST"]

    stockout_removed = raw_rows - int(len(cleaned))

    # Aggregate to Store-Week-Subcategory level for log-log OLS estimation
    store_week = (
        cleaned.groupby(["STORE_ID", "WEEK_NO", "SUB_COMMODITY_DESC", "SEGMENT"], as_index=False)
        .agg(
            TOTAL_QTY=("QUANTITY", "sum"),
            TOTAL_NET_SPEND=("NET_SPEND", "sum"),
            TOTAL_COUPON_DISC=("COUPON_DISC", "sum"),
            TOTAL_COST=("TOTAL_COST", "sum"),
            TOTAL_MARGIN=("GROSS_MARGIN", "sum"),
            UNIT_COST=("UNIT_COST", "mean"),
            BASKET_ROWS=("BASKET_ID", "count"),
        )
    )
    store_week["AVG_NET_UNIT_PRICE"] = store_week["TOTAL_NET_SPEND"] / store_week["TOTAL_QTY"]
    store_week["LN_QTY"] = np.log(store_week["TOTAL_QTY"])
    store_week["LN_PRICE"] = np.log(store_week["AVG_NET_UNIT_PRICE"])

    # Subcategory baseline summary
    subcat_summary = (
        cleaned.groupby(["SUB_COMMODITY_DESC", "SEGMENT"], as_index=False)
        .agg(
            BASE_QTY=("QUANTITY", "sum"),
            BASE_REVENUE=("NET_SPEND", "sum"),
            BASE_COST=("TOTAL_COST", "sum"),
            BASE_MARGIN=("GROSS_MARGIN", "sum"),
            UNIT_COST=("UNIT_COST", "mean"),
            COUPON_DISC_TOTAL=("COUPON_DISC", "sum"),
            TXN_ROWS=("BASKET_ID", "count"),
        )
    )
    subcat_summary["BASE_NET_PRICE"] = subcat_summary["BASE_REVENUE"] / subcat_summary["BASE_QTY"]
    subcat_summary["BASE_UNIT_MARGIN"] = subcat_summary["BASE_NET_PRICE"] - subcat_summary["UNIT_COST"]
    subcat_summary["BASE_MARGIN_PCT"] = subcat_summary["BASE_MARGIN"] / subcat_summary["BASE_REVENUE"]

    return ETLResult(
        raw_rows=raw_rows,
        stockout_rows_removed=stockout_removed,
        valid_rows=int(len(cleaned)),
        n_households=int(cleaned["HOUSEHOLD_KEY"].nunique()),
        n_stores=int(cleaned["STORE_ID"].nunique()),
        n_weeks=int(cleaned["WEEK_NO"].nunique()),
        n_subcategories=int(cleaned["SUB_COMMODITY_DESC"].nunique()),
        cleaned_transactions=cleaned,
        store_week_panel=store_week,
        subcategory_summary=subcat_summary,
    )
