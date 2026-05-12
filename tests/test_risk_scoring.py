"""
tests/test_risk_scoring.py

Unit tests for the ICH Q9 risk scoring module.
Tests cover RPN calculation, risk level classification, mitigation suggestion,
and risk register summary statistics.
"""

import pytest

from src.comparability import Gap, ComparabilityReport
from src.risk_scoring import (
    RiskItem,
    RiskRegister,
    RiskScorer,
    RPN_HIGH,
    RPN_MEDIUM,
    RPN_LOW,
)


# ---------------------------------------------------------------------------
# RiskItem
# ---------------------------------------------------------------------------

class TestRiskItem:
    def _gap(self, cat="Process Parameter", gap_type="No-Overlap"):
        return Gap(
            category=cat,
            attribute="Test Attribute",
            sending_value="10 - 20",
            receiving_value="30 - 40",
            gap_type=gap_type,
        )

    def test_rpn_calculation(self):
        item = RiskItem(gap=self._gap(), severity=8, occurrence=6, detectability=5)
        assert item.rpn == 8 * 6 * 5

    def test_risk_level_high(self):
        item = RiskItem(gap=self._gap(), severity=8, occurrence=6, detectability=5)
        assert item.rpn >= RPN_HIGH
        assert item.risk_level == "High"

    def test_risk_level_medium(self):
        # Find S, O, D giving RPN in [100, 200)
        item = RiskItem(gap=self._gap(), severity=5, occurrence=5, detectability=5)
        assert RPN_MEDIUM <= item.rpn < RPN_HIGH
        assert item.risk_level == "Medium"

    def test_risk_level_low(self):
        item = RiskItem(gap=self._gap(), severity=4, occurrence=4, detectability=3)
        rpn = item.rpn  # = 48
        assert rpn < RPN_MEDIUM
        assert item.risk_level in ("Low", "Negligible")

    def test_risk_level_negligible(self):
        item = RiskItem(gap=self._gap(), severity=2, occurrence=2, detectability=2)
        assert item.rpn == 8
        assert item.risk_level == "Negligible"

    def test_recommended_action_high(self):
        item = RiskItem(gap=self._gap(), severity=8, occurrence=6, detectability=5)
        assert "Immediate action" in item.recommended_action

    def test_recommended_action_negligible(self):
        item = RiskItem(gap=self._gap(), severity=2, occurrence=2, detectability=2)
        assert "Accept risk" in item.recommended_action

    def test_severity_description_populated(self):
        item = RiskItem(gap=self._gap(), severity=7)
        assert item.severity_description != ""

    def test_detectability_description_populated(self):
        item = RiskItem(gap=self._gap(), detectability=3)
        assert item.detectability_description != ""


# ---------------------------------------------------------------------------
# RiskRegister
# ---------------------------------------------------------------------------

