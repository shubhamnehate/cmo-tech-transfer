"""
tests/test_document_generator.py

Integration tests for the document generator module.
Tests verify that Excel workbooks are created with the expected sheets
and that key cells contain correct data.
"""

import pytest
import pandas as pd
from pathlib import Path
from openpyxl import load_workbook

from src.document_generator import TechTransferDocumentGenerator
from src.utils import ensure_output_dir


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def minimal_pp_df():
    return pd.DataFrame([{
        "Process_Step": "Granulation",
        "Parameter": "Impeller Speed",
        "Unit": "rpm",
        "Sending_Site_Range": "150 - 250",
        "Receiving_Site_Range": "200 - 350",
        "Critical": "YES",
        "Comments": "Range difference; DoE recommended",
    }])


@pytest.fixture
def minimal_eq_df():
    return pd.DataFrame([{
        "Unit_Operation": "Granulation",
        "Equipment": "High-Shear Granulator",
        "Sending_Site_Equipment": "GEA GRAL 150",
        "Receiving_Site_Equipment": "Diosna P300",
        "Sending_Capacity_L": "150",
        "Receiving_Capacity_L": "300",
        "Sending_Manufacturer": "GEA",
        "Receiving_Manufacturer": "Diosna",
        "Notes": "Scale-up required",
    }])


@pytest.fixture
def minimal_rm_df():
    return pd.DataFrame([{
        "Material": "API",
        "Test_Attribute": "Assay",
        "Sending_Supplier": "Pfizer",
        "Receiving_Supplier": "Aurobindo",
        "Sending_Grade": "Ph. Eur.",
        "Receiving_Grade": "USP",
        "Sending_Specification": "98.0 - 102.0%",
        "Receiving_Specification": "98.0 - 102.0%",
        "Regulatory_Status": "Registered",
        "Notes": "",
    }])


@pytest.fixture
def minimal_am_df():
    return pd.DataFrame([{
        "Test": "Assay (HPLC)",
        "Analyte_Matrix": "API / Tablet",
        "Sending_Method_Ref": "QC-HPLC-001 Rev 3",
        "Receiving_Method_Ref": "QC-HPLC-001 Rev 3",
        "Sending_Instrument": "Agilent 1260",
        "Receiving_Instrument": "Waters Alliance",
        "Transfer_Type": "Full Transfer",
        "Acceptance_Criteria": "98.0–102.0%",
        "Status": "Pending",
        "Notes": "",
    }])


@pytest.fixture
def generator(tmp_path, minimal_pp_df, minimal_eq_df, minimal_rm_df, minimal_am_df):
    return TechTransferDocumentGenerator(
        product="Test Product X",
        sending_site="Site Alpha",
        receiving_site="Site Beta",
        transfer_number="TT-TEST-001",
        prepared_by="S. Nehate",
        output_dir=tmp_path,
        process_params_df=minimal_pp_df,
        equipment_df=minimal_eq_df,
        raw_materials_df=minimal_rm_df,
        analytical_methods_df=minimal_am_df,
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestTechTransferDocumentGenerator:
    def test_package_file_created(self, generator, tmp_path):
        path = generator.generate_package()
        assert path.exists()
        assert path.suffix == ".xlsx"

    def test_all_expected_sheets_present(self, generator, tmp_path):
        path = generator.generate_package()
        wb = load_workbook(str(path))
        expected_sheets = {
            "Cover Page",
            "Process Description",
            "Equipment Matrix",
            "Specification Alignment",
            "Analytical Method Transfer",
        }
        assert expected_sheets.issubset(set(wb.sheetnames))

    def test_cover_page_has_product_name(self, generator, tmp_path):
        path = generator.generate_package()
        wb = load_workbook(str(path))
        ws = wb["Cover Page"]
        # Product name should appear in the metadata rows (rows 5–12)
        cell_values = [
            ws.cell(row=r, column=3).value for r in range(5, 12)
        ]
        assert any("Test Product X" in str(v) for v in cell_values if v)

    def test_cover_page_has_transfer_number(self, generator, tmp_path):
        path = generator.generate_package()
        wb = load_workbook(str(path))
        ws = wb["Cover Page"]
        cell_values = [ws.cell(row=r, column=3).value for r in range(5, 12)]
        assert any("TT-TEST-001" in str(v) for v in cell_values if v)

    def test_process_description_data_row_present(self, generator, tmp_path):
        path = generator.generate_package()
        wb = load_workbook(str(path))
        ws = wb["Process Description"]
        # Row 4 is header; row 5 should have data
        param_cell = ws.cell(row=5, column=2).value
        assert param_cell == "Impeller Speed"

    def test_equipment_matrix_data_row_present(self, generator, tmp_path):
        path = generator.generate_package()
        wb = load_workbook(str(path))
        ws = wb["Equipment Matrix"]
        equip_cell = ws.cell(row=5, column=2).value
        assert equip_cell == "High-Shear Granulator"

    def test_spec_alignment_data_row_present(self, generator, tmp_path):
        path = generator.generate_package()
        wb = load_workbook(str(path))
        ws = wb["Specification Alignment"]
        material_cell = ws.cell(row=5, column=1).value
        assert material_cell == "API"

    def test_amtp_data_row_present(self, generator, tmp_path):
        path = generator.generate_package()
        wb = load_workbook(str(path))
        ws = wb["Analytical Method Transfer"]
        test_cell = ws.cell(row=5, column=1).value
        assert test_cell == "Assay (HPLC)"

    def test_output_filename_contains_product(self, generator, tmp_path):
        path = generator.generate_package()
        assert "Test_Product_X" in path.name

    def test_multiple_packages_have_unique_filenames(self, generator, tmp_path):
        import time
        path1 = generator.generate_package()
        time.sleep(1)
        path2 = generator.generate_package()
        assert path1.name != path2.name
