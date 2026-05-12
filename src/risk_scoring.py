"""
risk_scoring.py - ICH Q9-based quality risk management scoring module.

Ranks identified gaps by Severity, Occurrence (Probability), and Detectability
to compute a Risk Priority Number (RPN). Outputs a prioritized risk register
that guides the technical transfer validation strategy.

Reference: ICH Q9(R1) Quality Risk Management (2023)
"""

import logging
import pandas as pd
from dataclasses import dataclass, field
from typing import List, Optional

from .comparability import Gap, ComparabilityReport

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Scoring scale definitions (1–10, aligned with ICH Q9 FMEA approach)
# ---------------------------------------------------------------------------

SEVERITY_SCALE = {
    1: "No discernible patient impact",
    2: "Very minor — cosmetic / aesthetics only",
    3: "Minor quality attribute deviation, no safety concern",
    4: "Minor CQA impact, within specification limits",
    5: "Moderate CQA impact, risk of OOS but correctable",
    6: "Moderate — likely specification exceedance without mitigation",
    7: "Significant patient safety or product efficacy risk",
    8: "High patient risk; potential for serious adverse event",
    9: "Critical — life-threatening potential",
    10: "Catastrophic — direct link to fatality or severe harm",
}

OCCURRENCE_SCALE = {
    1: "Extremely unlikely (<1 in 10,000 batches)",
    2: "Very remote (1 in 1,000 – 10,000)",
    3: "Remote (1 in 100 – 1,000)",
    4: "Occasional (1 in 50 – 100)",
    5: "Infrequent (1 in 20 – 50)",
    6: "Moderate (1 in 10 – 20)",
    7: "Frequent (1 in 5 – 10)",
    8: "High (1 in 2 – 5)",
    9: "Very high (>1 in 2)",
    10: "Almost certain to occur",
}

DETECTABILITY_SCALE = {
    1: "Virtually certain detection before next step",
    2: "Very high likelihood of early detection",
    3: "High — in-process controls almost certainly catch the failure",
    4: "Moderately high — existing IPC likely to detect",
    5: "Moderate — existing IPC may or may not detect",
    6: "Low — current controls are unlikely to detect",
    7: "Very low — detection relies on final product testing only",
    8: "Remote — failure mode not covered by current testing",
    9: "Very remote — no direct test for this failure mode",
    10: "Undetectable with current control strategy",
}

# RPN thresholds
RPN_HIGH = 200
RPN_MEDIUM = 100
RPN_LOW = 50


# ---------------------------------------------------------------------------
# Category-level default scoring heuristics
# ---------------------------------------------------------------------------

_DEFAULT_SCORES = {
    "Process Parameter": {
        "No-Overlap": (8, 6, 5),
        "Partial Overlap": (5, 4, 4),
        "default": (4, 3, 4),
    },
    "Equipment": {
        "Equipment Type Mismatch": (7, 5, 5),
        "Significant Capacity Difference": (7, 6, 4),
        "default": (5, 4, 4),
    },
    "Raw Material": {
        "Supplier Change": (7, 5, 5),
        "Grade Mismatch": (6, 5, 5),
        "Specification Mismatch": (5, 4, 5),
        "default": (4, 4, 4),
    },
    "Analytical Method": {
        "Method Reference Mismatch": (3, 5, 3),
        "Instrument Platform Difference": (5, 5, 4),
        "default": (3, 4, 4),
    },
}


def _lookup_default_scores(category: str, gap_type: str):
    cat_map = _DEFAULT_SCORES.get(category, {})
    return cat_map.get(gap_type, cat_map.get("default", (5, 5, 5)))


# ---------------------------------------------------------------------------
# Risk item dataclass
# ---------------------------------------------------------------------------

@dataclass
class RiskItem:
    gap: Gap
    severity: int = 5
    occurrence: int = 5
    detectability: int = 5
    mitigation: str = ""

    @property
    def rpn(self) -> int:
        return self.severity * self.occurrence * self.detectability

    @property
    def risk_level(self) -> str:
        if self.rpn >= RPN_HIGH:
            return "High"
        if self.rpn >= RPN_MEDIUM:
            return "Medium"
        if self.rpn >= RPN_LOW:
            return "Low"
        return "Negligible"

    @property
    def recommended_action(self) -> str:
        if self.risk_level == "High":
            return "Immediate action required. Define risk mitigation before tech transfer proceeds."
        if self.risk_level == "Medium":
            return "Mitigation plan required. Include in validation protocol."
        if self.risk_level == "Low":
            return "Monitor. Document rationale; include in tech transfer report."
        return "Accept risk. Document in tech transfer summary."

    @property
    def severity_description(self) -> str:
        return SEVERITY_SCALE.get(self.severity, "")

    @property
    def occurrence_description(self) -> str:
        return OCCURRENCE_SCALE.get(self.occurrence, "")

    @property
    def detectability_description(self) -> str:
        return DETECTABILITY_SCALE.get(self.detectability, "")


# ---------------------------------------------------------------------------
# Risk scoring engine
# ---------------------------------------------------------------------------

