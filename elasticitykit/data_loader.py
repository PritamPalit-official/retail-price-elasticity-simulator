"""Data loading for Kaggle Dunnhumby CSVs with deterministic 120k-row fallback."""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

import numpy as np
import pandas as pd

from elasticitykit.config import (
    DATA_RAW_DIR,
    N_HOUSEHOLDS,
    N_STORES,
    N_SYNTHETIC_ROWS,
    N_WEEKS,
    RANDOM_SEED,
    SPEC_BY_NAME,
    SUBCATEGORY_SPECS,
)


def load_dunnhumby_or_simulate(
    raw_dir: Path | str = DATA_RAW_DIR,
    n_rows: int = N_SYNTHETIC_ROWS,
    seed: int = RANDOM_SEED,
) -> Tuple[pd.DataFrame, str]:
    """Load raw Dunnhumby CSVs if present, else generate deterministic 120k rows.

    Returns:
        Tuple of (transactions_with_product_df, data_source_label)
    """
    raw_path = Path(raw_dir)
    trans_file = raw_path / "transaction_data.csv"
    prod_file = raw_path / "product.csv"

    if trans_file.exists() and prod_file.exists():
        trans_df = pd.read_csv(trans_file)
        prod_df = pd.read_csv(prod_file)
        merged = trans_df.merge(
            prod_df[["PRODUCT_ID", "DEPARTMENT", "COMMODITY_DESC", "SUB_COMMODITY_DESC"]],
            on="PRODUCT_ID",
            how="inner",
        )
        if "UNIT_COST" not in merged.columns:
            # Estimate wholesale unit cost at ~62% of median category shelf unit price
            valid = merged[merged["QUANTITY"] > 0].copy()
            valid["EST_PRICE"] = (valid["SALES_VALUE"] - valid.get("COUPON_DISC", 0.0)) / valid["QUANTITY"]
            cat_cost = (valid.groupby("SUB_COMMODITY_DESC")["EST_PRICE"].median() * 0.62).to_dict()
            merged["UNIT_COST"] = merged["SUB_COMMODITY_DESC"].map(cat_cost).fillna(50.0)
        if "SEGMENT" not in merged.columns:
            merged["SEGMENT"] = "Retail Category"
        return merged, "kaggle_dunnhumby_csv"

    return _generate_synthetic_dunnhumby(n_rows=n_rows, seed=seed), "deterministic_dunnhumby_sim"


