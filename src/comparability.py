"""
comparability.py - Site comparability analysis engine.

Compares process parameters, equipment specifications, environmental conditions,
and raw material attributes between sending and receiving CMO sites to identify
gaps requiring technical risk assessment or additional studies.
"""

import logging
import pandas as pd
from dataclasses import dataclass, field
from typing import Optional

from .utils import load_csv, ranges_overlap, numeric_or_nan

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class Gap:
    """A single identified comparability gap between two sites."""
    category: str          # e.g. "Process Parameter", "Equipment", "Raw Material"
    attribute: str         # Parameter / attribute name
    sending_value: str
    receiving_value: str
    gap_type: str          # "Out-of-Range", "No-Overlap", "Specification Mismatch", etc.
    notes: str = ""
    requires_study: bool = True


@dataclass
class ComparabilityReport:
    """Aggregated result of a full site comparability exercise."""
    product: str
    sending_site: str
    receiving_site: str
    gaps: list = field(default_factory=list)

    @property
    def total_gaps(self) -> int:
        return len(self.gaps)

    @property
    def gaps_requiring_study(self) -> list:
        return [g for g in self.gaps if g.requires_study]

    def to_dataframe(self) -> pd.DataFrame:
        if not self.gaps:
            return pd.DataFrame(columns=[
                "Category", "Attribute", "Sending Value",
                "Receiving Value", "Gap Type", "Requires Study", "Notes"
            ])
        return pd.DataFrame([
            {
                "Category": g.category,
                "Attribute": g.attribute,
                "Sending Value": g.sending_value,
                "Receiving Value": g.receiving_value,
                "Gap Type": g.gap_type,
                "Requires Study": "Yes" if g.requires_study else "No",
                "Notes": g.notes,
            }
            for g in self.gaps
        ])


# ---------------------------------------------------------------------------
# Comparability engine
# ---------------------------------------------------------------------------