@dataclass
class RiskRegister:
    """Holds all scored risk items for a technical transfer exercise."""
    product: str
    sending_site: str
    receiving_site: str
    items: List[RiskItem] = field(default_factory=list)

    @property
    def high_risks(self) -> List[RiskItem]:
        return [i for i in self.items if i.risk_level == "High"]

    @property
    def medium_risks(self) -> List[RiskItem]:
        return [i for i in self.items if i.risk_level == "Medium"]

    @property
    def low_risks(self) -> List[RiskItem]:
        return [i for i in self.items if i.risk_level == "Low"]

    @property
    def negligible_risks(self) -> List[RiskItem]:
        return [i for i in self.items if i.risk_level == "Negligible"]

    def sorted_by_rpn(self, descending: bool = True) -> List[RiskItem]:
        return sorted(self.items, key=lambda x: x.rpn, reverse=descending)

    def to_dataframe(self) -> pd.DataFrame:
        if not self.items:
            return pd.DataFrame()
        rows = []
        for item in self.sorted_by_rpn():
            rows.append({
                "Category": item.gap.category,
                "Attribute": item.gap.attribute,
                "Gap Type": item.gap.gap_type,
                "Sending Value": item.gap.sending_value,
                "Receiving Value": item.gap.receiving_value,
                "Severity (S)": item.severity,
                "Occurrence (O)": item.occurrence,
                "Detectability (D)": item.detectability,
                "RPN": item.rpn,
                "Risk Level": item.risk_level,
                "Recommended Action": item.recommended_action,
                "Mitigation": item.mitigation,
                "Notes": item.gap.notes,
            })
        return pd.DataFrame(rows)

    def summary_stats(self) -> dict:
        total = len(self.items)
        if total == 0:
            return {}
        rpns = [i.rpn for i in self.items]
        return {
            "Total Gaps": total,
            "High Risk": len(self.high_risks),
            "Medium Risk": len(self.medium_risks),
            "Low Risk": len(self.low_risks),
            "Negligible": len(self.negligible_risks),
            "Max RPN": max(rpns),
            "Average RPN": round(sum(rpns) / total, 1),
            "Gaps Requiring Study": sum(1 for i in self.items if i.gap.requires_study),
        }


class RiskScorer:
    """
    Scores a ComparabilityReport against ICH Q9(R1) FMEA criteria and returns
    a prioritized RiskRegister.

    Usage:
        scorer = RiskScorer(comparability_report)
        register = scorer.score()
    """

    def __init__(self, report: ComparabilityReport,
                 custom_scores: Optional[dict] = None):
        self.report = report
        self.custom_scores = custom_scores or {}

    def score(self) -> RiskRegister:
        register = RiskRegister(
            product=self.report.product,
            sending_site=self.report.sending_site,
            receiving_site=self.report.receiving_site,
        )

        for gap in self.report.gaps:
            key = (gap.category, gap.attribute)
            if key in self.custom_scores:
                s, o, d = self.custom_scores[key]
            else:
                s, o, d = _lookup_default_scores(gap.category, gap.gap_type)

            mitigation = self._suggest_mitigation(gap)

            register.items.append(RiskItem(
                gap=gap,
                severity=s,
                occurrence=o,
                detectability=d,
                mitigation=mitigation,
            ))

        logger.info(
            "Risk scoring complete: %d items scored (High=%d, Medium=%d, Low=%d)",
            len(register.items),
            len(register.high_risks),
            len(register.medium_risks),
            len(register.low_risks),
        )
        return register

    def _suggest_mitigation(self, gap: Gap) -> str:
        mitigations = {
            "No-Overlap": (
                "Conduct scale-down model studies at both sites. "
                "Establish acceptable parameter range with DoE. "
                "Update process description document."
            ),
            "Partial Overlap": (
                "Perform comparability study using representative batches. "
                "Document CPP impact assessment in risk file."
            ),
            "Equipment Type Mismatch": (
                "Perform equipment qualification (IQ/OQ/PQ) at receiving site. "
                "Conduct mixer/equipment characterization run before PPQ."
            ),
            "Significant Capacity Difference": (
                "Develop scale-up/scale-down justification. "
                "Conduct engineering batch at receiving site scale. "
                "Reassess process parameters at new scale."
            ),
            "Supplier Change": (
                "Complete supplier qualification per SOPs. "
                "Test incoming material against agreed specification. "
                "Conduct side-by-side material compatibility study."
            ),
            "Grade Mismatch": (
                "Confirm pharmacopoeial compliance of receiving site grade. "
                "Evaluate impact on formulation performance and stability."
            ),
            "Specification Mismatch": (
                "Align specifications between sites via change control. "
                "Obtain regulatory approval if specification is registered."
            ),
            "Method Reference Mismatch": (
                "Reconcile method version numbers. "
                "Issue updated SOP at receiving site laboratory."
            ),
            "Instrument Platform Difference": (
                "Execute method transfer protocol (MTP). "
                "Perform parallel testing on reference standards. "
                "Document equivalence via statistical acceptance criteria."
            ),
        }
        return mitigations.get(gap.gap_type, "Evaluate impact and define site-specific mitigation actions.")
