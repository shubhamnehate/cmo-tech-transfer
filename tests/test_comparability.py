"""
tests/test_comparability.py

Unit tests for the comparability analysis engine.
Tests cover range parsing, overlap detection, and gap identification logic
across all four comparison domains.
"""

import pandas as pd
import pytest

from src.utils import parse_range, ranges_overlap
from src.comparability import (
    ComparabilityAnalyzer,
    ComparabilityReport,
    Gap,
)


# ---------------------------------------------------------------------------
# Helpers / fixtures
# ---------------------------------------------------------------------------

def make_pp_df(rows: list) -> pd.DataFrame:
    cols = ["Process_Step", "Parameter", "Unit",
            "Sending_Site_Range", "Receiving_Site_Range", "Critical", "Comments"]
    return pd.DataFrame(rows, columns=cols)


def make_eq_df(rows: list) -> pd.DataFrame:
    cols = ["Unit_Operation", "Equipment",
            "Sending_Site_Equipment", "Receiving_Site_Equipment",
            "Sending_Capacity_L", "Receiving_Capacity_L",
            "Sending_Manufacturer", "Receiving_Manufacturer", "Notes"]
    return pd.DataFrame(rows, columns=cols)


def make_rm_df(rows: list) -> pd.DataFrame:
    cols = ["Material", "Test_Attribute",
            "Sending_Supplier", "Receiving_Supplier",
            "Sending_Grade", "Receiving_Grade",
            "Sending_Specification", "Receiving_Specification",
            "Regulatory_Status", "Notes"]
    return pd.DataFrame(rows, columns=cols)


def make_am_df(rows: list) -> pd.DataFrame:
    cols = ["Test", "Analyte_Matrix",
            "Sending_Method_Ref", "Receiving_Method_Ref",
            "Sending_Instrument", "Receiving_Instrument",
            "Transfer_Type", "Acceptance_Criteria", "Status", "Notes"]
    return pd.DataFrame(rows, columns=cols)


# ---------------------------------------------------------------------------
# parse_range
# ---------------------------------------------------------------------------

class TestParseRange:
    def test_dash_range(self):
        lo, hi = parse_range("10 - 20")
        assert lo == 10.0
        assert hi == 20.0

    def test_single_value(self):
        lo, hi = parse_range("50")
        assert lo == 50.0
        assert hi == 50.0

    def test_greater_than_or_equal(self):
        lo, hi = parse_range(">=18")
        assert lo == 18.0
        assert hi is None

    def test_less_than_or_equal(self):
        lo, hi = parse_range("<=100")
        assert lo is None
        assert hi == 100.0

    def test_non_numeric_string(self):
        lo, hi = parse_range("Conforms")
        assert lo is None
        assert hi is None

    def test_empty_string(self):
        lo, hi = parse_range("")
        assert lo is None
        assert hi is None


# ---------------------------------------------------------------------------
# ranges_overlap
# ---------------------------------------------------------------------------

class TestRangesOverlap:
    def test_identical_ranges_overlap(self):
        assert ranges_overlap("10 - 20", "10 - 20") is True

    def test_partially_overlapping_ranges(self):
        assert ranges_overlap("10 - 20", "15 - 25") is True

    def test_non_overlapping_ranges(self):
        assert ranges_overlap("10 - 20", "25 - 35") is False

    def test_touching_ranges_overlap(self):
        # Edge — exactly touching boundary counts as overlap
        assert ranges_overlap("10 - 20", "20 - 30") is True

    def test_open_ended_range(self):
        assert ranges_overlap(">=50", "60 - 80") is True

    def test_upper_bound_only_no_overlap(self):
        assert ranges_overlap("<=10", "15 - 25") is False

    def test_single_value_within_range(self):
        assert ranges_overlap("15", "10 - 20") is True

    def test_single_value_outside_range(self):
        assert ranges_overlap("25", "10 - 20") is False

    def test_non_numeric_always_false(self):
        assert ranges_overlap("Conforms", "Conforms") is False