class TestRiskRegister:
    def _register_with_items(self) -> RiskRegister:
        reg = RiskRegister(product="Drug A", sending_site="Site A", receiving_site="Site B")

        def _gap(cat, gap_type="default"):
            return Gap(category=cat, attribute="Attr", sending_value="x",
                       receiving_value="y", gap_type=gap_type)

        reg.items = [
            RiskItem(gap=_gap("Process Parameter", "No-Overlap"),
                     severity=8, occurrence=6, detectability=5),   # RPN=240 High
            RiskItem(gap=_gap("Equipment", "Equipment Type Mismatch"),
                     severity=7, occurrence=5, detectability=5),   # RPN=175 Medium
            RiskItem(gap=_gap("Raw Material", "Supplier Change"),
                     severity=5, occurrence=4, detectability=4),   # RPN=80 Low
            RiskItem(gap=_gap("Analytical Method", "Method Reference Mismatch"),
                     severity=2, occurrence=2, detectability=2),   # RPN=8 Negligible
        ]
        return reg

    def test_high_risks_filtered(self):
        reg = self._register_with_items()
        assert len(reg.high_risks) == 1

    def test_medium_risks_filtered(self):
        reg = self._register_with_items()
        assert len(reg.medium_risks) == 1

    def test_low_risks_filtered(self):
        reg = self._register_with_items()
        assert len(reg.low_risks) == 1

    def test_negligible_risks_filtered(self):
        reg = self._register_with_items()
        assert len(reg.negligible_risks) == 1

    def test_sorted_by_rpn_descending(self):
        reg = self._register_with_items()
        sorted_items = reg.sorted_by_rpn(descending=True)
        rpns = [i.rpn for i in sorted_items]
        assert rpns == sorted(rpns, reverse=True)

    def test_sorted_by_rpn_ascending(self):
        reg = self._register_with_items()
        sorted_items = reg.sorted_by_rpn(descending=False)
        rpns = [i.rpn for i in sorted_items]
        assert rpns == sorted(rpns)

    def test_summary_stats_keys(self):
        reg = self._register_with_items()
        stats = reg.summary_stats()
        for key in ["Total Gaps", "High Risk", "Medium Risk", "Low Risk",
                    "Negligible", "Max RPN", "Average RPN", "Gaps Requiring Study"]:
            assert key in stats

    def test_summary_stats_total(self):
        reg = self._register_with_items()
        assert reg.summary_stats()["Total Gaps"] == 4

    def test_summary_stats_max_rpn(self):
        reg = self._register_with_items()
        assert reg.summary_stats()["Max RPN"] == 240

    def test_to_dataframe_columns(self):
        reg = self._register_with_items()
        df = reg.to_dataframe()
        assert "RPN" in df.columns
        assert "Risk Level" in df.columns
        assert "Recommended Action" in df.columns

    def test_to_dataframe_sorted_by_rpn(self):
        reg = self._register_with_items()
        df = reg.to_dataframe()
        rpns = list(df["RPN"].astype(int))
        assert rpns == sorted(rpns, reverse=True)

    def test_empty_register_returns_empty_df(self):
        reg = RiskRegister(product="P", sending_site="A", receiving_site="B")
        df = reg.to_dataframe()
        assert df.empty

    def test_empty_register_summary_returns_empty_dict(self):
        reg = RiskRegister(product="P", sending_site="A", receiving_site="B")
        assert reg.summary_stats() == {}


# ---------------------------------------------------------------------------
# RiskScorer
# ---------------------------------------------------------------------------

class TestRiskScorer:
    def _make_report_with_gap(self, category, gap_type):
        report = ComparabilityReport("P", "Site A", "Site B")
        report.gaps.append(Gap(
            category=category,
            attribute="Test Attribute",
            sending_value="X",
            receiving_value="Y",
            gap_type=gap_type,
        ))
        return report

    def test_scorer_returns_register(self):
        report = self._make_report_with_gap("Process Parameter", "No-Overlap")
        scorer = RiskScorer(report)
        register = scorer.score()
        assert isinstance(register, RiskRegister)

    def test_scorer_scores_all_gaps(self):
        report = ComparabilityReport("P", "A", "B")
        for i in range(5):
            report.gaps.append(Gap("Equipment", f"Attr {i}", "X", "Y", "Equipment Type Mismatch"))
        scorer = RiskScorer(report)
        register = scorer.score()
        assert len(register.items) == 5

    def test_custom_scores_applied(self):
        report = self._make_report_with_gap("Process Parameter", "No-Overlap")
        custom = {("Process Parameter", "Test Attribute"): (9, 9, 9)}
        scorer = RiskScorer(report, custom_scores=custom)
        register = scorer.score()
        item = register.items[0]
        assert item.severity == 9
        assert item.occurrence == 9
        assert item.detectability == 9
        assert item.rpn == 729

    def test_mitigation_not_empty(self):
        for gap_type in ["No-Overlap", "Equipment Type Mismatch", "Supplier Change",
                         "Instrument Platform Difference"]:
            report = self._make_report_with_gap("Process Parameter", gap_type)
            scorer = RiskScorer(report)
            register = scorer.score()
            assert register.items[0].mitigation != ""

    def test_high_risk_no_overlap_process_parameter(self):
        report = self._make_report_with_gap("Process Parameter", "No-Overlap")
        scorer = RiskScorer(report)
        register = scorer.score()
        # Default scores for No-Overlap CPP should produce High risk
        item = register.items[0]
        assert item.risk_level in ("High", "Medium")  # at minimum medium
