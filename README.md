# CMO Technical Transfer Documentation & Gap Analysis Toolkit

A structured Python toolkit for managing pharmaceutical technical transfer packages between sending and receiving Contract Manufacturing Organisation (CMO) sites.

**Project Period:** January 2024 – March 2025
**Author:** Shubham Nehate
**Stack:** Python, Pandas, openpyxl, Streamlit, ReportLab

---

## Overview

Technical transfers between CMO sites involve moving complex pharmaceutical manufacturing processes, analytical methods, raw material specifications, and equipment trains from a sending site to a receiving site. Without a systematic approach, gaps in process parameters, equipment capabilities, or specification alignment can lead to failed batches, regulatory findings, or significant delays in product supply.

This toolkit automates the comparability analysis and risk-scoring workflow so that pharmaceutical scientists and quality teams can:

- Rapidly identify gaps between sending and receiving site process parameters, equipment, raw materials, and analytical methods
- Score identified gaps using an ICH Q9(R1) FMEA framework (Severity × Occurrence × Detectability) to derive a Risk Priority Number (RPN)
- Prioritise technical transfer activities and define the validation strategy at the receiving CMO
- Generate formatted Excel and PDF documents ready for review and inclusion in the technical transfer package

---

## Features

### Comparability Analysis
- Side-by-side comparison of Critical Process Parameters (CPPs) and Key Process Parameters (KPPs) with range overlap detection
- Equipment train comparability matrix with scale ratio calculation
- Raw material specification alignment across supplier, grade, and test specification
- Analytical method transfer protocol (AMTP) generation covering instrument platforms and transfer types

### ICH Q9 Risk Scoring
- Automatic scoring of all identified gaps by Severity (S), Occurrence (O), and Detectability (D)
- RPN calculation with configurable thresholds (High ≥ 200, Medium ≥ 100, Low ≥ 50)
- Site-specific mitigation recommendations for each gap type
- Prioritised risk register sorted by RPN descending

### Document Generation
- Multi-sheet formatted Excel workbook with:
  - Cover page with document metadata
  - Process Description Document (PDD)
  - Equipment Comparability Matrix
  - Specification Alignment Table
  - Analytical Method Transfer Protocol (AMTP)
- PDF risk register with conditional colouring (Red / Amber / Green)
- Colour-coded Excel gap report with per-category highlighting

### Streamlit Web Interface
- Interactive configuration of product, sending site, and receiving site
- Filterable gap and risk register tables with download buttons
- Summary statistics dashboard with gap distribution charts
- Support for uploading custom CSV data files

---

## Project Structure

```
cmo-tech-transfer/
├── main.py                        # CLI entry point
├── app.py                         # Streamlit web application
├── requirements.txt
├── setup.py
├── config/
│   └── config.yaml                # Thresholds, paths, regulatory references
├── data/
│   └── sample_data/
│       ├── process_parameters.csv
│       ├── equipment_specs.csv
│       ├── raw_materials.csv
│       └── analytical_methods.csv
├── src/
│   ├── __init__.py
│   ├── utils.py                   # Shared utilities and data loaders
│   ├── comparability.py           # Site comparability analysis engine
│   ├── risk_scoring.py            # ICH Q9 FMEA risk scoring module
│   ├── document_generator.py      # Excel TT package generator
│   └── report_generator.py        # PDF and Excel report output
├── tests/
│   ├── test_comparability.py
│   ├── test_risk_scoring.py
│   └── test_document_generator.py
└── output/                        # Generated reports and documents (gitignored)
```

---

## Installation

```bash
# Clone the repository
git clone https://github.com/shubhamnehate/cmo-tech-transfer.git
cd cmo-tech-transfer

# Create a virtual environment
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

---

## Usage

### Command-Line Interface

**Run comparability analysis and risk scoring:**
```bash
python main.py analyze \
    --product "Drug Product A (Tablet 10 mg)" \
    --sending "Site Alpha — Mumbai" \
    --receiving "Site Beta — Hyderabad"
```

**Generate the full Excel TT package:**
```bash
python main.py generate-docs \
    --product "Drug Product A" \
    --sending "Site Alpha" \
    --receiving "Site Beta" \
    --transfer-number TT-2025-001 \
    --prepared-by "S. Nehate"
```

**Generate all reports (gap report + risk register PDF and Excel):**
```bash
python main.py full-report \
    --product "Drug Product A" \
    --sending "Site Alpha" \
    --receiving "Site Beta"
```

### Streamlit Web App

```bash
streamlit run app.py
```

Open `http://localhost:8501` in your browser. Configure the transfer details in the sidebar and click **Run Analysis**.

### Python API

```python
from src.comparability import ComparabilityAnalyzer
from src.risk_scoring import RiskScorer
from src.document_generator import TechTransferDocumentGenerator
from src.report_generator import generate_gap_report_excel, generate_risk_register_pdf

# 1. Run comparability analysis
analyzer = ComparabilityAnalyzer(
    product="Drug Product A",
    sending_site="Site Alpha",
    receiving_site="Site Beta",
)
comparability_report = analyzer.run_full_analysis()

print(f"Total gaps: {comparability_report.total_gaps}")

# 2. Score risks
scorer = RiskScorer(comparability_report)
register = scorer.score()

print(register.summary_stats())

for item in register.sorted_by_rpn()[:5]:
    print(f"[{item.rpn}] {item.gap.attribute} — {item.risk_level}")

# 3. Generate documents
gen = TechTransferDocumentGenerator(
    product="Drug Product A",
    sending_site="Site Alpha",
    receiving_site="Site Beta",
    transfer_number="TT-2025-001",
)
doc_path = gen.generate_package()

# 4. Export reports
gap_path = generate_gap_report_excel(comparability_report)
pdf_path = generate_risk_register_pdf(register)
```

---

## Sample Data

The `data/sample_data/` directory includes realistic demo data for a solid oral dosage form (tablet) technical transfer covering:

| File | Content |
|---|---|
| `process_parameters.csv` | 25 CPPs/KPPs across granulation, drying, blending, compression, and coating |
| `equipment_specs.csv` | 13 equipment items including granulators, FBDs, tablet presses, and coaters |
| `raw_materials.csv` | 19 raw material attributes covering API, excipients, and process water |
| `analytical_methods.csv` | 16 analytical test methods including HPLC, dissolution, and XRPD |

---

## Regulatory Alignment

| Area | Reference |
|---|---|
| Risk Management | ICH Q9(R1) Quality Risk Management (2023) |
| Pharmaceutical Development | ICH Q8(R2) |
| Quality System | ICH Q10 Pharmaceutical Quality System |
| API GMP | ICH Q7 |
| Analytical Validation | ICH Q2(R2) (2023) |
| Process Validation | FDA Process Validation Guidance (2011) |

---

## Running Tests

```bash
pip install pytest
pytest tests/ -v
```

---

## Output Files

All generated files are saved to the `output/` directory:

```
output/
├── documents/
│   └── TT_Package_<Product>_<timestamp>.xlsx
└── reports/
    ├── Gap_Report_<Product>_<timestamp>.xlsx
    ├── Risk_Register_<Product>_<timestamp>.pdf
    └── Risk_Register_<Product>_<timestamp>.xlsx
```

---

## License

MIT License. See `LICENSE` for details.