# ---------------------------------------------------------------------------
# ComparabilityAnalyzer — process parameters
# ---------------------------------------------------------------------------

class TestProcessParameterComparison:
    def _make_analyzer(self, pp_df):
        return ComparabilityAnalyzer(
            product="Test Product",
            sending_site="Site A",
            receiving_site="Site B",
            process_params_df=pp_df,
            equipment_df=make_eq_df([]),
            raw_materials_df=make_rm_df([]),
            analytical_methods_df=make_am_df([]),
        )

    def test_identical_ranges_no_gap(self):
        df = make_pp_df([
            ["Granulation", "Impeller Speed", "rpm", "150 - 250", "150 - 250", "YES", ""],
        ])
        report = self._make_analyzer(df).run_full_analysis()
        assert report.total_gaps == 0

    def test_non_overlapping_range_flagged(self):
        df = make_pp_df([
            ["Granulation", "Impeller Speed", "rpm", "150 - 200", "250 - 350", "YES", ""],
        ])
        report = self._make_analyzer(df).run_full_analysis()
        assert report.total_gaps == 1
        assert report.gaps[0].gap_type == "No-Overlap"

    def test_partial_overlap_flagged(self):
        df = make_pp_df([
            ["Granulation", "Impeller Speed", "rpm", "150 - 250", "200 - 350", "YES", ""],
        ])
        report = self._make_analyzer(df).run_full_analysis()
        assert report.total_gaps == 1
        assert report.gaps[0].gap_type == "Partial Overlap"

    def test_non_critical_partial_overlap_no_study_required(self):
        df = make_pp_df([
            ["Packaging", "Line Speed", "units/min", "100 - 200", "80 - 200", "No", ""],
        ])
        report = self._make_analyzer(df).run_full_analysis()
        # Partial overlap on non-CPP should not require study
        gap = report.gaps[0]
        assert gap.requires_study is False

    def test_multiple_parameters_multiple_gaps(self):
        df = make_pp_df([
            ["Step 1", "Param A", "rpm", "100 - 200", "100 - 200", "YES", ""],
            ["Step 1", "Param B", "°C", "50 - 70", "80 - 100", "YES", ""],
            ["Step 2", "Param C", "%", "1.0 - 3.0", "2.0 - 3.0", "No", ""],
        ])
        report = self._make_analyzer(df).run_full_analysis()
        # Param A: no gap (identical); Param B: no overlap (gap); Param C: partial overlap (non-CPP gap)
        assert report.total_gaps == 2


# ---------------------------------------------------------------------------
# ComparabilityAnalyzer — equipment
# ---------------------------------------------------------------------------

class TestEquipmentComparison:
    def _make_analyzer(self, eq_df):
        return ComparabilityAnalyzer(
            product="Test Product",
            sending_site="Site A",
            receiving_site="Site B",
            process_params_df=make_pp_df([]),
            equipment_df=eq_df,
            raw_materials_df=make_rm_df([]),
            analytical_methods_df=make_am_df([]),
        )

    def test_same_equipment_no_gap(self):
        df = make_eq_df([
            ["Granulation", "HSG", "GEA GRAL 150", "GEA GRAL 150", "150", "150",
             "GEA", "GEA", ""],
        ])
        report = self._make_analyzer(df).run_full_analysis()
        assert report.total_gaps == 0

    def test_equipment_type_mismatch_flagged(self):
        df = make_eq_df([
            ["Granulation", "HSG", "GEA GRAL 150", "Diosna P300", "150", "300",
             "GEA", "Diosna", ""],
        ])
        report = self._make_analyzer(df).run_full_analysis()
        gap_types = [g.gap_type for g in report.gaps]
        assert "Equipment Type Mismatch" in gap_types

    def test_large_scale_difference_flagged(self):
        df = make_eq_df([
            ["Blending", "IBC Blender", "IBC 200L", "IBC 200L", "200", "900",
             "Servolift", "Servolift", ""],
        ])
        report = self._make_analyzer(df).run_full_analysis()
        gap_types = [g.gap_type for g in report.gaps]
        assert "Significant Capacity Difference" in gap_types

    def test_acceptable_scale_ratio_no_capacity_gap(self):
        df = make_eq_df([
            ["Drying", "FBD", "Glatt GPCG 150", "Glatt GPCG 150", "150", "200",
             "Glatt", "Glatt", ""],
        ])
        report = self._make_analyzer(df).run_full_analysis()
        # Ratio = 1.33x — within 0.5–2.0 range — no capacity gap
        capacity_gaps = [g for g in report.gaps if "Capacity" in g.attribute]
        assert len(capacity_gaps) == 0


