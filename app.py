"""
app.py - Streamlit web application for the CMO Technical Transfer Toolkit.

Run with:
    streamlit run app.py
"""

import io
import pandas as pd
import streamlit as st
from pathlib import Path

from src.utils import setup_logging, load_csv, ensure_output_dir
from src.comparability import ComparabilityAnalyzer
from src.risk_scoring import RiskScorer, RPN_HIGH, RPN_MEDIUM, RPN_LOW
from src.document_generator import TechTransferDocumentGenerator
from src.report_generator import (
    generate_gap_report_excel,
    generate_risk_register_pdf,
    generate_risk_register_excel,
)

setup_logging("WARNING")

# ---------------------------------------------------------------------------
# Page config & styling
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="CMO Tech Transfer Toolkit",
    page_icon="🏭",
    layout="wide",
    initial_sidebar_state="expanded",
)

NAVY = "#1F3864"
RED = "#C00000"
AMBER = "#F4B942"
GREEN = "#70AD47"

st.markdown(
    f"""
    <style>
        .stApp {{ background-color: #F8F9FB; }}
        .block-container {{ padding-top: 1.5rem; }}
        h1, h2, h3 {{ color: {NAVY}; }}
        .metric-card {{
            background: white;
            border-radius: 8px;
            padding: 1rem 1.5rem;
            border-left: 5px solid {NAVY};
            box-shadow: 0 1px 4px rgba(0,0,0,0.08);
            margin-bottom: 0.5rem;
        }}
        .risk-high {{ border-left-color: {RED} !important; }}
        .risk-medium {{ border-left-color: {AMBER} !important; }}
        .risk-low {{ border-left-color: {GREEN} !important; }}
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Sidebar — inputs
# ---------------------------------------------------------------------------

with st.sidebar:
    st.image("https://raw.githubusercontent.com/shubhamnehate/cmo-tech-transfer/main/assets/logo_placeholder.png",
             use_container_width=True) if Path("assets/logo_placeholder.png").exists() else None
    st.title("Configuration")

    st.markdown("### Transfer Details")
    product = st.text_input("Product Name", value="Drug Product A (Tablet 10 mg)")
    sending_site = st.text_input("Sending CMO Site", value="Site Alpha — Mumbai")
    receiving_site = st.text_input("Receiving CMO Site", value="Site Beta — Hyderabad")
    transfer_number = st.text_input("Transfer Reference No.", value="TT-2025-001")
    prepared_by = st.text_input("Prepared By", value="S. Nehate")

    st.divider()
    st.markdown("### Data Source")
    data_mode = st.radio(
        "Use",
        ["Sample Data", "Upload CSV Files"],
        index=0,
        help="Select 'Sample Data' to use the bundled demo dataset.",
    )

    uploaded_files = {}
    if data_mode == "Upload CSV Files":
        for fname in ["process_parameters.csv", "equipment_specs.csv",
                      "raw_materials.csv", "analytical_methods.csv"]:
            label = fname.replace("_", " ").replace(".csv", "").title()
            f = st.file_uploader(label, type="csv", key=fname)
            if f:
                uploaded_files[fname] = pd.read_csv(f, dtype=str)

    st.divider()
    run_btn = st.button("Run Analysis", type="primary", use_container_width=True)


# ---------------------------------------------------------------------------
# Helper — load dataframes
# ---------------------------------------------------------------------------

def get_df(name: str) -> pd.DataFrame:
    if name in uploaded_files:
        return uploaded_files[name]
    return load_csv(name)


def read_bytes(path: Path) -> bytes:
    with open(path, "rb") as fh:
        return fh.read()


# ---------------------------------------------------------------------------
# Main panel
# ---------------------------------------------------------------------------

st.title("CMO Technical Transfer — Documentation & Gap Analysis Toolkit")
st.markdown(
    f"**{sending_site}** &nbsp;→&nbsp; **{receiving_site}** &nbsp;|&nbsp; "
    f"Product: **{product}** &nbsp;|&nbsp; Ref: **{transfer_number}**"
)
st.divider()

if not run_btn:
    st.info(
        "Configure the transfer details in the sidebar and click **Run Analysis** to begin.",
        icon="ℹ️",
    )
    st.stop()

# ---------------------------------------------------------------------------
# Run analysis
# ---------------------------------------------------------------------------

with st.spinner("Running comparability analysis..."):
    analyzer = ComparabilityAnalyzer(
        product=product,
        sending_site=sending_site,
        receiving_site=receiving_site,
        process_params_df=get_df("process_parameters.csv"),
        equipment_df=get_df("equipment_specs.csv"),
        raw_materials_df=get_df("raw_materials.csv"),
        analytical_methods_df=get_df("analytical_methods.csv"),
    )
    comparability_report = analyzer.run_full_analysis()

with st.spinner("Scoring risks (ICH Q9)..."):
    scorer = RiskScorer(comparability_report)
    register = scorer.score()

stats = register.summary_stats()

# ---------------------------------------------------------------------------
# Summary metrics
# ---------------------------------------------------------------------------

st.subheader("Analysis Summary")
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Total Gaps", stats.get("Total Gaps", 0))
c2.metric("High Risk", stats.get("High Risk", 0), delta=None)
c3.metric("Medium Risk", stats.get("Medium Risk", 0))
c4.metric("Low Risk", stats.get("Low Risk", 0))
c5.metric("Max RPN", stats.get("Max RPN", 0))

st.divider()

# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------

tab_gaps, tab_risk, tab_docs, tab_data = st.tabs([
    "Comparability Gaps", "Risk Register", "Generate Documents", "Raw Data"
])

# --- TAB 1: Comparability Gaps ---
with tab_gaps:
    st.subheader("Identified Comparability Gaps")

    cat_filter = st.multiselect(
        "Filter by Category",
        options=["Process Parameter", "Equipment", "Raw Material", "Analytical Method"],
        default=["Process Parameter", "Equipment", "Raw Material", "Analytical Method"],
    )

    gap_df = comparability_report.to_dataframe()
    if cat_filter:
        gap_df = gap_df[gap_df["Category"].isin(cat_filter)]

    if gap_df.empty:
        st.success("No gaps identified in selected categories.")
    else:
        def highlight_gap(row):
            styles = [""] * len(row)
            if row.get("Requires Study") == "Yes":
                styles = ["background-color: #FFF3CD; font-weight: bold"] * len(row)
            return styles

        st.dataframe(
            gap_df.style.apply(highlight_gap, axis=1),
            use_container_width=True,
            height=420,
        )

        # Download gap report
        out_dir = ensure_output_dir("reports")
        gap_path = generate_gap_report_excel(comparability_report, out_dir)
        st.download_button(
            label="Download Gap Report (Excel)",
            data=read_bytes(gap_path),
            file_name=gap_path.name,
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    # Breakdown chart
    if not gap_df.empty:
        st.markdown("##### Gap Distribution by Category")
        chart_data = gap_df["Category"].value_counts().reset_index()
        chart_data.columns = ["Category", "Count"]
        st.bar_chart(chart_data.set_index("Category"))


# --- TAB 2: Risk Register ---
with tab_risk:
    st.subheader("ICH Q9 Risk Register")

    level_filter = st.multiselect(
        "Filter by Risk Level",
        options=["High", "Medium", "Low", "Negligible"],
        default=["High", "Medium", "Low"],
    )

    risk_df = register.to_dataframe()
    if level_filter:
        risk_df = risk_df[risk_df["Risk Level"].isin(level_filter)]

    if risk_df.empty:
        st.success("No risks at the selected levels.")
    else:
        def colour_risk(val):
            colors = {"High": "#C00000", "Medium": "#F4B942",
                      "Low": "#70AD47", "Negligible": "#AAAAAA"}
            c = colors.get(val, "")
            return f"background-color: {c}; color: {'white' if val == 'High' else 'black'}; font-weight: bold" if c else ""

        styled = risk_df.style.map(colour_risk, subset=["Risk Level"])
        st.dataframe(styled, use_container_width=True, height=450)

        col_a, col_b = st.columns(2)
        out_dir = ensure_output_dir("reports")
        with col_a:
            pdf_path = generate_risk_register_pdf(register, out_dir)
            st.download_button(
                label="Download Risk Register (PDF)",
                data=read_bytes(pdf_path),
                file_name=pdf_path.name,
                mime="application/pdf",
            )
        with col_b:
            xl_path = generate_risk_register_excel(register, out_dir)
            st.download_button(
                label="Download Risk Register (Excel)",
                data=read_bytes(xl_path),
                file_name=xl_path.name,
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )

    # RPN scatter plot by category
    if not risk_df.empty:
        st.markdown("##### RPN Distribution by Category")
        rpn_chart = risk_df.groupby("Category")["RPN"].mean().reset_index()
        rpn_chart.columns = ["Category", "Average RPN"]
        st.bar_chart(rpn_chart.set_index("Category"))


# --- TAB 3: Generate Documents ---
with tab_docs:
    st.subheader("Generate Tech Transfer Package")
    st.markdown(
        "Generate the full technical transfer document package as a formatted Excel workbook "
        "containing all required sections: process description, equipment matrix, specification "
        "alignment table, and analytical method transfer protocol."
    )

    if st.button("Generate Full TT Package", type="primary"):
        with st.spinner("Building document package..."):
            gen = TechTransferDocumentGenerator(
                product=product,
                sending_site=sending_site,
                receiving_site=receiving_site,
                transfer_number=transfer_number,
                prepared_by=prepared_by,
                output_dir=ensure_output_dir("documents"),
                process_params_df=get_df("process_parameters.csv"),
                equipment_df=get_df("equipment_specs.csv"),
                raw_materials_df=get_df("raw_materials.csv"),
                analytical_methods_df=get_df("analytical_methods.csv"),
            )
            doc_path = gen.generate_package()

        st.success(f"Package generated: `{doc_path.name}`")
        st.download_button(
            label="Download TT Package (Excel)",
            data=read_bytes(doc_path),
            file_name=doc_path.name,
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    st.divider()
    st.markdown("##### What is included in the package?")
    st.markdown("""
| Sheet | Content |
|---|---|
| Cover Page | Document metadata, transfer reference, status |
| Process Description | CPP/KPP parameter ranges — sending vs. receiving |
| Equipment Matrix | Equipment train comparability and scale assessment |
| Specification Alignment | Raw material spec alignment between sites |
| Analytical Method Transfer | AMTP with instrument platform and acceptance criteria |
""")


# --- TAB 4: Raw Data ---
with tab_data:
    st.subheader("Source Data Preview")

    data_tab = st.selectbox("Dataset", [
        "Process Parameters",
        "Equipment Specifications",
        "Raw Materials",
        "Analytical Methods",
    ])

    mapping = {
        "Process Parameters": "process_parameters.csv",
        "Equipment Specifications": "equipment_specs.csv",
        "Raw Materials": "raw_materials.csv",
        "Analytical Methods": "analytical_methods.csv",
    }

    preview_df = get_df(mapping[data_tab])
    st.dataframe(preview_df, use_container_width=True)

# ---------------------------------------------------------------------------
# Footer
# ---------------------------------------------------------------------------

st.divider()
st.markdown(
    "<div style='text-align:center; color:#888; font-size:0.8rem;'>"
    "CMO Technical Transfer Toolkit &nbsp;·&nbsp; "
    "ICH Q9(R1) Compliant &nbsp;·&nbsp; "
    "github.com/shubhamnehate/cmo-tech-transfer"
    "</div>",
    unsafe_allow_html=True,
)
