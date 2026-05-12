"""
report_generator.py - PDF and Excel report generation for the gap analysis results.

Generates:
  - Site Comparability Gap Report (Excel with conditional formatting)
  - Risk Register PDF (ReportLab)
  - Executive Summary PDF
"""

import logging
from pathlib import Path
from datetime import date
from typing import Optional

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side
)
from openpyxl.utils import get_column_letter
from openpyxl.formatting.rule import ColorScaleRule

from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer,
    HRFlowable, PageBreak
)
from reportlab.platypus.frames import Frame
from reportlab.platypus.doctemplate import PageTemplate, BaseDocTemplate
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT

from .risk_scoring import RiskRegister, RiskItem
from .comparability import ComparabilityReport
from .utils import ensure_output_dir, timestamp_label

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Colour palette
# ---------------------------------------------------------------------------

NAVY_HEX = "1F3864"
LIGHT_GREY_HEX = "F2F2F2"
AMBER_HEX = "F4B942"
RED_HEX = "C00000"
GREEN_HEX = "70AD47"
LIGHT_BLUE_HEX = "D9E2F3"

RL_NAVY = colors.HexColor(f"#{NAVY_HEX}")
RL_RED = colors.HexColor(f"#{RED_HEX}")
RL_AMBER = colors.HexColor(f"#{AMBER_HEX}")
RL_GREEN = colors.HexColor(f"#{GREEN_HEX}")
RL_LIGHT_GREY = colors.HexColor(f"#{LIGHT_GREY_HEX}")
RL_LIGHT_BLUE = colors.HexColor(f"#{LIGHT_BLUE_HEX}")


def _risk_color(level: str):
    return {
        "High": RL_RED,
        "Medium": RL_AMBER,
        "Low": RL_GREEN,
        "Negligible": RL_LIGHT_GREY,
    }.get(level, colors.white)


# ---------------------------------------------------------------------------
# Excel gap report
# ---------------------------------------------------------------------------