class ComparabilityAnalyzer:
    """
    Performs side-by-side comparisons for all technical transfer domains.

    Usage:
        analyzer = ComparabilityAnalyzer(product="Drug Product A",
                                         sending_site="Site Alpha",
                                         receiving_site="Site Beta")
        report = analyzer.run_full_analysis()
    """

    def __init__(
        self,
        product: str,
        sending_site: str,
        receiving_site: str,
        process_params_df: Optional[pd.DataFrame] = None,
        equipment_df: Optional[pd.DataFrame] = None,
        raw_materials_df: Optional[pd.DataFrame] = None,
        analytical_methods_df: Optional[pd.DataFrame] = None,
    ):
        self.product = product
        self.sending_site = sending_site
        self.receiving_site = receiving_site

        # Load from sample data if not provided
        self.process_params_df = process_params_df if process_params_df is not None else load_csv("process_parameters.csv")
        self.equipment_df = equipment_df if equipment_df is not None else load_csv("equipment_specs.csv")
        self.raw_materials_df = raw_materials_df if raw_materials_df is not None else load_csv("raw_materials.csv")
        self.analytical_methods_df = analytical_methods_df if analytical_methods_df is not None else load_csv("analytical_methods.csv")

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def run_full_analysis(self) -> ComparabilityReport:
        report = ComparabilityReport(
            product=self.product,
            sending_site=self.sending_site,
            receiving_site=self.receiving_site,
        )
        report.gaps.extend(self._compare_process_parameters())
        report.gaps.extend(self._compare_equipment())
        report.gaps.extend(self._compare_raw_materials())
        report.gaps.extend(self._compare_analytical_methods())

        logger.info(
            "Comparability analysis complete: %d gap(s) identified for '%s'",
            report.total_gaps,
            self.product,
        )
        return report

    # ------------------------------------------------------------------
    # Domain-specific comparators
    # ------------------------------------------------------------------

    def _compare_process_parameters(self) -> list:
        gaps = []
        df = self.process_params_df.copy()

        for _, row in df.iterrows():
            param = row.get("Parameter", "Unknown")
            send_val = str(row.get("Sending_Site_Range", "")).strip()
            recv_val = str(row.get("Receiving_Site_Range", "")).strip()
            critical = str(row.get("Critical", "No")).strip().upper()

            if send_val == recv_val:
                continue

            overlap = ranges_overlap(send_val, recv_val)
            if not overlap:
                gap_type = "No-Overlap"
                requires_study = True
                notes = (
                    "Ranges do not overlap. Bridging study or range justification required."
                    if critical == "YES"
                    else "Ranges differ; evaluate impact on process robustness."
                )
            else:
                # Partial overlap — flag for review but may not require a full study
                gap_type = "Partial Overlap"
                requires_study = critical == "YES"
                notes = "Partial numeric overlap. CPP risk assessment recommended." if critical == "YES" else "Minor range difference; document rationale."

            gaps.append(Gap(
                category="Process Parameter",
                attribute=param,
                sending_value=send_val,
                receiving_value=recv_val,
                gap_type=gap_type,
                notes=notes,
                requires_study=requires_study,
            ))

        logger.debug("Process parameter gaps found: %d", len(gaps))
        return gaps

    def _compare_equipment(self) -> list:
        gaps = []
        df = self.equipment_df.copy()

        for _, row in df.iterrows():
            equip_name = row.get("Equipment", "Unknown")
            send_equip = str(row.get("Sending_Site_Equipment", "")).strip()
            recv_equip = str(row.get("Receiving_Site_Equipment", "")).strip()
            send_cap = str(row.get("Sending_Capacity_L", "")).strip()
            recv_cap = str(row.get("Receiving_Capacity_L", "")).strip()

            # Equipment type mismatch
            if send_equip.lower() != recv_equip.lower():
                gaps.append(Gap(
                    category="Equipment",
                    attribute=equip_name,
                    sending_value=send_equip,
                    receiving_value=recv_equip,
                    gap_type="Equipment Type Mismatch",
                    notes="Different equipment design/manufacturer. Scale-up or design qualification may be required.",
                    requires_study=True,
                ))

            # Capacity comparison
            sc = numeric_or_nan(send_cap)
            rc = numeric_or_nan(recv_cap)
            if not (pd.isna(sc) or pd.isna(rc)):
                ratio = rc / sc if sc != 0 else float("inf")
                if ratio > 2.0 or ratio < 0.5:
                    gaps.append(Gap(
                        category="Equipment",
                        attribute=f"{equip_name} - Capacity",
                        sending_value=f"{send_cap} L",
                        receiving_value=f"{recv_cap} L",
                        gap_type="Significant Capacity Difference",
                        notes=f"Scale ratio = {ratio:.2f}x. Scale-dependent process parameters must be re-evaluated.",
                        requires_study=True,
                    ))

        logger.debug("Equipment gaps found: %d", len(gaps))
        return gaps

    def _compare_raw_materials(self) -> list:
        gaps = []
        df = self.raw_materials_df.copy()

        for _, row in df.iterrows():
            material = row.get("Material", "Unknown")
            send_supplier = str(row.get("Sending_Supplier", "")).strip()
            recv_supplier = str(row.get("Receiving_Supplier", "")).strip()
            send_grade = str(row.get("Sending_Grade", "")).strip()
            recv_grade = str(row.get("Receiving_Grade", "")).strip()
            send_spec = str(row.get("Sending_Specification", "")).strip()
            recv_spec = str(row.get("Receiving_Specification", "")).strip()

            if send_supplier.lower() != recv_supplier.lower():
                gaps.append(Gap(
                    category="Raw Material",
                    attribute=f"{material} - Supplier",
                    sending_value=send_supplier,
                    receiving_value=recv_supplier,
                    gap_type="Supplier Change",
                    notes="Supplier qualification and comparability testing required per ICH Q7.",
                    requires_study=True,
                ))

            if send_grade.lower() != recv_grade.lower():
                gaps.append(Gap(
                    category="Raw Material",
                    attribute=f"{material} - Grade",
                    sending_value=send_grade,
                    receiving_value=recv_grade,
                    gap_type="Grade Mismatch",
                    notes="Confirm compendial compliance and evaluate impact on product quality.",
                    requires_study=True,
                ))

            if send_spec != recv_spec:
                gaps.append(Gap(
                    category="Raw Material",
                    attribute=f"{material} - Specification",
                    sending_value=send_spec,
                    receiving_value=recv_spec,
                    gap_type="Specification Mismatch",
                    notes="Specification alignment required prior to tech transfer completion.",
                    requires_study=False,
                ))

        logger.debug("Raw material gaps found: %d", len(gaps))
        return gaps

    def _compare_analytical_methods(self) -> list:
        gaps = []
        df = self.analytical_methods_df.copy()

        for _, row in df.iterrows():
            test_name = row.get("Test", "Unknown")
            send_method = str(row.get("Sending_Method_Ref", "")).strip()
            recv_method = str(row.get("Receiving_Method_Ref", "")).strip()
            send_instrument = str(row.get("Sending_Instrument", "")).strip()
            recv_instrument = str(row.get("Receiving_Instrument", "")).strip()
            transfer_type = str(row.get("Transfer_Type", "Full Transfer")).strip()

            if send_method.lower() != recv_method.lower():
                gaps.append(Gap(
                    category="Analytical Method",
                    attribute=f"{test_name} - Method Reference",
                    sending_value=send_method,
                    receiving_value=recv_method,
                    gap_type="Method Reference Mismatch",
                    notes="Harmonize method references and confirm version control alignment.",
                    requires_study=False,
                ))

            if send_instrument.lower() != recv_instrument.lower():
                requires = transfer_type.lower() in ("full transfer", "co-validation")
                gaps.append(Gap(
                    category="Analytical Method",
                    attribute=f"{test_name} - Instrument Platform",
                    sending_value=send_instrument,
                    receiving_value=recv_instrument,
                    gap_type="Instrument Platform Difference",
                    notes=(
                        "Different instrument platforms detected. "
                        "Method transfer/validation experiments required."
                        if requires
                        else "Different instruments; evaluate equivalence via cross-validation."
                    ),
                    requires_study=requires,
                ))

        logger.debug("Analytical method gaps found: %d", len(gaps))
        return gaps