def _generate_synthetic_dunnhumby(n_rows: int = N_SYNTHETIC_ROWS, seed: int = RANDOM_SEED) -> pd.DataFrame:
    """Deterministically generate 120,000 grocery basket rows with log-log demand + cannibalization."""
    rng = np.random.default_rng(seed)

    n_cats = len(SUBCATEGORY_SPECS)
    # Build store-week price grid: shape (N_STORES, N_WEEKS, n_cats)
    store_ids = np.arange(1, N_STORES + 1)
    week_nos = np.arange(1, N_WEEKS + 1)

    # Store price tier effect (-4% to +4%) + independent weekly promo/price shocks
    store_tier = rng.normal(0.0, 0.025, size=(N_STORES, 1, 1))
    week_macro = rng.normal(0.0, 0.015, size=(1, N_WEEKS, 1))
    cat_week_shock = rng.normal(0.0, 0.11, size=(N_STORES, N_WEEKS, n_cats))

    # Weekly deep-promo flags (approx 14% of store-weeks have 12%-22% promo markdown)
    promo_mask = rng.random(size=(N_STORES, N_WEEKS, n_cats)) < 0.14
    promo_depth = np.where(promo_mask, rng.uniform(-0.22, -0.10, size=(N_STORES, N_WEEKS, n_cats)), 0.0)

    base_prices = np.array([s.base_price for s in SUBCATEGORY_SPECS], dtype=float).reshape(1, 1, n_cats)
    log_price_rel = np.clip(store_tier + week_macro + cat_week_shock + promo_depth, -0.35, 0.25)
    store_week_prices = base_prices * np.exp(log_price_rel)

    # Allocate exact n_rows across subcategories according to row_weight
    weights = np.array([s.row_weight for s in SUBCATEGORY_SPECS], dtype=float)
    weights /= weights.sum()
    row_counts = np.floor(weights * n_rows).astype(int)
    row_counts[0] += n_rows - int(row_counts.sum())

    cat_idx_map = {s.sub_commodity: idx for idx, s in enumerate(SUBCATEGORY_SPECS)}
    frames = []
    basket_counter = 10_000_000

    for c_idx, spec in enumerate(SUBCATEGORY_SPECS):
        k = int(row_counts[c_idx])
        sub_idx = cat_idx_map[spec.substitute]

        # Sample store-week pairs for this category's k basket rows
        # Use ~2,800 active store-week combinations so each store-week averages ~3.5 baskets
        n_sw_total = N_STORES * N_WEEKS
        sw_flat_idx = rng.integers(0, n_sw_total, size=k)
        s_idx = sw_flat_idx // N_WEEKS
        w_idx = sw_flat_idx % N_WEEKS

        p_own = store_week_prices[s_idx, w_idx, c_idx]
        p_sub = store_week_prices[s_idx, w_idx, sub_idx]

        # Expected store-week quantity following log-log demand + cross-cannibalization
        # Scale basket quantity around (Q_sw / avg_baskets_per_sw)
        avg_baskets_sw = max(k / n_sw_total, 1.0)
        mean_basket_qty = spec.base_weekly_store_qty / avg_baskets_sw

        log_rel_own = np.log(p_own / spec.base_price)
        log_rel_sub = np.log(p_sub / SPEC_BY_NAME[spec.substitute].base_price)

        # Small idiosyncratic basket noise so store-week aggregation keeps tight signal
        basket_noise = rng.normal(0.0, 0.14, size=k)
        log_qty = (
            np.log(mean_basket_qty)
            + spec.true_elasticity * log_rel_own
            + spec.true_cross_elasticity * log_rel_sub
            + basket_noise
        )
        qty_float = np.exp(log_qty)
        qty = np.maximum(1, np.round(qty_float)).astype(int)

        # Inject ~1.8% stockout / voided lines (QUANTITY = 0) to verify ETL stockout filtering
        stockout_mask = rng.random(size=k) < 0.018
        qty = np.where(stockout_mask, 0, qty)

        # Coupon discount on ~12% of valid baskets; SALES_VALUE = QTY * NET_PRICE + COUPON_DISC
        net_spend = qty * p_own
        has_coupon = (rng.random(size=k) < 0.12) & (qty > 0)
        coupon_disc = np.where(has_coupon, np.round(net_spend * rng.uniform(0.04, 0.10, size=k), 2), 0.0)
        sales_value = np.round(net_spend + coupon_disc, 2)
        retail_disc = np.where(
            promo_mask[s_idx, w_idx, c_idx] & (qty > 0),
            np.round(qty * spec.base_price * 0.12, 2),
            0.0,
        )

        hh_keys = rng.integers(1, N_HOUSEHOLDS + 1, size=k)
        basket_ids = np.arange(basket_counter, basket_counter + k)
        basket_counter += k

        frames.append(
            pd.DataFrame(
                {
                    "HOUSEHOLD_KEY": hh_keys,
                    "BASKET_ID": basket_ids,
                    "STORE_ID": store_ids[s_idx],
                    "WEEK_NO": week_nos[w_idx],
                    "PRODUCT_ID": spec.product_id,
                    "DEPARTMENT": spec.department,
                    "COMMODITY_DESC": spec.commodity,
                    "SUB_COMMODITY_DESC": spec.sub_commodity,
                    "SEGMENT": spec.segment,
                    "QUANTITY": qty,
                    "SALES_VALUE": sales_value,
                    "COUPON_DISC": coupon_disc,
                    "RETAIL_DISC": retail_disc,
                    "UNIT_COST": spec.unit_cost,
                }
            )
        )

    df = pd.concat(frames, ignore_index=True)
    # Shuffle deterministically so rows are mixed across categories/weeks
    df = df.sample(frac=1.0, random_state=seed).reset_index(drop=True)
    return df
