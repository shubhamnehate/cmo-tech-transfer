"""
main.py - Command-line interface for the CMO Technical Transfer Toolkit.

Usage examples:
    python main.py analyze --product "Drug Product A" \\
                           --sending "Site Alpha" \\
                           --receiving "Site Beta"

    python main.py generate-docs --product "Drug Product A" \\
                                 --sending "Site Alpha" \\
                                 --receiving "Site Beta" \\
                                 --transfer-number TT-2025-001

    python main.py full-report --product "Drug Product A" \\
                               --sending "Site Alpha" \\
                               --receiving "Site Beta"
"""

import argparse
import logging
import sys
from pathlib import Path

from src.utils import setup_logging, ensure_output_dir
from src.comparability import ComparabilityAnalyzer
from src.risk_scoring import RiskScorer
from src.document_generator import TechTransferDocumentGenerator
from src.report_generator import (
    generate_gap_report_excel,
    generate_risk_register_pdf,
    generate_risk_register_excel,
)


def cmd_analyze(args):
    """Run comparability + risk scoring and print a summary."""
    analyzer = ComparabilityAnalyzer(
        product=args.product,
        sending_site=args.sending,
        receiving_site=args.receiving,
    )
    report = analyzer.run_full_analysis()
    scorer = RiskScorer(report)
    register = scorer.score()

    stats = register.summary_stats()

    print("\n" + "=" * 70)
    print(f"  COMPARABILITY & RISK ANALYSIS — {args.product}")
    print(f"  {args.sending}  →  {args.receiving}")
    print("=" * 70)
    print(f"  Total Gaps Identified : {stats.get('Total Gaps', 0)}")
    print(f"  High Risk             : {stats.get('High Risk', 0)}")
    print(f"  Medium Risk           : {stats.get('Medium Risk', 0)}")
    print(f"  Low Risk              : {stats.get('Low Risk', 0)}")
    print(f"  Negligible            : {stats.get('Negligible', 0)}")
    print(f"  Max RPN               : {stats.get('Max RPN', 0)}")
    print(f"  Avg RPN               : {stats.get('Average RPN', 0)}")
    print(f"  Gaps Requiring Study  : {stats.get('Gaps Requiring Study', 0)}")
    print("=" * 70)

    if register.high_risks:
        print("\n  HIGH PRIORITY ITEMS:")
        for item in register.sorted_by_rpn():
            if item.risk_level == "High":
                print(f"    [{item.rpn:>4}]  {item.gap.category}: {item.gap.attribute}")
                print(f"           Gap: {item.gap.gap_type}")
                print(f"           Action: {item.recommended_action[:80]}")
                print()

    print()


def cmd_generate_docs(args):
    """Generate the full Excel tech transfer package."""
    gen = TechTransferDocumentGenerator(
        product=args.product,
        sending_site=args.sending,
        receiving_site=args.receiving,
        transfer_number=getattr(args, "transfer_number", "TT-2025-001"),
        prepared_by=getattr(args, "prepared_by", "S. Nehate"),
    )
    path = gen.generate_package()
    print(f"\n  Tech transfer package generated:")
    print(f"  {path}\n")


def cmd_full_report(args):
    """Run analysis + generate all reports (gap report, risk register PDF + Excel)."""
    output_dir = ensure_output_dir("reports")

    analyzer = ComparabilityAnalyzer(
        product=args.product,
        sending_site=args.sending,
        receiving_site=args.receiving,
    )
    comparability_report = analyzer.run_full_analysis()

    scorer = RiskScorer(comparability_report)
    register = scorer.score()

    gap_xl = generate_gap_report_excel(comparability_report, output_dir)
    risk_pdf = generate_risk_register_pdf(register, output_dir)
    risk_xl = generate_risk_register_excel(register, output_dir)

    print("\n  FULL REPORT GENERATED")
    print("  " + "-" * 50)
    print(f"  Gap Report (Excel)  : {gap_xl}")
    print(f"  Risk Register (PDF) : {risk_pdf}")
    print(f"  Risk Register (XL)  : {risk_xl}")
    print()


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cmo-tt",
        description="CMO Technical Transfer Documentation & Gap Analysis Toolkit",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py analyze --product "Drug A" --sending "Site Alpha" --receiving "Site Beta"
  python main.py generate-docs --product "Drug A" --sending "Site Alpha" --receiving "Site Beta"
  python main.py full-report --product "Drug A" --sending "Site Alpha" --receiving "Site Beta"
        """,
    )
    parser.add_argument("--log-level", default="INFO",
                        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
                        help="Logging verbosity (default: INFO)")

    subparsers = parser.add_subparsers(dest="command", required=True)

    # Shared arguments factory
    def add_common(p):
        p.add_argument("--product", required=True, help="Product name or code")
        p.add_argument("--sending", required=True, metavar="SITE",
                       help="Name of the sending CMO site")
        p.add_argument("--receiving", required=True, metavar="SITE",
                       help="Name of the receiving CMO site")

    # analyze
    p_analyze = subparsers.add_parser("analyze",
                                      help="Run comparability analysis and risk scoring")
    add_common(p_analyze)
    p_analyze.set_defaults(func=cmd_analyze)

    # generate-docs
    p_docs = subparsers.add_parser("generate-docs",
                                   help="Generate Excel tech transfer package documents")
    add_common(p_docs)
    p_docs.add_argument("--transfer-number", default="TT-2025-001",
                        help="Internal tech transfer reference number")
    p_docs.add_argument("--prepared-by", default="S. Nehate",
                        help="Name of document preparer")
    p_docs.set_defaults(func=cmd_generate_docs)

    # full-report
    p_report = subparsers.add_parser("full-report",
                                     help="Run analysis and generate all output reports")
    add_common(p_report)
    p_report.set_defaults(func=cmd_full_report)

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    setup_logging(args.log_level)
    args.func(args)


if __name__ == "__main__":
    main()