def generate_gap_report_excel(
    comparability_report: ComparabilityReport,
    output_dir: Optional[Path] = None,
) -> Path:
    """
    Generate a colour-coded Excel report of all identified comparability gaps.
    """
    directory = output_dir or ensure_output_dir("reports")
    filename = f"Gap_Report_{comparability_report.product.replace(' ', '_')}_{timestamp_label()}.xlsx"
    filepath = directory / filename

    wb = Workbook()
    ws = wb.active
    ws.title = "Comparability Gaps"
    ws.sheet_view.showGridLines = False

    THIN = Border(
        left=Side(style="thin"), right=Side(style="thin"),
        top=Side(style="thin"), bottom=Side(style="thin"),
    )

    # Title block
    title = (
        f"Site Comparability Gap Report — {comparability_report.product}\n"
        f"{comparability_report.sending_site}  →  {comparability_report.receiving_site}"
    )
    ws.merge_cells("A1:I1")
    tc = ws["A1"]
    tc.value = title
    tc.font = Font(name="Calibri", bold=True, size=13, color="FFFFFF")
    tc.fill = PatternFill("solid", fgColor=NAVY_HEX)
    tc.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 40

    ws.merge_cells("A2:I2")
    dc = ws["A2"]
    dc.value = f"Generated: {date.today().strftime('%d %B %Y')}   |   Total Gaps: {comparability_report.total_gaps}"
    dc.font = Font(name="Calibri", size=9, italic=True, color="595959")
    dc.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[2].height = 16

    headers = [
        "Category", "Attribute", "Sending Value", "Receiving Value",
        "Gap Type", "Requires Study", "Notes", "", ""
    ]
    for col, h in enumerate(headers, start=1):
        cell = ws.cell(row=3, column=col, value=h)
        cell.font = Font(name="Calibri", bold=True, color="FFFFFF", size=10)
        cell.fill = PatternFill("solid", fgColor=NAVY_HEX)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN
    ws.row_dimensions[3].height = 28

    cat_colors = {
        "Process Parameter": LIGHT_BLUE_HEX,
        "Equipment": "FCE4D6",
        "Raw Material": "E2EFDA",
        "Analytical Method": "FFF2CC",
    }

    df = comparability_report.to_dataframe()
    for i, (_, row) in enumerate(df.iterrows()):
        row_idx = 4 + i
        cat = str(row.get("Category", ""))
        row_fill = cat_colors.get(cat, "FFFFFF")

        vals = [
            cat,
            row.get("Attribute", ""),
            row.get("Sending Value", ""),
            row.get("Receiving Value", ""),
            row.get("Gap Type", ""),
            row.get("Requires Study", ""),
            row.get("Notes", ""),
            "", ""
        ]
        for col, val in enumerate(vals, start=1):
            cell = ws.cell(row=row_idx, column=col, value=val)
            cell.font = Font(name="Calibri", size=9)
            cell.fill = PatternFill("solid", fgColor=row_fill)
            cell.border = THIN
            cell.alignment = Alignment(vertical="center", wrap_text=True)
        ws.row_dimensions[row_idx].height = 32

        # Bold "Yes" for requires study
        req_cell = ws.cell(row=row_idx, column=6)
        if str(req_cell.value).strip().upper() == "YES":
            req_cell.font = Font(name="Calibri", size=9, bold=True, color=RED_HEX)

    col_widths = [20, 32, 22, 22, 28, 14, 50, 4, 4]
    for i, w in enumerate(col_widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w

    # Legend sheet
    ls = wb.create_sheet("Legend")
    ls.sheet_view.showGridLines = False
    ls.cell(row=1, column=1, value="Colour Legend").font = Font(name="Calibri", bold=True, size=12)
    legend_items = [
        ("Process Parameter", LIGHT_BLUE_HEX),
        ("Equipment", "FCE4D6"),
        ("Raw Material", "E2EFDA"),
        ("Analytical Method", "FFF2CC"),
    ]
    for j, (label, hex_color) in enumerate(legend_items, start=3):
        cell = ls.cell(row=j, column=2, value=label)
        cell.fill = PatternFill("solid", fgColor=hex_color)
        cell.font = Font(name="Calibri", size=10)
        cell.border = Border(
            left=Side(style="thin"), right=Side(style="thin"),
            top=Side(style="thin"), bottom=Side(style="thin"),
        )
        ls.column_dimensions["B"].width = 28
        ls.row_dimensions[j].height = 20

    wb.save(str(filepath))
    logger.info("Gap report saved: %s", filepath)
    return filepath


# ---------------------------------------------------------------------------
# PDF risk register
# ---------------------------------------------------------------------------

def generate_risk_register_pdf(
    register: RiskRegister,
    output_dir: Optional[Path] = None,
) -> Path:
    """Generate a formatted PDF risk register from a RiskRegister object."""
    directory = output_dir or ensure_output_dir("reports")
    filename = f"Risk_Register_{register.product.replace(' ', '_')}_{timestamp_label()}.pdf"
    filepath = directory / filename

    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=landscape(A4),
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=RL_NAVY,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#595959"),
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontSize=8,
        leading=11,
    )
    small_style = ParagraphStyle(
        "Small",
        parent=styles["Normal"],
        fontSize=7,
        leading=10,
    )

    story = []

    # Header
    story.append(Paragraph(f"Quality Risk Register — {register.product}", title_style))
    story.append(Paragraph(
        f"ICH Q9(R1) FMEA Risk Assessment  |  "
        f"{register.sending_site} → {register.receiving_site}  |  "
        f"Date: {date.today().strftime('%d %B %Y')}",
        subtitle_style,
    ))
    story.append(HRFlowable(width="100%", thickness=2, color=RL_NAVY, spaceAfter=8))

    # Summary box
    stats = register.summary_stats()
    if stats:
        summary_data = [
            ["Total Gaps", "High Risk", "Medium Risk", "Low Risk", "Negligible", "Max RPN", "Avg RPN"],
            [
                str(stats.get("Total Gaps", 0)),
                str(stats.get("High Risk", 0)),
                str(stats.get("Medium Risk", 0)),
                str(stats.get("Low Risk", 0)),
                str(stats.get("Negligible", 0)),
                str(stats.get("Max RPN", 0)),
                str(stats.get("Average RPN", 0)),
            ],
        ]
        summary_table = Table(summary_data, colWidths=[3.5 * cm] * 7)
        summary_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), RL_NAVY),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white]),
            ("BACKGROUND", (1, 1), (1, 1), RL_RED if stats.get("High Risk", 0) else colors.white),
            ("TEXTCOLOR", (1, 1), (1, 1), colors.white if stats.get("High Risk", 0) else colors.black),
        ]))
        story.append(summary_table)
        story.append(Spacer(1, 0.4 * cm))

    # Risk register table
    table_headers = [
        Paragraph("<b>Category</b>", small_style),
        Paragraph("<b>Attribute</b>", small_style),
        Paragraph("<b>Gap Type</b>", small_style),
        Paragraph("<b>S</b>", small_style),
        Paragraph("<b>O</b>", small_style),
        Paragraph("<b>D</b>", small_style),
        Paragraph("<b>RPN</b>", small_style),
        Paragraph("<b>Level</b>", small_style),
        Paragraph("<b>Recommended Action</b>", small_style),
        Paragraph("<b>Mitigation</b>", small_style),
    ]

    col_widths = [3 * cm, 5 * cm, 4 * cm, 1 * cm, 1 * cm, 1 * cm, 1.3 * cm, 1.8 * cm, 6 * cm, 6.5 * cm]
    rows = [table_headers]

    for item in register.sorted_by_rpn():
        level_color = _risk_color(item.risk_level)
        row = [
            Paragraph(item.gap.category, small_style),
            Paragraph(item.gap.attribute, small_style),
            Paragraph(item.gap.gap_type, small_style),
            Paragraph(str(item.severity), small_style),
            Paragraph(str(item.occurrence), small_style),
            Paragraph(str(item.detectability), small_style),
            Paragraph(f"<b>{item.rpn}</b>", small_style),
            Paragraph(item.risk_level, small_style),
            Paragraph(item.recommended_action, small_style),
            Paragraph(item.mitigation[:200] + ("..." if len(item.mitigation) > 200 else ""), small_style),
        ]
        rows.append(row)

    risk_table = Table(rows, colWidths=col_widths, repeatRows=1)
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), RL_NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("ALIGN", (3, 0), (6, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, RL_LIGHT_GREY]),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]

    for row_idx, item in enumerate(register.sorted_by_rpn(), start=1):
        level_color = _risk_color(item.risk_level)
        style_cmds.append(("BACKGROUND", (7, row_idx), (7, row_idx), level_color))
        if item.risk_level in ("High",):
            style_cmds.append(("TEXTCOLOR", (7, row_idx), (7, row_idx), colors.white))

    risk_table.setStyle(TableStyle(style_cmds))
    story.append(risk_table)

    # Footer note
    story.append(Spacer(1, 0.5 * cm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.grey))
    story.append(Paragraph(
        "S = Severity | O = Occurrence | D = Detectability | RPN = S × O × D  "
        "RPN ≥ 200: High  |  100–199: Medium  |  50–99: Low  |  <50: Negligible  "
        "Reference: ICH Q9(R1) Quality Risk Management (2023)",
        ParagraphStyle("Footer", parent=styles["Normal"], fontSize=7, textColor=colors.grey),
    ))

    doc.build(story)
    logger.info("Risk register PDF saved: %s", filepath)
    return filepath


