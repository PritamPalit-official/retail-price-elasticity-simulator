"""OpenPyXL 4-tab financial pricing & margin workbook builder with live Excel formulas."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

# Styling palette
NAVY_DARK = "1B365D"
BLUE_ACCENT = "2F5597"
SLATE_LIGHT = "EDF2F8"
ZEBRA_FILL = "F7FAFC"
TOTAL_FILL = "D9E2F3"
GREEN_SOFT = "E2EFDA"
GREEN_TEXT = "1E6B34"
RED_SOFT = "FCE4D6"
RED_TEXT = "9C0006"
BORDER_GRAY = "CBD5E1"

FONT_TITLE = Font(name="Calibri", size=15, bold=True, color="FFFFFF")
FONT_SUBTITLE = Font(name="Calibri", size=10, italic=True, color="334155")
FONT_SECTION = Font(name="Calibri", size=11, bold=True, color=NAVY_DARK)
FONT_HEADER = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
FONT_BODY = Font(name="Calibri", size=10, bold=False, color="0F172A")
FONT_BOLD = Font(name="Calibri", size=10, bold=True, color="0F172A")

FILL_NAVY = PatternFill(start_color=NAVY_DARK, end_color=NAVY_DARK, fill_type="solid")
FILL_BLUE = PatternFill(start_color=BLUE_ACCENT, end_color=BLUE_ACCENT, fill_type="solid")
FILL_SLATE = PatternFill(start_color=SLATE_LIGHT, end_color=SLATE_LIGHT, fill_type="solid")
FILL_ZEBRA = PatternFill(start_color=ZEBRA_FILL, end_color=ZEBRA_FILL, fill_type="solid")
FILL_TOTAL = PatternFill(start_color=TOTAL_FILL, end_color=TOTAL_FILL, fill_type="solid")
FILL_GREEN = PatternFill(start_color=GREEN_SOFT, end_color=GREEN_SOFT, fill_type="solid")
FILL_RED = PatternFill(start_color=RED_SOFT, end_color=RED_SOFT, fill_type="solid")

THIN_SIDE = Side(border_style="thin", color=BORDER_GRAY)
MED_NAVY = Side(border_style="medium", color=NAVY_DARK)
BORDER_DATA = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)
BORDER_TOTAL = Border(top=THIN_SIDE, bottom=MED_NAVY, left=THIN_SIDE, right=THIN_SIDE)

FMT_INR = "₹#,##0"
FMT_INR_DEC = "₹#,##0.00"
FMT_INT = "#,##0"
FMT_PCT = "0.0%"
FMT_PCT_SIGNED = "+0.0%;-0.0%;0.0%"
FMT_ELAST = "0.000"
FMT_DEC2 = "0.00"


def _style_banner(ws, max_col: int, title: str, subtitle: str) -> None:
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
    c1 = ws.cell(row=1, column=1, value=title)
    c1.font = FONT_TITLE
    c1.fill = FILL_NAVY
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 28

    c2 = ws.cell(row=2, column=1, value=subtitle)
    c2.font = FONT_SUBTITLE
    c2.fill = FILL_SLATE
    c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 20


def _style_header_row(ws, row_idx: int, headers: list[str]) -> None:
    ws.row_dimensions[row_idx].height = 26
    for col_idx, text in enumerate(headers, start=1):
        cell = ws.cell(row=row_idx, column=col_idx, value=text)
        cell.font = FONT_HEADER
        cell.fill = FILL_BLUE
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BORDER_DATA


def _auto_fit_columns(ws, min_width: int = 11, max_width: int = 34) -> None:
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = 0
        for cell in col:
            if cell.row <= 2:
                continue
            val = cell.value
            if val is None:
                continue
            text = str(val)
            if text.startswith("="):
                # Approximate displayed width for formula cells
                max_len = max(max_len, 13)
            else:
                max_len = max(max_len, len(text))
        ws.column_dimensions[col_letter].width = min(max(max_len + 4, min_width), max_width)


def build_pricing_workbook(
    output_path: Path | str,
    summary_df: pd.DataFrame,
    coef_df: pd.DataFrame,
    sim_df: pd.DataFrame,
    rec_df: pd.DataFrame,
    metadata: dict[str, Any],
) -> Path:
    """Create the 4-tab styled OpenPyXL pricing workbook with live Excel formulas."""
    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    # Create the 4 exact required sheets
    ws_exec = wb.active
    ws_exec.title = "Executive_Summary"
    ws_coef = wb.create_sheet("Elasticity_Coefficients")
    ws_sens = wb.create_sheet("Sensitivity_Matrix_-10_to_+10")
    ws_rec = wb.create_sheet("Top_Recommendations")

    for ws in (ws_exec, ws_coef, ws_sens, ws_rec):
        ws.views.sheetView[0].showGridLines = True

    # Order coef_df merged with baseline metrics consistently
    coef_merged = (
        coef_df.merge(
            summary_df[["SUB_COMMODITY_DESC", "BASE_QTY", "BASE_NET_PRICE", "UNIT_COST"]],
            on="SUB_COMMODITY_DESC",
            how="inner",
        )
        .sort_values("ELASTICITY_EPS", ascending=False)
        .reset_index(drop=True)
    )
    n_cats = len(coef_merged)
    last_coef_row = 4 + n_cats
    tot_coef_row = last_coef_row + 1

    # =========================================================================
    # TAB 2: Elasticity_Coefficients
    # =========================================================================
    _style_banner(
        ws_coef,
        15,
        "Dunnhumby Log-Log Price Elasticity & Cross-Cannibalization Coefficients",
        "OLS Model: ln(Q) = ln(b0) + ε * ln(P) | Store-Week-Subcategory Panel | Realized Net Price = (SALES_VALUE - COUPON_DISC) / QUANTITY",
    )
    coef_headers = [
        "Subcategory",
        "Segment",
        "Store-Weeks (N)",
        "Base Units",
        "Base Net Price (₹)",
        "Unit Cost (₹)",
        "Unit Margin (₹)",
        "Base Revenue (₹)",
        "Base Rupee Margin (₹)",
        "Own Elasticity (ε)",
        "R²",
        "t-Stat",
        "Substitute Category",
        "Cross-Price (γ)",
        "Demand Regime",
    ]
    _style_header_row(ws_coef, 4, coef_headers)
    ws_coef.freeze_panes = "B5"

    for idx, row in coef_merged.iterrows():
        r = 5 + idx
        ws_coef.row_dimensions[r].height = 20
        fill = FILL_ZEBRA if idx % 2 == 1 else PatternFill(fill_type=None)

        vals = [
            row["SUB_COMMODITY_DESC"],
            row["SEGMENT"],
            int(row["N_STORE_WEEKS"]),
            float(row["BASE_QTY"]),
            float(row["BASE_NET_PRICE"]),
            float(row["UNIT_COST"]),
            f"=E{r}-F{r}",
            f"=D{r}*E{r}",
            f"=D{r}*G{r}",
            float(row["ELASTICITY_EPS"]),
            float(row["R_SQUARED"]),
            float(row["T_STAT"]),
            row["SUBSTITUTE_CATEGORY"],
            float(row["CROSS_ELASTICITY_GAMMA"]),
            f'=IF(J{r}>-1,"Inelastic","Elastic")',
        ]
        fmts = [
            None,
            None,
            FMT_INT,
            FMT_INT,
            FMT_INR_DEC,
            FMT_INR_DEC,
            FMT_INR_DEC,
            FMT_INR,
            FMT_INR,
            FMT_ELAST,
            FMT_PCT,
            FMT_DEC2,
            None,
            FMT_ELAST,
            None,
        ]
        for c_idx, (v, fmt) in enumerate(zip(vals, fmts), start=1):
            cell = ws_coef.cell(row=r, column=c_idx, value=v)
            cell.font = FONT_BOLD if c_idx == 1 else FONT_BODY
            if fill.fill_type:
                cell.fill = fill
            cell.border = BORDER_DATA
            if fmt:
                cell.number_format = fmt
            cell.alignment = Alignment(
                horizontal="left" if c_idx in (1, 2, 13) else ("center" if c_idx == 15 else "right"),
                vertical="center",
            )

    # Totals row on Elasticity_Coefficients
    ws_coef.row_dimensions[tot_coef_row].height = 22
    tot_vals = [
        "Portfolio Total / Average",
        "All 12 Subcategories",
        f"=SUM(C5:C{last_coef_row})",
        f"=SUM(D5:D{last_coef_row})",
        f"=H{tot_coef_row}/D{tot_coef_row}",
        f"=(H{tot_coef_row}-I{tot_coef_row})/D{tot_coef_row}",
        f"=E{tot_coef_row}-F{tot_coef_row}",
        f"=SUM(H5:H{last_coef_row})",
        f"=SUM(I5:I{last_coef_row})",
        f"=AVERAGE(J5:J{last_coef_row})",
        f"=AVERAGE(K5:K{last_coef_row})",
        f"=AVERAGE(L5:L{last_coef_row})",
        "-",
        f"=AVERAGE(N5:N{last_coef_row})",
        "-",
    ]
    tot_fmts = [
        None,
        None,
        FMT_INT,
        FMT_INT,
        FMT_INR_DEC,
        FMT_INR_DEC,
        FMT_INR_DEC,
        FMT_INR,
        FMT_INR,
        FMT_ELAST,
        FMT_PCT,
        FMT_DEC2,
        None,
        FMT_ELAST,
        None,
    ]
    for c_idx, (v, fmt) in enumerate(zip(tot_vals, tot_fmts), start=1):
        cell = ws_coef.cell(row=tot_coef_row, column=c_idx, value=v)
        cell.font = FONT_BOLD
        cell.fill = FILL_TOTAL
        cell.border = BORDER_TOTAL
        if fmt:
            cell.number_format = fmt
        cell.alignment = Alignment(
            horizontal="left" if c_idx in (1, 2) else ("center" if c_idx in (13, 15) else "right"),
            vertical="center",
        )

    ws_coef.conditional_formatting.add(
        f"O5:O{last_coef_row}",
        CellIsRule(operator="equal", formula=['"Inelastic"'], fill=FILL_GREEN, font=Font(bold=True, color=GREEN_TEXT)),
    )
    ws_coef.conditional_formatting.add(
        f"O5:O{last_coef_row}",
        CellIsRule(operator="equal", formula=['"Elastic"'], fill=FILL_RED, font=Font(bold=True, color=RED_TEXT)),
    )

    # =========================================================================
    # TAB 3: Sensitivity_Matrix_-10_to_+10
    # =========================================================================
    _style_banner(
        ws_sens,
        15,
        "Price Sensitivity Matrix (-10% to +10%): Live Rupee Margin Lift Simulation",
        "All matrix cells evaluate live Excel formulas: NewQty = BaseQty * POWER(1 + Pct, ε) | MarginLift = NewQty * (NewPrice - UnitCost) - BaseMargin",
    )

    pct_steps = sorted(sim_df["PCT_CHANGE"].unique().tolist())
    ws_sens.cell(row=3, column=1, value="1. Portfolio Rupee Margin Lift Matrix (₹) Across -10% to +10% Price Scenarios").font = FONT_SECTION
    ws_sens.row_dimensions[3].height = 22

    # Row 4 headers: A=Subcategory, B=Elasticity, C..M = numeric pct_steps, N=Max Lift, O=Optimal %
    ws_sens.row_dimensions[4].height = 26
    fixed_left = ["Subcategory", "Elasticity (ε)"]
    for col_idx, text in enumerate(fixed_left, start=1):
        cell = ws_sens.cell(row=4, column=col_idx, value=text)
        cell.font = FONT_HEADER
        cell.fill = FILL_BLUE
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BORDER_DATA

    for step_idx, pct in enumerate(pct_steps):
        col_idx = 3 + step_idx
        cell = ws_sens.cell(row=4, column=col_idx, value=float(pct))
        cell.font = FONT_HEADER
        cell.fill = FILL_BLUE
        cell.number_format = FMT_PCT_SIGNED
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = BORDER_DATA

    for offset, text in enumerate(["Max Margin Lift (₹)", "Optimal Price Δ"], start=3 + len(pct_steps)):
        cell = ws_sens.cell(row=4, column=offset, value=text)
        cell.font = FONT_HEADER
        cell.fill = FILL_NAVY
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BORDER_DATA

    ws_sens.freeze_panes = "C5"

    first_step_col = get_column_letter(3)
    last_step_col = get_column_letter(2 + len(pct_steps))
    max_col_letter = get_column_letter(3 + len(pct_steps))
    opt_col_letter = get_column_letter(4 + len(pct_steps))

    for idx, row in coef_merged.iterrows():
        r = 5 + idx
        ws_sens.row_dimensions[r].height = 20
        fill = FILL_ZEBRA if idx % 2 == 1 else PatternFill(fill_type=None)

        c_sub = ws_sens.cell(row=r, column=1, value=row["SUB_COMMODITY_DESC"])
        c_sub.font = FONT_BOLD
        c_sub.border = BORDER_DATA
        if fill.fill_type:
            c_sub.fill = fill
        c_sub.alignment = Alignment(horizontal="left", vertical="center")

        c_eps = ws_sens.cell(
            row=r,
            column=2,
            value=f"=INDEX(Elasticity_Coefficients!$J$5:$J${last_coef_row},MATCH($A{r},Elasticity_Coefficients!$A$5:$A${last_coef_row},0))",
        )
        c_eps.font = FONT_BODY
        c_eps.number_format = FMT_ELAST
        c_eps.border = BORDER_DATA
        if fill.fill_type:
            c_eps.fill = fill
        c_eps.alignment = Alignment(horizontal="right", vertical="center")

        base_qty_expr = f"INDEX(Elasticity_Coefficients!$D$5:$D${last_coef_row},MATCH($A{r},Elasticity_Coefficients!$A$5:$A${last_coef_row},0))"
        base_price_expr = f"INDEX(Elasticity_Coefficients!$E$5:$E${last_coef_row},MATCH($A{r},Elasticity_Coefficients!$A$5:$A${last_coef_row},0))"
        unit_cost_expr = f"INDEX(Elasticity_Coefficients!$F$5:$F${last_coef_row},MATCH($A{r},Elasticity_Coefficients!$A$5:$A${last_coef_row},0))"
        base_margin_expr = f"INDEX(Elasticity_Coefficients!$I$5:$I${last_coef_row},MATCH($A{r},Elasticity_Coefficients!$A$5:$A${last_coef_row},0))"

        for step_idx in range(len(pct_steps)):
            col_idx = 3 + step_idx
            col_let = get_column_letter(col_idx)
            formula = (
                f"=({base_qty_expr}*POWER(1+{col_let}$4,$B{r})"
                f"*({base_price_expr}*(1+{col_let}$4)-{unit_cost_expr}))"
                f"-{base_margin_expr}"
            )
            cell = ws_sens.cell(row=r, column=col_idx, value=formula)
            cell.font = FONT_BODY
            cell.number_format = FMT_INR
            cell.border = BORDER_DATA
            cell.alignment = Alignment(horizontal="right", vertical="center")

        c_max = ws_sens.cell(row=r, column=3 + len(pct_steps), value=f"=MAX({first_step_col}{r}:{last_step_col}{r})")
        c_max.font = FONT_BOLD
        c_max.fill = FILL_GREEN
        c_max.number_format = FMT_INR
        c_max.border = BORDER_DATA
        c_max.alignment = Alignment(horizontal="right", vertical="center")

        c_opt = ws_sens.cell(
            row=r,
            column=4 + len(pct_steps),
            value=f"=INDEX(${first_step_col}$4:${last_step_col}$4,1,MATCH({max_col_letter}{r},{first_step_col}{r}:{last_step_col}{r},0))",
        )
        c_opt.font = FONT_BOLD
        c_opt.fill = FILL_SLATE
        c_opt.number_format = FMT_PCT_SIGNED
        c_opt.border = BORDER_DATA
        c_opt.alignment = Alignment(horizontal="center", vertical="center")

    # Matrix Total row
    tot_sens_row = 5 + n_cats
    ws_sens.row_dimensions[tot_sens_row].height = 22
    c_tot_lbl = ws_sens.cell(row=tot_sens_row, column=1, value="Portfolio Total Margin Lift (₹)")
    c_tot_lbl.font = FONT_BOLD
    c_tot_lbl.fill = FILL_TOTAL
    c_tot_lbl.border = BORDER_TOTAL

    c_tot_eps = ws_sens.cell(row=tot_sens_row, column=2, value=f"=AVERAGE(B5:B{tot_sens_row-1})")
    c_tot_eps.font = FONT_BOLD
    c_tot_eps.fill = FILL_TOTAL
    c_tot_eps.border = BORDER_TOTAL
    c_tot_eps.number_format = FMT_ELAST

    for step_idx in range(len(pct_steps) + 1):
        col_idx = 3 + step_idx
        col_let = get_column_letter(col_idx)
        c_sum = ws_sens.cell(row=tot_sens_row, column=col_idx, value=f"=SUM({col_let}5:{col_let}{tot_sens_row-1})")
        c_sum.font = FONT_BOLD
        c_sum.fill = FILL_TOTAL
        c_sum.border = BORDER_TOTAL
        c_sum.number_format = FMT_INR
        c_sum.alignment = Alignment(horizontal="right", vertical="center")

    c_tot_opt = ws_sens.cell(row=tot_sens_row, column=4 + len(pct_steps), value="-")
    c_tot_opt.font = FONT_BOLD
    c_tot_opt.fill = FILL_TOTAL
    c_tot_opt.border = BORDER_TOTAL
    c_tot_opt.alignment = Alignment(horizontal="center", vertical="center")

    # Color scale on the 2D matrix body
    ws_sens.conditional_formatting.add(
        f"{first_step_col}5:{last_step_col}{tot_sens_row-1}",
        ColorScaleRule(
            start_type="min",
            start_color="F8696B",
            mid_type="num",
            mid_value=0,
            mid_color="FFFFFF",
            end_type="max",
            end_color="63BE7B",
        ),
    )

    # Section 2 on Sensitivity sheet: Detailed Scenario Table (132 rows)
    det_title_row = tot_sens_row + 2
    ws_sens.cell(
        row=det_title_row,
        column=1,
        value="2. Granular Price-Volume-Margin Scenario Schedule (All Subcategories × -10% to +10%)",
    ).font = FONT_SECTION
    ws_sens.row_dimensions[det_title_row].height = 22

    det_hdr_row = det_title_row + 1
    det_headers = [
        "Subcategory",
        "Price Δ (%)",
        "Base Qty",
        "Base Price (₹)",
        "Unit Cost (₹)",
        "Elasticity (ε)",
        "New Price (₹)",
        "New Qty",
        "New Revenue (₹)",
        "New Margin (₹)",
        "Base Margin (₹)",
        "Margin Lift (₹)",
        "Margin Lift (%)",
    ]
    _style_header_row(ws_sens, det_hdr_row, det_headers)

    sim_sorted = sim_df.sort_values(["SUB_COMMODITY_DESC", "PCT_CHANGE"]).reset_index(drop=True)
    for s_idx, srow in sim_sorted.iterrows():
        r = det_hdr_row + 1 + s_idx
        ws_sens.row_dimensions[r].height = 19
        fill = FILL_ZEBRA if s_idx % 2 == 1 else PatternFill(fill_type=None)

        vals = [
            srow["SUB_COMMODITY_DESC"],
            float(srow["PCT_CHANGE"]),
            f"=INDEX(Elasticity_Coefficients!$D$5:$D${last_coef_row},MATCH(A{r},Elasticity_Coefficients!$A$5:$A${last_coef_row},0))",
            f"=INDEX(Elasticity_Coefficients!$E$5:$E${last_coef_row},MATCH(A{r},Elasticity_Coefficients!$A$5:$A${last_coef_row},0))",
            f"=INDEX(Elasticity_Coefficients!$F$5:$F${last_coef_row},MATCH(A{r},Elasticity_Coefficients!$A$5:$A${last_coef_row},0))",
            f"=INDEX(Elasticity_Coefficients!$J$5:$J${last_coef_row},MATCH(A{r},Elasticity_Coefficients!$A$5:$A${last_coef_row},0))",
            f"=D{r}*(1+B{r})",
            f"=C{r}*POWER(1+B{r},F{r})",
            f"=G{r}*H{r}",
            f"=H{r}*(G{r}-E{r})",
            f"=INDEX(Elasticity_Coefficients!$I$5:$I${last_coef_row},MATCH(A{r},Elasticity_Coefficients!$A$5:$A${last_coef_row},0))",
            f"=J{r}-K{r}",
            f"=L{r}/K{r}",
        ]
        fmts = [
            None,
            FMT_PCT_SIGNED,
            FMT_INT,
            FMT_INR_DEC,
            FMT_INR_DEC,
            FMT_ELAST,
            FMT_INR_DEC,
            FMT_INT,
            FMT_INR,
            FMT_INR,
            FMT_INR,
            FMT_INR,
            FMT_PCT_SIGNED,
        ]
        for c_idx, (v, fmt) in enumerate(zip(vals, fmts), start=1):
            cell = ws_sens.cell(row=r, column=c_idx, value=v)
            cell.font = FONT_BODY
            if fill.fill_type:
                cell.fill = fill
            cell.border = BORDER_DATA
            if fmt:
                cell.number_format = fmt
            cell.alignment = Alignment(
                horizontal="left" if c_idx == 1 else ("center" if c_idx == 2 else "right"),
                vertical="center",
            )

    # =========================================================================
    # TAB 4: Top_Recommendations
    # =========================================================================
    _style_banner(
        ws_rec,
        13,
        "Margin-Optimal Pricing Recommendations Ranked by Rupee Margin Lift (₹)",
        "Dynamically linked to Sensitivity_Matrix_-10_to_+10 and Elasticity_Coefficients via INDEX/MATCH and POWER formulas",
    )
    rec_headers = [
        "Rank",
        "Subcategory",
        "Demand Regime",
        "Elasticity (ε)",
        "Base Net Price (₹)",
        "Optimal Price Δ",
        "Recommended Price (₹)",
        "Projected Qty",
        "Projected Revenue (₹)",
        "Projected Margin (₹)",
        "Margin Lift (₹)",
        "Margin Lift (%)",
        "Strategic Action",
    ]
    _style_header_row(ws_rec, 4, rec_headers)
    ws_rec.freeze_panes = "C5"

    sens_end_row = 4 + n_cats
    for idx, row in rec_df.iterrows():
        r = 5 + idx
        ws_rec.row_dimensions[r].height = 21
        fill = FILL_ZEBRA if idx % 2 == 1 else PatternFill(fill_type=None)

        vals = [
            idx + 1,
            row["SUB_COMMODITY_DESC"],
            f"=INDEX(Elasticity_Coefficients!$O$5:$O${last_coef_row},MATCH(B{r},Elasticity_Coefficients!$A$5:$A${last_coef_row},0))",
            f"=INDEX(Elasticity_Coefficients!$J$5:$J${last_coef_row},MATCH(B{r},Elasticity_Coefficients!$A$5:$A${last_coef_row},0))",
            f"=INDEX(Elasticity_Coefficients!$E$5:$E${last_coef_row},MATCH(B{r},Elasticity_Coefficients!$A$5:$A${last_coef_row},0))",
            f"=INDEX('Sensitivity_Matrix_-10_to_+10'!${opt_col_letter}$5:${opt_col_letter}${sens_end_row},MATCH(B{r},'Sensitivity_Matrix_-10_to_+10'!$A$5:$A${sens_end_row},0))",
            f"=E{r}*(1+F{r})",
            f"=INDEX(Elasticity_Coefficients!$D$5:$D${last_coef_row},MATCH(B{r},Elasticity_Coefficients!$A$5:$A${last_coef_row},0))*POWER(1+F{r},D{r})",
            f"=G{r}*H{r}",
            f"=H{r}*(G{r}-INDEX(Elasticity_Coefficients!$F$5:$F${last_coef_row},MATCH(B{r},Elasticity_Coefficients!$A$5:$A${last_coef_row},0)))",
            f"=J{r}-INDEX(Elasticity_Coefficients!$I$5:$I${last_coef_row},MATCH(B{r},Elasticity_Coefficients!$A$5:$A${last_coef_row},0))",
            f"=K{r}/INDEX(Elasticity_Coefficients!$I$5:$I${last_coef_row},MATCH(B{r},Elasticity_Coefficients!$A$5:$A${last_coef_row},0))",
            f'=IF(F{r}>0,"Take Price Up",IF(F{r}<0,"Tactical Promo / Cut","Hold Price"))',
        ]
        fmts = [
            "0",
            None,
            None,
            FMT_ELAST,
            FMT_INR_DEC,
            FMT_PCT_SIGNED,
            FMT_INR_DEC,
            FMT_INT,
            FMT_INR,
            FMT_INR,
            FMT_INR,
            FMT_PCT_SIGNED,
            None,
        ]
        for c_idx, (v, fmt) in enumerate(zip(vals, fmts), start=1):
            cell = ws_rec.cell(row=r, column=c_idx, value=v)
            cell.font = FONT_BOLD if c_idx in (2, 11) else FONT_BODY
            if fill.fill_type:
                cell.fill = fill
            cell.border = BORDER_DATA
            if fmt:
                cell.number_format = fmt
            cell.alignment = Alignment(
                horizontal="center" if c_idx in (1, 3, 6, 13) else ("left" if c_idx == 2 else "right"),
                vertical="center",
            )

    last_rec_row = 4 + n_cats
    tot_rec_row = last_rec_row + 1
    ws_rec.row_dimensions[tot_rec_row].height = 22
    rec_tot_vals = [
        "-",
        "Portfolio Optimal Total",
        "-",
        f"=AVERAGE(D5:D{last_rec_row})",
        f"=SUMPRODUCT(E5:E{last_rec_row},H5:H{last_rec_row})/H{tot_rec_row}",
        "-",
        f"=I{tot_rec_row}/H{tot_rec_row}",
        f"=SUM(H5:H{last_rec_row})",
        f"=SUM(I5:I{last_rec_row})",
        f"=SUM(J5:J{last_rec_row})",
        f"=SUM(K5:K{last_rec_row})",
        f"=K{tot_rec_row}/(J{tot_rec_row}-K{tot_rec_row})",
        "Optimal Mix",
    ]
    rec_tot_fmts = [
        None,
        None,
        None,
        FMT_ELAST,
        FMT_INR_DEC,
        None,
        FMT_INR_DEC,
        FMT_INT,
        FMT_INR,
        FMT_INR,
        FMT_INR,
        FMT_PCT_SIGNED,
        None,
    ]
    for c_idx, (v, fmt) in enumerate(zip(rec_tot_vals, rec_tot_fmts), start=1):
        cell = ws_rec.cell(row=tot_rec_row, column=c_idx, value=v)
        cell.font = FONT_BOLD
        cell.fill = FILL_TOTAL
        cell.border = BORDER_TOTAL
        if fmt:
            cell.number_format = fmt
        cell.alignment = Alignment(
            horizontal="center" if c_idx in (1, 3, 6, 13) else ("left" if c_idx == 2 else "right"),
            vertical="center",
        )

    ws_rec.conditional_formatting.add(
        f"M5:M{last_rec_row}",
        CellIsRule(operator="equal", formula=['"Take Price Up"'], fill=FILL_GREEN, font=Font(bold=True, color=GREEN_TEXT)),
    )
    ws_rec.conditional_formatting.add(
        f"M5:M{last_rec_row}",
        CellIsRule(operator="equal", formula=['"Tactical Promo / Cut"'], fill=FILL_SLATE, font=Font(bold=True, color=NAVY_DARK)),
    )

    # =========================================================================
    # TAB 1: Executive_Summary
    # =========================================================================
    _style_banner(
        ws_exec,
        7,
        "Retail Price Elasticity, Cross-Cannibalization & Margin Simulator",
        f"Source: {metadata.get('data_source', 'Dunnhumby')} | {metadata.get('raw_rows', 0):,} Raw Baskets -> {metadata.get('valid_rows', 0):,} Valid Baskets ({metadata.get('stockout_rows_removed', 0):,} Stockouts Filtered)",
    )
    ws_exec.freeze_panes = "A4"

    # Dataset Coverage Card (Rows 4..8)
    ws_exec.cell(row=4, column=1, value="Dataset & Econometric Scope").font = FONT_SECTION
    ws_exec.cell(row=4, column=4, value="Portfolio Financial Impact (Live Formula Links)").font = FONT_SECTION
    ws_exec.row_dimensions[4].height = 22

    scope_rows = [
        ("Raw Transaction Rows", metadata.get("raw_rows", 0), FMT_INT),
        ("Stockout Rows Filtered (QTY <= 0)", metadata.get("stockout_rows_removed", 0), FMT_INT),
        ("Valid Net-Price Rows", metadata.get("valid_rows", 0), FMT_INT),
        ("Unique Households", metadata.get("n_households", 0), FMT_INT),
        ("Stores × Weeks", f"{metadata.get('n_stores', 0)} Stores × {metadata.get('n_weeks', 0)} Weeks", None),
        ("Subcategories Modeled", f"=COUNTA(Elasticity_Coefficients!A5:A{last_coef_row})", FMT_INT),
    ]
    kpi_rows = [
        ("Baseline Portfolio Revenue (₹)", f"=Elasticity_Coefficients!H{tot_coef_row}", FMT_INR),
        ("Optimal Portfolio Revenue (₹)", f"=Top_Recommendations!I{tot_rec_row}", FMT_INR),
        ("Baseline Rupee Margin (₹)", f"=Elasticity_Coefficients!I{tot_coef_row}", FMT_INR),
        ("Optimal Rupee Margin (₹)", f"=Top_Recommendations!J{tot_rec_row}", FMT_INR),
        ("Total Rupee Margin Lift (₹)", f"=Top_Recommendations!K{tot_rec_row}", FMT_INR),
        ("Portfolio Margin Lift (%)", f"=Top_Recommendations!L{tot_rec_row}", FMT_PCT_SIGNED),
    ]

    for i in range(6):
        r = 5 + i
        ws_exec.row_dimensions[r].height = 20
        s_lbl, s_val, s_fmt = scope_rows[i]
        c_sl = ws_exec.cell(row=r, column=1, value=s_lbl)
        c_sl.font = FONT_BODY
        c_sl.fill = FILL_SLATE
        c_sl.border = BORDER_DATA

        c_sv = ws_exec.cell(row=r, column=2, value=s_val)
        c_sv.font = FONT_BOLD
        c_sv.border = BORDER_DATA
        c_sv.alignment = Alignment(horizontal="right", vertical="center")
        if s_fmt:
            c_sv.number_format = s_fmt

        k_lbl, k_val, k_fmt = kpi_rows[i]
        c_kl = ws_exec.cell(row=r, column=4, value=k_lbl)
        c_kl.font = FONT_BODY
        c_kl.fill = FILL_SLATE
        c_kl.border = BORDER_DATA

        c_kv = ws_exec.cell(row=r, column=5, value=k_val)
        c_kv.font = FONT_BOLD
        c_kv.fill = FILL_GREEN if i >= 4 else PatternFill(fill_type=None)
        c_kv.border = BORDER_DATA
        c_kv.alignment = Alignment(horizontal="right", vertical="center")
        if k_fmt:
            c_kv.number_format = k_fmt

    # Section 2: Demand Regime Breakdown (Rows 13..16)
    ws_exec.cell(row=13, column=1, value="Demand Regime Breakdown (Inelastic Staples vs. Elastic Categories)").font = FONT_SECTION
    ws_exec.row_dimensions[13].height = 22
    regime_headers = [
        "Demand Regime",
        "Category Count",
        "Avg Elasticity (ε)",
        "Avg Cross-Price (γ)",
        "Baseline Margin (₹)",
        "Optimal Margin (₹)",
        "Regime Margin Lift (₹)",
    ]
    _style_header_row(ws_exec, 14, regime_headers)

    for idx, regime in enumerate(["Inelastic", "Elastic"]):
        r = 15 + idx
        ws_exec.row_dimensions[r].height = 21
        vals = [
            regime,
            f'=COUNTIF(Elasticity_Coefficients!$O$5:$O${last_coef_row},A{r})',
            f'=AVERAGEIF(Elasticity_Coefficients!$O$5:$O${last_coef_row},A{r},Elasticity_Coefficients!$J$5:$J${last_coef_row})',
            f'=AVERAGEIF(Elasticity_Coefficients!$O$5:$O${last_coef_row},A{r},Elasticity_Coefficients!$N$5:$N${last_coef_row})',
            f'=SUMIF(Elasticity_Coefficients!$O$5:$O${last_coef_row},A{r},Elasticity_Coefficients!$I$5:$I${last_coef_row})',
            f'=SUMIF(Top_Recommendations!$C$5:$C${last_rec_row},A{r},Top_Recommendations!$J$5:$J${last_rec_row})',
            f"=F{r}-E{r}",
        ]
        fmts = [None, FMT_INT, FMT_ELAST, FMT_ELAST, FMT_INR, FMT_INR, FMT_INR]
        for c_idx, (v, fmt) in enumerate(zip(vals, fmts), start=1):
            cell = ws_exec.cell(row=r, column=c_idx, value=v)
            cell.font = FONT_BOLD if c_idx in (1, 7) else FONT_BODY
            cell.border = BORDER_DATA
            if fmt:
                cell.number_format = fmt
            cell.alignment = Alignment(horizontal="left" if c_idx == 1 else "right", vertical="center")

    # Section 3: Top 5 Margin Opportunities (Rows 19..25)
    ws_exec.cell(row=19, column=1, value="Top 5 Subcategory Margin Opportunities (Linked to Top_Recommendations)").font = FONT_SECTION
    ws_exec.row_dimensions[19].height = 22
    top5_headers = [
        "Rank",
        "Subcategory",
        "Regime",
        "Elasticity (ε)",
        "Optimal Price Δ",
        "Margin Lift (₹)",
        "Strategic Action",
    ]
    _style_header_row(ws_exec, 20, top5_headers)

    for rank_idx in range(min(5, n_cats)):
        r = 21 + rank_idx
        src_r = 5 + rank_idx
        ws_exec.row_dimensions[r].height = 20
        vals = [
            f"=Top_Recommendations!A{src_r}",
            f"=Top_Recommendations!B{src_r}",
            f"=Top_Recommendations!C{src_r}",
            f"=Top_Recommendations!D{src_r}",
            f"=Top_Recommendations!F{src_r}",
            f"=Top_Recommendations!K{src_r}",
            f"=Top_Recommendations!M{src_r}",
        ]
        fmts = ["0", None, None, FMT_ELAST, FMT_PCT_SIGNED, FMT_INR, None]
        for c_idx, (v, fmt) in enumerate(zip(vals, fmts), start=1):
            cell = ws_exec.cell(row=r, column=c_idx, value=v)
            cell.font = FONT_BOLD if c_idx in (2, 6) else FONT_BODY
            cell.border = BORDER_DATA
            if c_idx == 6:
                cell.fill = FILL_GREEN
            if fmt:
                cell.number_format = fmt
            cell.alignment = Alignment(
                horizontal="center" if c_idx in (1, 3, 5, 7) else ("left" if c_idx == 2 else "right"),
                vertical="center",
            )

    for ws in (ws_exec, ws_coef, ws_sens, ws_rec):
        _auto_fit_columns(ws)

    # Fine-tune Executive Summary column widths so labels never clip
    ws_exec.column_dimensions["A"].width = 34
    ws_exec.column_dimensions["B"].width = 24
    ws_exec.column_dimensions["C"].width = 16
    ws_exec.column_dimensions["D"].width = 30
    ws_exec.column_dimensions["E"].width = 20
    ws_exec.column_dimensions["F"].width = 20
    ws_exec.column_dimensions["G"].width = 24

    wb.save(out_path)
    return out_path
