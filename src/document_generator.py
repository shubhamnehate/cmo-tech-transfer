"""
document_generator.py - Generates structured technical transfer package documents.

Covers:
  - Process Description Document (PDD)
  - Equipment Comparability Matrix
  - Specification Alignment Table
  - Analytical Method Transfer Protocol (AMTP)
  - Site Comparability Summary
"""

import logging
import pandas as pd
from pathlib import Path
from datetime import date
from typing import Optional
from openpyxl import Workbook
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side, numbers
)
from openpyxl.utils import get_column_letter

from .utils import load_csv, ensure_output_dir, timestamp_label

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Style constants
# ---------------------------------------------------------------------------

NAVY = "1F3864"
LIGHT_BLUE = "D9E2F3"
YELLOW_ACCENT = "FFD966"
ORANGE_HIGH = "F4B942"
RED_HIGH = "C00000"
GREEN_OK = "70AD47"
GREY_ALT = "F2F2F2"

HEADER_FONT = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
TITLE_FONT = Font(name="Calibri", bold=True, size=14, color=NAVY)
BODY_FONT = Font(name="Calibri", size=10)
LABEL_FONT = Font(name="Calibri", bold=True, size=10)

THIN_BORDER = Border(
    left=Side(style="thin"),
    right=Side(style="thin"),
    top=Side(style="thin"),
    bottom=Side(style="thin"),
)


def _apply_header_row(ws, row_idx: int, headers: list, col_start: int = 1):
    fill = PatternFill("solid", fgColor=NAVY)
    for col_offset, header in enumerate(headers):
        cell = ws.cell(row=row_idx, column=col_start + col_offset, value=header)
        cell.font = HEADER_FONT
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER


def _style_data_row(ws, row_idx: int, values: list, col_start: int = 1, alternate: bool = False):
    fill_color = GREY_ALT if alternate else "FFFFFF"
    fill = PatternFill("solid", fgColor=fill_color)
    for col_offset, val in enumerate(values):
        cell = ws.cell(row=row_idx, column=col_start + col_offset, value=val)
        cell.font = BODY_FONT
        cell.fill = fill
        cell.border = THIN_BORDER
        cell.alignment = Alignment(vertical="center", wrap_text=True)


def _set_column_widths(ws, widths: list, col_start: int = 1):
    for i, w in enumerate(widths):
        ws.column_dimensions[get_column_letter(col_start + i)].width = w


def _add_sheet_title(ws, title: str, subtitle: str = "", col_span: int = 8):
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=col_span)
    title_cell = ws.cell(row=1, column=1, value=title)
    title_cell.font = TITLE_FONT
    title_cell.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 28

    if subtitle:
        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=col_span)
        sub_cell = ws.cell(row=2, column=1, value=subtitle)
        sub_cell.font = Font(name="Calibri", size=10, italic=True, color="595959")
        sub_cell.alignment = Alignment(horizontal="left", vertical="center")
        ws.row_dimensions[2].height = 18


# ---------------------------------------------------------------------------
# Main document generator class
# ---------------------------------------------------------------------------