# ---------------------------------------------------------------------------
# Excel risk register (for spreadsheet users)
# ---------------------------------------------------------------------------

def generate_risk_register_excel(
    register: RiskRegister,
    output_dir: Optional[Path] = None,
) -> Path:
    """Generate an Excel version of the risk register with RPN heat-map colouring."""
    directory = output_dir or ensure_output_dir("reports")
    filename = f"Risk_Register_{register.product.replace(' ', '_')}_{timestamp_label()}.xlsx"
    filepath = directory / filename

    df = register.to_dataframe()

    wb = Workbook()
    ws = wb.active
    ws.title = "Risk Register"
    ws.sheet_view.showGridLines = False

    THIN = Border(
        left=Side(style="thin"), right=Side(style="thin"),
        top=Side(style="thin"), bottom=Side(style="thin"),
    )

    ws.merge_cells("A1:M1")
    tc = ws["A1"]
    tc.value = (
        f"Quality Risk Register (ICH Q9)  —  {register.product}  |  "
        f"{register.sending_site} → {register.receiving_site}  |  "
        f"{date.today().strftime('%d %B %Y')}"
    )
    tc.font = Font(name="Calibri", bold=True, size=12, color="FFFFFF")
    tc.fill = PatternFill("solid", fgColor=NAVY_HEX)
    tc.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 30

    headers = list(df.columns)
    for col, h in enumerate(headers, start=1):
        cell = ws.cell(row=2, column=col, value=h)
        cell.font = Font(name="Calibri", bold=True, color="FFFFFF", size=9)
        cell.fill = PatternFill("solid", fgColor=NAVY_HEX)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN
    ws.row_dimensions[2].height = 36

    risk_fill = {
        "High": PatternFill("solid", fgColor=RED_HEX),
        "Medium": PatternFill("solid", fgColor=AMBER_HEX),
        "Low": PatternFill("solid", fgColor=GREEN_HEX),
        "Negligible": PatternFill("solid", fgColor=LIGHT_GREY_HEX),
    }

    for i, (_, row) in enumerate(df.iterrows()):
        row_idx = 3 + i
        level = str(row.get("Risk Level", "Negligible"))
        alt_fill = PatternFill("solid", fgColor="F9F9F9") if i % 2 else PatternFill("solid", fgColor="FFFFFF")

        for col, val in enumerate(row.values, start=1):
            cell = ws.cell(row=row_idx, column=col, value=val)
            cell.font = Font(name="Calibri", size=9)
            cell.fill = alt_fill
            cell.border = THIN
            cell.alignment = Alignment(vertical="center", wrap_text=True)

        # Colour the risk level cell
        level_col = headers.index("Risk Level") + 1
        level_cell = ws.cell(row=row_idx, column=level_col)
        level_cell.fill = risk_fill.get(level, alt_fill)
        if level == "High":
            level_cell.font = Font(name="Calibri", size=9, bold=True, color="FFFFFF")

        ws.row_dimensions[row_idx].height = 28

    col_widths = [16, 28, 22, 22, 22, 10, 10, 10, 8, 12, 38, 40, 30]
    for i, w in enumerate(col_widths[:len(headers)], start=1):
        ws.column_dimensions[get_column_letter(i)].width = w

    # Freeze header rows
    ws.freeze_panes = "A3"

    wb.save(str(filepath))
    logger.info("Risk register Excel saved: %s", filepath)
    return filepath
