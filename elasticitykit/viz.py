"""Publication-grade visualizations for price elasticity, log-log fit, margin curves, and cannibalization."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

sns.set_theme(style="whitegrid", context="notebook")
plt.rcParams["font.family"] = "DejaVu Sans"
plt.rcParams["axes.edgecolor"] = "#CBD5E1"
plt.rcParams["axes.linewidth"] = 0.8

COLOR_INELASTIC = "#1B4965"
COLOR_MODERATE = "#5FA8D3"
COLOR_ELASTIC = "#D1495B"
COLOR_GOLD = "#EDAE49"


def generate_all_charts(
    images_dir: Path | str,
    store_week_df: pd.DataFrame,
    coef_df: pd.DataFrame,
    sim_df: pd.DataFrame,
    rec_df: pd.DataFrame,
) -> list[Path]:
    """Generate 4 crisp 300-DPI PNG visualizations with zero overlapping labels."""
    out_dir = Path(images_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    paths = [
        _plot_elasticity_forest(out_dir / "elasticity_forest_plot.png", coef_df),
        _plot_loglog_curves(out_dir / "demand_loglog_curves.png", store_week_df, coef_df),
        _plot_margin_sensitivity(out_dir / "margin_sensitivity_curves.png", sim_df, rec_df),
        _plot_cannibalization_and_lift(out_dir / "cannibalization_and_lift.png", coef_df, rec_df),
    ]
    return paths


def _plot_elasticity_forest(path: Path, coef_df: pd.DataFrame) -> Path:
    df = coef_df.sort_values("ELASTICITY_EPS", ascending=True).reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(10.5, 6.2), dpi=300)

    colors = [
        COLOR_INELASTIC if regime == "Inelastic" else COLOR_ELASTIC
        for regime in df["DEMAND_REGIME"]
    ]
    y_pos = np.arange(len(df))

    ax.barh(y_pos, df["ELASTICITY_EPS"], color=colors, height=0.62, alpha=0.88, edgecolor="none")
    xerr_low = np.maximum(0.0, df["ELASTICITY_EPS"] - df["CI_95_LOW"])
    xerr_high = np.maximum(0.0, df["CI_95_HIGH"] - df["ELASTICITY_EPS"])
    ax.errorbar(
        df["ELASTICITY_EPS"],
        y_pos,
        xerr=[xerr_low, xerr_high],
        fmt="none",
        ecolor="#0F172A",
        elinewidth=1.4,
        capsize=3.5,
    )

    ax.axvline(-1.0, color="#475569", linestyle="--", linewidth=1.3, label="Unit Elastic Threshold (ε = -1.0)")
    ax.axvline(0.0, color="#94A3B8", linestyle="-", linewidth=0.8)

    for i, row in df.iterrows():
        eps = row["ELASTICITY_EPS"]
        ci_low = row["CI_95_LOW"]
        ax.text(
            ci_low - 0.05,
            i,
            f"ε = {eps:.2f} (R²={row['R_SQUARED']:.2f})",
            va="center",
            ha="right",
            fontsize=8.5,
            color="#0F172A",
            fontweight="bold",
        )

    ax.set_yticks(y_pos)
    ax.set_yticklabels(df["SUB_COMMODITY_DESC"], fontsize=9.5, fontweight="bold")
    ax.set_xlim(min(df["CI_95_LOW"].min() - 0.95, -3.35), 0.20)
    ax.set_xlabel("Own-Price Elasticity of Demand (ε) with 95% CI", fontsize=10.5, fontweight="bold")
    ax.set_title(
        "Dunnhumby Log-Log Price Elasticity by Subcategory\n(Inelastic Staples vs. Elastic Categories)",
        fontsize=11.5,
        fontweight="bold",
        pad=12,
        color="#0F172A",
    )

    from matplotlib.patches import Patch

    legend_handles = [
        Patch(facecolor=COLOR_INELASTIC, label="Inelastic Staples (|ε| < 1.0)"),
        Patch(facecolor=COLOR_ELASTIC, label="Elastic Categories (|ε| >= 1.0)"),
        plt.Line2D([0], [0], color="#475569", linestyle="--", linewidth=1.3, label="Unit Elastic Threshold (ε = -1.0)"),
    ]
    ax.legend(
        handles=legend_handles,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.13),
        ncol=3,
        frameon=True,
        facecolor="white",
        framealpha=0.95,
        fontsize=8.8,
    )
    ax.grid(axis="x", linestyle=":", alpha=0.6)
    ax.grid(axis="y", visible=False)

    plt.tight_layout()
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return path


def _plot_loglog_curves(path: Path, store_week_df: pd.DataFrame, coef_df: pd.DataFrame) -> Path:
    featured = ["Fluid Milk", "Baby Formula", "Potato Chips", "Carbonated Soft Drinks"]
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 8.2), dpi=300)
    axes_flat = axes.flatten()

    coef_map = coef_df.set_index("SUB_COMMODITY_DESC")

    for ax, subcat in zip(axes_flat, featured):
        sub = store_week_df[store_week_df["SUB_COMMODITY_DESC"] == subcat]
        row = coef_map.loc[subcat]
        is_inelastic = row["DEMAND_REGIME"] == "Inelastic"
        pt_color = COLOR_INELASTIC if is_inelastic else COLOR_ELASTIC

        # Subsample points if huge for cleaner scatter readability
        plot_df = sub.sample(n=min(len(sub), 850), random_state=42)
        ax.scatter(
            plot_df["LN_PRICE"],
            plot_df["LN_QTY"],
            alpha=0.28,
            s=18,
            color=pt_color,
            edgecolors="none",
        )

        x_line = np.linspace(sub["LN_PRICE"].min(), sub["LN_PRICE"].max(), 100)
        y_line = row["INTERCEPT_LN_B0"] + row["ELASTICITY_EPS"] * x_line
        ax.plot(x_line, y_line, color="#0F172A", linewidth=2.2, label="OLS Log-Log Fit")

        badge_text = (
            f"ε = {row['ELASTICITY_EPS']:.3f}\n"
            f"R² = {row['R_SQUARED']:.3f}\n"
            f"Regime: {row['DEMAND_REGIME']}"
        )
        ax.text(
            0.96,
            0.95,
            badge_text,
            transform=ax.transAxes,
            ha="right",
            va="top",
            fontsize=9,
            fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.4", facecolor="white", edgecolor="#CBD5E1", alpha=0.95),
        )

        ax.set_title(subcat, fontsize=11, fontweight="bold", color="#0F172A", pad=8)
        ax.set_xlabel("ln(Realized Net Unit Price ₹)", fontsize=9.5)
        ax.set_ylabel("ln(Store-Week Units)", fontsize=9.5)
        ax.grid(True, linestyle=":", alpha=0.5)

    fig.suptitle(
        "Log-Log Demand Curves: ln(Q) = ln(b0) + ε·ln(P) Across Store-Week Observations",
        fontsize=13,
        fontweight="bold",
        y=0.98,
        color="#0F172A",
    )
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(path, dpi=300)
    plt.close(fig)
    return path


def _plot_margin_sensitivity(path: Path, sim_df: pd.DataFrame, rec_df: pd.DataFrame) -> Path:
    selected = [
        "Fluid Milk",
        "Baby Formula",
        "Greek Yogurt",
        "Specialty Coffee",
        "Potato Chips",
        "Carbonated Soft Drinks",
    ]
    palette = {
        "Fluid Milk": "#1B4965",
        "Baby Formula": "#2C7DA0",
        "Greek Yogurt": "#468FAF",
        "Specialty Coffee": "#E09F3E",
        "Potato Chips": "#D1495B",
        "Carbonated Soft Drinks": "#8C1C13",
    }

    fig, ax = plt.subplots(figsize=(10.8, 6.2), dpi=300)
    rec_map = rec_df.set_index("SUB_COMMODITY_DESC")

    for subcat in selected:
        sub = sim_df[sim_df["SUB_COMMODITY_DESC"] == subcat].sort_values("PCT_CHANGE")
        x_pct = sub["PCT_CHANGE"] * 100.0
        y_lift = sub["MARGIN_LIFT_PCT"] * 100.0
        eps = float(rec_map.loc[subcat, "ELASTICITY_EPS"])
        opt_x = float(rec_map.loc[subcat, "OPT_PCT_CHANGE"]) * 100.0
        opt_y = float(rec_map.loc[subcat, "MARGIN_LIFT_PCT"]) * 100.0

        ax.plot(
            x_pct,
            y_lift,
            marker="o",
            markersize=4.5,
            linewidth=2.2,
            color=palette[subcat],
            label=f"{subcat} (ε={eps:.2f}, opt={opt_x:+.0f}%)",
        )
        ax.scatter([opt_x], [opt_y], s=90, color=palette[subcat], edgecolors="#0F172A", linewidth=1.3, zorder=5)

    ax.axhline(0.0, color="#64748B", linestyle="--", linewidth=1.1)
    ax.axvline(0.0, color="#94A3B8", linestyle=":", linewidth=1.0)
    ax.set_xlabel("Price Change Scenario (%)", fontsize=10.5, fontweight="bold")
    ax.set_ylabel("Rupee Margin Lift vs. Baseline (%)", fontsize=10.5, fontweight="bold")
    ax.set_title(
        "Margin Sensitivity Curves (-10% to +10%): Inelastic Price Increases vs. Elastic Promo Cuts",
        fontsize=12,
        fontweight="bold",
        pad=12,
        color="#0F172A",
    )
    ax.set_xticks([-10, -8, -6, -4, -2, 0, 2, 4, 6, 8, 10])
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2, frameon=True, fontsize=9)
    ax.grid(True, linestyle=":", alpha=0.55)

    plt.tight_layout()
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return path


def _plot_cannibalization_and_lift(path: Path, coef_df: pd.DataFrame, rec_df: pd.DataFrame) -> Path:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 6.0), dpi=300)

    # Left: Cross-price cannibalization gamma
    c_sorted = coef_df.sort_values("CROSS_ELASTICITY_GAMMA", ascending=True).reset_index(drop=True)
    y1 = np.arange(len(c_sorted))
    bars1 = ax1.barh(y1, c_sorted["CROSS_ELASTICITY_GAMMA"], color="#2C7DA0", height=0.62, alpha=0.9)
    labels1 = [f"{r['SUB_COMMODITY_DESC']}\n(vs {r['SUBSTITUTE_CATEGORY']})" for _, r in c_sorted.iterrows()]
    ax1.set_yticks(y1)
    ax1.set_yticklabels(labels1, fontsize=8.3)
    ax1.set_xlabel("Cross-Price Elasticity (γ)", fontsize=10, fontweight="bold")
    ax1.set_title("Cross-Category Cannibalization Spillover (γ)", fontsize=11, fontweight="bold", pad=10)
    max_g = float(c_sorted["CROSS_ELASTICITY_GAMMA"].max())
    ax1.set_xlim(0, max_g * 1.24)
    for bar, val in zip(bars1, c_sorted["CROSS_ELASTICITY_GAMMA"]):
        ax1.text(val + 0.012, bar.get_y() + bar.get_height() / 2, f"+{val:.2f}", va="center", ha="left", fontsize=8.5, fontweight="bold")
    ax1.grid(axis="x", linestyle=":", alpha=0.55)
    ax1.grid(axis="y", visible=False)

    # Right: Optimal Rupee Margin Lift (₹ Lakhs) by Subcategory
    r_sorted = rec_df.sort_values("MARGIN_LIFT", ascending=True).reset_index(drop=True)
    y2 = np.arange(len(r_sorted))
    lift_lakhs = r_sorted["MARGIN_LIFT"] / 100_000.0
    bar_colors = [
        COLOR_INELASTIC if opt > 0 else COLOR_ELASTIC
        for opt in r_sorted["OPT_PCT_CHANGE"]
    ]
    bars2 = ax2.barh(y2, lift_lakhs, color=bar_colors, height=0.62, alpha=0.9)
    ax2.set_yticks(y2)
    ax2.set_yticklabels(r_sorted["SUB_COMMODITY_DESC"], fontsize=8.8, fontweight="bold")
    ax2.set_xlabel("Projected Rupee Margin Lift (₹ Lakhs)", fontsize=10, fontweight="bold")
    ax2.set_title("Optimal Pricing Margin Lift by Subcategory", fontsize=11, fontweight="bold", pad=10)
    max_l = float(lift_lakhs.max())
    ax2.set_xlim(0, max_l * 1.42)
    for bar, (_, row) in zip(bars2, r_sorted.iterrows()):
        val = row["MARGIN_LIFT"] / 100_000.0
        opt_pct = row["OPT_PCT_CHANGE"] * 100.0
        ax2.text(
            val + max_l * 0.02,
            bar.get_y() + bar.get_height() / 2,
            f"₹{val:.2f}L ({opt_pct:+.0f}%)",
            va="center",
            ha="left",
            fontsize=8.3,
            fontweight="bold",
        )
    ax2.grid(axis="x", linestyle=":", alpha=0.55)
    ax2.grid(axis="y", visible=False)

    from matplotlib.patches import Patch

    ax2.legend(
        handles=[
            Patch(facecolor=COLOR_INELASTIC, label="Price Increase Recommended"),
            Patch(facecolor=COLOR_ELASTIC, label="Tactical Promo Cut Recommended"),
        ],
        loc="lower right",
        fontsize=8.3,
        frameon=True,
        facecolor="white",
    )

    fig.suptitle(
        "Cross-Cannibalization Exposure & Portfolio Margin Opportunity",
        fontsize=12.5,
        fontweight="bold",
        y=0.99,
        color="#0F172A",
    )
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(path, dpi=300)
    plt.close(fig)
    return path