class TechTransferDocumentGenerator:
    """
    Generates a multi-sheet Excel workbook representing the full technical
    transfer package for a product between two CMO sites.

    Args:
        product          : Product name / code
        sending_site     : Name of the sending CMO
        receiving_site   : Name of the receiving CMO
        transfer_number  : Internal tech transfer reference (e.g. TT-2025-001)
        prepared_by      : Initials or name of the preparer
        output_dir       : Directory to write the generated file
    """

    def __init__(
        self,
        product: str,
        sending_site: str,
        receiving_site: str,
        transfer_number: str = "TT-2025-001",
        prepared_by: str = "S. Nehate",
        output_dir: Optional[Path] = None,
        process_params_df: Optional[pd.DataFrame] = None,
        equipment_df: Optional[pd.DataFrame] = None,
        raw_materials_df: Optional[pd.DataFrame] = None,
        analytical_methods_df: Optional[pd.DataFrame] = None,
    ):
        self.product = product
        self.sending_site = sending_site
        self.receiving_site = receiving_site
        self.transfer_number = transfer_number
        self.prepared_by = prepared_by
        self.output_dir = output_dir or ensure_output_dir("documents")
        self.today = date.today().strftime("%d-%b-%Y")

        self.pp_df = process_params_df if process_params_df is not None else load_csv("process_parameters.csv")
        self.eq_df = equipment_df if equipment_df is not None else load_csv("equipment_specs.csv")
        self.rm_df = raw_materials_df if raw_materials_df is not None else load_csv("raw_materials.csv")
        self.am_df = analytical_methods_df if analytical_methods_df is not None else load_csv("analytical_methods.csv")

    def generate_package(self) -> Path:
        """Generate all TT documents into a single Excel workbook."""
        wb = Workbook()
        wb.remove(wb.active)

        self._build_cover_sheet(wb)
        self._build_process_description(wb)
        self._build_equipment_matrix(wb)
        self._build_spec_alignment(wb)
        self._build_amtp(wb)

        filename = f"TT_Package_{self.product.replace(' ', '_')}_{timestamp_label()}.xlsx"
        output_path = self.output_dir / filename
        wb.save(str(output_path))
        logger.info("Tech transfer package saved: %s", output_path)
        return output_path

    # ------------------------------------------------------------------
    # Sheet builders
    # ------------------------------------------------------------------

    def _build_cover_sheet(self, wb: Workbook):
        ws = wb.create_sheet("Cover Page")
        ws.sheet_view.showGridLines = False

        fill = PatternFill("solid", fgColor=NAVY)
        ws.merge_cells("A1:H3")
        banner = ws["A1"]
        banner.value = "TECHNICAL TRANSFER PACKAGE"
        banner.font = Font(name="Calibri", bold=True, size=22, color="FFFFFF")
        banner.fill = fill
        banner.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 60
        ws.row_dimensions[2].height = 20
        ws.row_dimensions[3].height = 20

        meta = [
            ("Product:", self.product),
            ("Transfer Number:", self.transfer_number),
            ("Sending Site:", self.sending_site),
            ("Receiving Site:", self.receiving_site),
            ("Document Date:", self.today),
            ("Prepared By:", self.prepared_by),
            ("Document Status:", "DRAFT — For Internal Review"),
        ]

        for i, (label, value) in enumerate(meta, start=5):
            ws.row_dimensions[i].height = 22
            label_cell = ws.cell(row=i, column=2, value=label)
            label_cell.font = LABEL_FONT
            label_cell.alignment = Alignment(horizontal="right", vertical="center")

            val_cell = ws.cell(row=i, column=3, value=value)
            val_cell.font = Font(name="Calibri", size=11)
            val_cell.alignment = Alignment(horizontal="left", vertical="center")

        for col_letter, width in zip("ABCDEFGH", [3, 28, 35, 15, 15, 15, 15, 5]):
            ws.column_dimensions[col_letter].width = width

        # Footer note
        footer = ws.cell(row=14, column=2,
                         value="CONFIDENTIAL — This document contains proprietary information. "
                               "Distribution restricted to authorised personnel only.")
        footer.font = Font(name="Calibri", size=9, italic=True, color="595959")
        ws.merge_cells("B14:H14")

    def _build_process_description(self, wb: Workbook):
        ws = wb.create_sheet("Process Description")
        ws.sheet_view.showGridLines = False

        subtitle = (
            f"Sending Site: {self.sending_site}  |  "
            f"Receiving Site: {self.receiving_site}  |  "
            f"Date: {self.today}"
        )
        _add_sheet_title(ws, "Process Description Document", subtitle, col_span=7)

        headers = [
            "Process Step", "Parameter", "Unit",
            f"{self.sending_site}\nRange / Value",
            f"{self.receiving_site}\nRange / Value",
            "Critical (CPP)", "Comments / Justification"
        ]
        _apply_header_row(ws, row_idx=4, headers=headers)
        ws.row_dimensions[4].height = 36

        for i, (_, row) in enumerate(self.pp_df.iterrows()):
            vals = [
                row.get("Process_Step", ""),
                row.get("Parameter", ""),
                row.get("Unit", ""),
                row.get("Sending_Site_Range", ""),
                row.get("Receiving_Site_Range", ""),
                row.get("Critical", ""),
                row.get("Comments", ""),
            ]
            _style_data_row(ws, row_idx=5 + i, values=vals, alternate=bool(i % 2))
            ws.row_dimensions[5 + i].height = 20

            # Highlight CPP rows
            if str(row.get("Critical", "")).strip().upper() == "YES":
                hl_fill = PatternFill("solid", fgColor=LIGHT_BLUE)
                for col in range(1, 8):
                    ws.cell(row=5 + i, column=col).fill = hl_fill

        _set_column_widths(ws, [22, 28, 10, 20, 20, 12, 40])

    def _build_equipment_matrix(self, wb: Workbook):
        ws = wb.create_sheet("Equipment Matrix")
        ws.sheet_view.showGridLines = False

        subtitle = f"Equipment Comparability Matrix — {self.product} | {self.today}"
        _add_sheet_title(ws, "Equipment Comparability Matrix", subtitle, col_span=7)

        headers = [
            "Unit Operation", "Equipment Description",
            f"{self.sending_site}\nEquipment / Model",
            f"{self.receiving_site}\nEquipment / Model",
            f"{self.sending_site}\nCapacity (L)",
            f"{self.receiving_site}\nCapacity (L)",
            "Comparability Assessment"
        ]
        _apply_header_row(ws, row_idx=4, headers=headers)
        ws.row_dimensions[4].height = 36

        for i, (_, row) in enumerate(self.eq_df.iterrows()):
            sc = row.get("Sending_Capacity_L", "")
            rc = row.get("Receiving_Capacity_L", "")
            try:
                ratio = float(rc) / float(sc)
                assessment = "Comparable" if 0.5 <= ratio <= 2.0 else f"Scale difference ({ratio:.1f}x) — evaluate"
            except (ValueError, ZeroDivisionError, TypeError):
                assessment = "Assess manually"

            vals = [
                row.get("Unit_Operation", ""),
                row.get("Equipment", ""),
                row.get("Sending_Site_Equipment", ""),
                row.get("Receiving_Site_Equipment", ""),
                sc,
                rc,
                assessment,
            ]
            _style_data_row(ws, row_idx=5 + i, values=vals, alternate=bool(i % 2))
            ws.row_dimensions[5 + i].height = 20

        _set_column_widths(ws, [22, 28, 30, 30, 14, 14, 40])

    def _build_spec_alignment(self, wb: Workbook):
        ws = wb.create_sheet("Specification Alignment")
        ws.sheet_view.showGridLines = False

        subtitle = f"Raw Material Specification Alignment — {self.product} | {self.today}"
        _add_sheet_title(ws, "Raw Material Specification Alignment Table", subtitle, col_span=7)

        headers = [
            "Material Name", "Attribute / Test",
            f"{self.sending_site}\nGrade / Supplier",
            f"{self.receiving_site}\nGrade / Supplier",
            f"{self.sending_site}\nSpecification",
            f"{self.receiving_site}\nSpecification",
            "Action Required"
        ]
        _apply_header_row(ws, row_idx=4, headers=headers)
        ws.row_dimensions[4].height = 36

        for i, (_, row) in enumerate(self.rm_df.iterrows()):
            send_spec = str(row.get("Sending_Specification", "")).strip()
            recv_spec = str(row.get("Receiving_Specification", "")).strip()
            action = "Aligned" if send_spec == recv_spec else "Reconciliation required"

            vals = [
                row.get("Material", ""),
                row.get("Test_Attribute", ""),
                f"{row.get('Sending_Grade', '')} / {row.get('Sending_Supplier', '')}",
                f"{row.get('Receiving_Grade', '')} / {row.get('Receiving_Supplier', '')}",
                send_spec,
                recv_spec,
                action,
            ]
            _style_data_row(ws, row_idx=5 + i, values=vals, alternate=bool(i % 2))
            ws.row_dimensions[5 + i].height = 20

            # Flag mismatches in orange
            if send_spec != recv_spec:
                flag_fill = PatternFill("solid", fgColor=YELLOW_ACCENT)
                for col in range(1, 8):
                    ws.cell(row=5 + i, column=col).fill = flag_fill

        _set_column_widths(ws, [28, 28, 30, 30, 25, 25, 28])

    def _build_amtp(self, wb: Workbook):
        ws = wb.create_sheet("Analytical Method Transfer")
        ws.sheet_view.showGridLines = False

        subtitle = f"Analytical Method Transfer Protocol (AMTP) — {self.product} | {self.today}"
        _add_sheet_title(ws, "Analytical Method Transfer Protocol", subtitle, col_span=9)

        headers = [
            "Test Name", "Analyte / Matrix",
            f"{self.sending_site}\nMethod Ref.",
            f"{self.receiving_site}\nMethod Ref.",
            f"{self.sending_site}\nInstrument",
            f"{self.receiving_site}\nInstrument",
            "Transfer Type",
            "Acceptance Criteria",
            "Status"
        ]
        _apply_header_row(ws, row_idx=4, headers=headers)
        ws.row_dimensions[4].height = 36

        for i, (_, row) in enumerate(self.am_df.iterrows()):
            vals = [
                row.get("Test", ""),
                row.get("Analyte_Matrix", ""),
                row.get("Sending_Method_Ref", ""),
                row.get("Receiving_Method_Ref", ""),
                row.get("Sending_Instrument", ""),
                row.get("Receiving_Instrument", ""),
                row.get("Transfer_Type", ""),
                row.get("Acceptance_Criteria", ""),
                row.get("Status", "Pending"),
            ]
            _style_data_row(ws, row_idx=5 + i, values=vals, alternate=bool(i % 2))
            ws.row_dimensions[5 + i].height = 20

            status = str(row.get("Status", "")).strip().upper()
            if status == "COMPLETE":
                ws.cell(row=5 + i, column=9).fill = PatternFill("solid", fgColor=GREEN_OK)
                ws.cell(row=5 + i, column=9).font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
            elif status in ("PENDING", "IN PROGRESS"):
                ws.cell(row=5 + i, column=9).fill = PatternFill("solid", fgColor=YELLOW_ACCENT)

        _set_column_widths(ws, [28, 22, 22, 22, 24, 24, 18, 40, 14])