# ---------------------------------------------------------------------------
# ComparabilityAnalyzer — raw materials
# ---------------------------------------------------------------------------

class TestRawMaterialComparison:
    def _make_analyzer(self, rm_df):
        return ComparabilityAnalyzer(
            product="Test Product",
            sending_site="Site A",
            receiving_site="Site B",
            process_params_df=make_pp_df([]),
            equipment_df=make_eq_df([]),
            raw_materials_df=rm_df,
            analytical_methods_df=make_am_df([]),
        )

    def test_aligned_material_no_gap(self):
        df = make_rm_df([
            ["API", "Assay", "Supplier X", "Supplier X", "Ph. Eur.", "Ph. Eur.",
             "98.0 - 102.0%", "98.0 - 102.0%", "Registered", ""],
        ])
        report = self._make_analyzer(df).run_full_analysis()
        assert report.total_gaps == 0

    def test_supplier_change_flagged(self):
        df = make_rm_df([
            ["API", "Assay", "Supplier X", "Supplier Y", "Ph. Eur.", "Ph. Eur.",
             "98.0 - 102.0%", "98.0 - 102.0%", "Registered", ""],
        ])
        report = self._make_analyzer(df).run_full_analysis()
        gap_types = [g.gap_type for g in report.gaps]
        assert "Supplier Change" in gap_types

    def test_grade_mismatch_flagged(self):
        df = make_rm_df([
            ["Lactose", "Identity", "Supplier A", "Supplier A", "Ph. Eur. Grade 1",
             "Ph. Eur. Grade 2", "Conforms", "Conforms", "Compendial", ""],
        ])
        report = self._make_analyzer(df).run_full_analysis()
        gap_types = [g.gap_type for g in report.gaps]
        assert "Grade Mismatch" in gap_types

    def test_specification_mismatch_no_study(self):
        df = make_rm_df([
            ["MCC", "LOD", "FMC", "FMC", "NF", "NF",
             "<=5.0%", "<=6.0%", "Compendial", ""],
        ])
        report = self._make_analyzer(df).run_full_analysis()
        spec_gaps = [g for g in report.gaps if g.gap_type == "Specification Mismatch"]
        assert len(spec_gaps) == 1
        assert spec_gaps[0].requires_study is False


# ---------------------------------------------------------------------------
# ComparabilityReport
# ---------------------------------------------------------------------------

class TestComparabilityReport:
    def test_to_dataframe_empty(self):
        report = ComparabilityReport("P", "S", "R")
        df = report.to_dataframe()
        assert df.empty

    def test_to_dataframe_populated(self):
        report = ComparabilityReport("P", "S", "R")
        report.gaps.append(Gap(
            category="Process Parameter",
            attribute="Impeller Speed",
            sending_value="150 - 200",
            receiving_value="250 - 350",
            gap_type="No-Overlap",
        ))
        df = report.to_dataframe()
        assert len(df) == 1
        assert df.iloc[0]["Gap Type"] == "No-Overlap"

    def test_gaps_requiring_study_filter(self):
        report = ComparabilityReport("P", "S", "R")
        report.gaps.append(Gap("Equipment", "HSG", "GEA", "Diosna", "Type Mismatch",
                                requires_study=True))
        report.gaps.append(Gap("Raw Material", "API Spec", "98-102", "98-102",
                                "Specification Mismatch", requires_study=False))
        assert len(report.gaps_requiring_study) == 1
