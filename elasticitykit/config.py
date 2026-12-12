"""Configuration and category taxonomy for the Retail Price Elasticity Simulator."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_RAW_DIR = PROJECT_ROOT / "data" / "raw"
EXCEL_PATH = PROJECT_ROOT / "excel" / "Retail_Price_Elasticity_Simulator.xlsx"
IMAGES_DIR = PROJECT_ROOT / "images"
ASSETS_DIR = PROJECT_ROOT / "assets"
SNAPSHOT_PATH = ASSETS_DIR / "readout_snapshot.json"

N_SYNTHETIC_ROWS = 120_000
N_HOUSEHOLDS = 2_500
N_STORES = 40
N_WEEKS = 102
RANDOM_SEED = 42
PRICE_CHANGE_GRID = [-0.10, -0.08, -0.06, -0.04, -0.02, 0.00, 0.02, 0.04, 0.06, 0.08, 0.10]


@dataclass(frozen=True)
class SubcategorySpec:
    """Specification for a grocery subcategory in the simulation / fallback DGP."""

    product_id: int
    department: str
    commodity: str
    sub_commodity: str
    segment: str
    base_price: float
    unit_cost: float
    base_weekly_store_qty: float
    true_elasticity: float
    substitute: str
    true_cross_elasticity: float
    row_weight: float


SUBCATEGORY_SPECS: tuple[SubcategorySpec, ...] = (
    SubcategorySpec(
        product_id=1001,
        department="DAIRY",
        commodity="FLUID MILK PRODUCTS",
        sub_commodity="Fluid Milk",
        segment="Staple - Inelastic",
        base_price=68.0,
        unit_cost=52.0,
        base_weekly_store_qty=48.0,
        true_elasticity=-0.34,
        substitute="Greek Yogurt",
        true_cross_elasticity=0.14,
        row_weight=0.105,
    ),
    SubcategorySpec(
        product_id=1002,
        department="DAIRY",
        commodity="EGGS",
        sub_commodity="Eggs",
        segment="Staple - Inelastic",
        base_price=96.0,
        unit_cost=71.0,
        base_weekly_store_qty=38.0,
        true_elasticity=-0.41,
        substitute="Sandwich Bread",
        true_cross_elasticity=0.11,
        row_weight=0.095,
    ),
    SubcategorySpec(
        product_id=1003,
        department="BAKERY",
        commodity="BAKED BREAD/BUNS/ROLLS",
        sub_commodity="Sandwich Bread",
        segment="Staple - Inelastic",
        base_price=54.0,
        unit_cost=39.0,
        base_weekly_store_qty=44.0,
        true_elasticity=-0.48,
        substitute="Eggs",
        true_cross_elasticity=0.13,
        row_weight=0.095,
    ),
    SubcategorySpec(
        product_id=1004,
        department="INFANT",
        commodity="INFANT FORMULA",
        sub_commodity="Baby Formula",
        segment="Staple - Inelastic",
        base_price=690.0,
        unit_cost=495.0,
        base_weekly_store_qty=12.0,
        true_elasticity=-0.31,
        substitute="Fluid Milk",
        true_cross_elasticity=0.09,
        row_weight=0.055,
    ),
    SubcategorySpec(
        product_id=1005,
        department="PRODUCE",
        commodity="TROPICAL FRUIT",
        sub_commodity="Fresh Bananas",
        segment="Core - Moderate",
        base_price=62.0,
        unit_cost=43.0,
        base_weekly_store_qty=42.0,
        true_elasticity=-0.82,
        substitute="Greek Yogurt",
        true_cross_elasticity=0.18,
        row_weight=0.085,
    ),
    SubcategorySpec(
        product_id=1006,
        department="DAIRY",
        commodity="YOGURT",
        sub_commodity="Greek Yogurt",
        segment="Core - Moderate",
        base_price=125.0,
        unit_cost=76.0,
        base_weekly_store_qty=26.0,
        true_elasticity=-1.12,
        substitute="Fluid Milk",
        true_cross_elasticity=0.26,
        row_weight=0.080,
    ),
    SubcategorySpec(
        product_id=1007,
        department="BEVERAGES",
        commodity="WATER - CARBONATED/FLAVORED",
        sub_commodity="Sparkling Water",
        segment="Core - Elastic",
        base_price=75.0,
        unit_cost=42.0,
        base_weekly_store_qty=32.0,
        true_elasticity=-1.58,
        substitute="Carbonated Soft Drinks",
        true_cross_elasticity=0.38,
        row_weight=0.075,
    ),
    SubcategorySpec(
        product_id=1008,
        department="SNACKS",
        commodity="BAG SNACKS",
        sub_commodity="Tortilla Chips",
        segment="Core - Elastic",
        base_price=110.0,
        unit_cost=58.0,
        base_weekly_store_qty=28.0,
        true_elasticity=-1.78,
        substitute="Potato Chips",
        true_cross_elasticity=0.44,
        row_weight=0.075,
    ),
    SubcategorySpec(
        product_id=1009,
        department="BEVERAGES",
        commodity="COFFEE",
        sub_commodity="Specialty Coffee",
        segment="Discretionary - Elastic",
        base_price=380.0,
        unit_cost=195.0,
        base_weekly_store_qty=18.0,
        true_elasticity=-1.92,
        substitute="Carbonated Soft Drinks",
        true_cross_elasticity=0.29,
        row_weight=0.065,
    ),
    SubcategorySpec(
        product_id=1010,
        department="FROZEN",
        commodity="ICE CREAM/MILK/SHERBETS",
        sub_commodity="Premium Ice Cream",
        segment="Discretionary - Elastic",
        base_price=260.0,
        unit_cost=122.0,
        base_weekly_store_qty=24.0,
        true_elasticity=-2.18,
        substitute="Specialty Coffee",
        true_cross_elasticity=0.33,
        row_weight=0.080,
    ),
    SubcategorySpec(
        product_id=1011,
        department="SNACKS",
        commodity="POTATO CHIPS",
        sub_commodity="Potato Chips",
        segment="Discretionary - Elastic",
        base_price=50.0,
        unit_cost=24.0,
        base_weekly_store_qty=52.0,
        true_elasticity=-2.05,
        substitute="Tortilla Chips",
        true_cross_elasticity=0.49,
        row_weight=0.095,
    ),
    SubcategorySpec(
        product_id=1012,
        department="BEVERAGES",
        commodity="SOFT DRINKS",
        sub_commodity="Carbonated Soft Drinks",
        segment="Discretionary - Elastic",
        base_price=90.0,
        unit_cost=41.0,
        base_weekly_store_qty=56.0,
        true_elasticity=-2.32,
        substitute="Sparkling Water",
        true_cross_elasticity=0.54,
        row_weight=0.095,
    ),
)

SPEC_BY_NAME: dict[str, SubcategorySpec] = {s.sub_commodity: s for s in SUBCATEGORY_SPECS}
