import streamlit as st
import pandas as pd
import io
from logic_engine import run_audit, generate_root_cause_summary
from database import save_audit_results, get_trend_data

# =============================================================================
# PAGE CONFIG
# =============================================================================
st.set_page_config(page_title="Staffing Revenue Assurance", layout="wide", page_icon="🛡️")

# Custom Styling
st.markdown("""
<style>
    .metric-card {
        background-color: #f0f2f6;
        padding: 20px;
        border-radius: 10px;
        text-align: center;
    }
    .stButton>button {
        width: 320px;
        background-color: #00C851;
        color: white;
        font-weight: bold;
        display: block;
        margin: 0 auto;
        border: 2px solid #00C851;
    }
    .stButton>button:hover {
        background-color: #00a844;
        color: white;
        border: 2px solid #00a844;
    }
    div[data-testid="stMetric"] {
        background-color: #f8f9fa;
        border: 1px solid #e9ecef;
        padding: 15px;
        border-radius: 10px;
    }
</style>
""", unsafe_allow_html=True)

# =============================================================================
# HEADER
# =============================================================================
st.title("EnviScale - Revenue Assurance Dashboard")

# =============================================================================
# SIDEBAR — File Uploads + Settings + Demo Mode
# =============================================================================
st.sidebar.header("📂 Upload Data")
vms_file = st.sidebar.file_uploader("Upload VMS Export", type=['csv'])
payroll_file = st.sidebar.file_uploader("Upload Payroll Register", type=['csv'])
contract_file = st.sidebar.file_uploader("Upload Master Rates", type=['csv'])

# Demo Mode
st.sidebar.markdown("---")
if st.sidebar.button("📊 Load Sample Data (Demo)"):
    demo_vms = pd.DataFrame({
        'Candidate_Name': ['John Doe', 'Jane Smith', 'Bob Jones', 'Alice Wang',
                           'Carlos Rivera', 'Diana Price', 'Evan Brooks'],
        'VMS_ID': ['VMS001', 'VMS002', 'VMS003', 'VMS004', 'VMS005', 'VMS006', 'VMS007'],
        'Week_Ending': ['2026-02-14'] * 7,
        'Regular_Hours': [0, 45, 40, 40, 40, 40, 40],
        'OT_Hours': [0, 0, 0, 5, 0, 0, 8],
        'Bill_Rate': [0, 50.0, 55.0, 60.0, 55.0, 52.0, 58.0]
    })
    # John Doe is missing from VMS (Ghost Shift). Jane billed at $50 but contract is $60 (Rate Leakage).
    # Alice has OT in payroll but 0 in VMS (Unbilled OT). Carlos has OT (Unbilled OT).
    demo_payroll = pd.DataFrame({
        'Employee_Name': ['John Doe', 'Jane Smith', 'Jane Smith', 'Bob Jones',
                          'Alice Wang', 'Alice Wang', 'Carlos Rivera', 'Carlos Rivera',
                          'Diana Price', 'Evan Brooks', 'Evan Brooks'],
        'Emp_ID': ['E001', 'E002', 'E002', 'E003', 'E004', 'E004', 'E005', 'E005',
                   'E006', 'E007', 'E007'],
        'Check_Date': ['2026-02-16'] * 11,
        'Pay_Code': ['REG', 'REG', 'OT', 'REG', 'REG', 'OT', 'REG', 'OT',
                     'REG', 'REG', 'OT'],
        'Hours_Paid': [40, 40, 5, 40, 40, 5, 40, 3, 40, 40, 8]
    })
    demo_contract = pd.DataFrame({
        'Candidate_Name': ['John Doe', 'Jane Smith', 'Bob Jones', 'Alice Wang',
                           'Carlos Rivera', 'Diana Price', 'Evan Brooks'],
        'Contract_Bill_Rate': [55.0, 60.0, 55.0, 60.0, 55.0, 55.0, 58.0]
    })

    results = run_audit(demo_vms, demo_payroll, demo_contract, 30)
    if 'Financial_Leakage' in results.columns:
        results = results.sort_values(by="Financial_Leakage", ascending=False)
        results['Financial_Leakage'] = results['Financial_Leakage'].round(2)

    st.session_state['audit_results'] = results
    st.session_state['audit_ran'] = True
    st.session_state['total_records'] = len(demo_payroll)
    st.session_state['week_ending'] = '2026-02-14'
    st.session_state['demo_mode'] = True

    # Populate fake historical trend data for demo (shows ROI improvement over 6 weeks)
    from database import _get_connection
    conn = _get_connection()
    conn.execute("DELETE FROM audit_results WHERE Week_Ending LIKE '2026-01%'")
    fake_weeks = [
        ('2026-01-04', 4200, 15),
        ('2026-01-11', 3800, 12),
        ('2026-01-18', 2550, 8),
        ('2026-01-25', 1900, 6),
        ('2026-02-01', 1200, 4),
        ('2026-02-08', 800, 3),
    ]
    for week, leakage, count in fake_weeks:
        per_row_leakage = leakage / count
        for i in range(count):
            conn.execute("""
                INSERT OR REPLACE INTO audit_results
                (Week_Ending, Financial_Leakage, Employee_Name, Error_Type, Audit_Date)
                VALUES (?, ?, ?, 'Ghost Shift', datetime('now'))
            """, (week, per_row_leakage, f'Demo Worker {i+1}'))
    conn.commit()
    conn.close()
    # Save current demo results too
    save_audit_results(results, '2026-02-14')

# Settings
st.sidebar.markdown("---")
st.sidebar.header("⚙️ Settings")

cutoff_preset = st.sidebar.radio(
    "Billing Cutoff Window",
    options=["Standard (30 days)", "Strict (14 days)", "Extended (60 days)", "Custom"],
    index=0
)

if cutoff_preset == "Custom":
    billing_cutoff_days = st.sidebar.slider(
        "Custom Days", min_value=7, max_value=90, value=30
    )
else:
    cutoff_map = {"Standard (30 days)": 30, "Strict (14 days)": 14, "Extended (60 days)": 60}
    billing_cutoff_days = cutoff_map[cutoff_preset]

st.sidebar.caption(f"Current cutoff: **{billing_cutoff_days} days** after week end")

# =============================================================================
# MAIN APPLICATION LOGIC
# =============================================================================
if vms_file and payroll_file and contract_file:

    # File Preview
    with st.expander("📋 Preview Uploaded Files", expanded=False):
        preview_col1, preview_col2, preview_col3 = st.columns(3)
        with preview_col1:
            st.write("**VMS Export:**")
            preview_vms = pd.read_csv(vms_file)
            st.dataframe(preview_vms.head(5), use_container_width=True)
            vms_file.seek(0)  # Reset file pointer after preview
        with preview_col2:
            st.write("**Payroll Register:**")
            preview_payroll = pd.read_csv(payroll_file)
            st.dataframe(preview_payroll.head(5), use_container_width=True)
            payroll_file.seek(0)
        with preview_col3:
            st.write("**Contract Rates:**")
            preview_contract = pd.read_csv(contract_file)
            st.dataframe(preview_contract.head(5), use_container_width=True)
            contract_file.seek(0)

    # Run Audit Button
    if st.button("RUN AUDIT"):
        with st.spinner("Running Audit Logic..."):
            try:
                vms_df = pd.read_csv(vms_file)
                payroll_df = pd.read_csv(payroll_file)
                contract_df = pd.read_csv(contract_file)

                results = run_audit(vms_df, payroll_df, contract_df, billing_cutoff_days)

                if 'Financial_Leakage' in results.columns:
                    results = results.sort_values(by="Financial_Leakage", ascending=False)
                    results['Financial_Leakage'] = results['Financial_Leakage'].round(2)

                st.session_state['audit_results'] = results
                st.session_state['audit_ran'] = True
                st.session_state['total_records'] = len(payroll_df)
                st.session_state['demo_mode'] = False

                week_ending = None
                if 'Week_Ending' in results.columns and len(results) > 0:
                    week_ending = results['Week_Ending'].iloc[0]
                st.session_state['week_ending'] = week_ending

                save_audit_results(results, week_ending)

            except Exception as e:
                st.error(f"Error processing files: {e}")

# =============================================================================
# DISPLAY RESULTS (from either real audit or demo)
# =============================================================================
if st.session_state.get('audit_ran'):
    results = st.session_state['audit_results']
    total_records = st.session_state.get('total_records', 0)
    week_ending = st.session_state.get('week_ending', 'N/A')

    if st.session_state.get('demo_mode'):
        st.info("🎯 **Demo Mode** — Showing sample data. Upload your own CSVs to run a real audit.")

    discrepancies = len(results)
    leakage = results['Financial_Leakage'].sum() if len(results) > 0 else 0

    # ----- KPI CARDS -----
    st.markdown("---")
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("📊 Records Scanned", f"{total_records:,}")

    with col2:
        st.metric("⚠️ Discrepancies Found", discrepancies, delta_color="inverse")

    with col3:
        critical_count = 0
        if 'Urgency' in results.columns:
            critical_count = len(results[results['Urgency'] == '🔴 CRITICAL'])
        st.metric(
            "🔴 Critical Issues", critical_count,
            delta="Needs immediate action" if critical_count > 0 else "All clear",
            delta_color="inverse"
        )

    with col4:
        st.metric(
            "💰 Recoverable Revenue", f"${leakage:,.2f}",
            delta=f"~${leakage * 0.7:,.0f} if caught within 7 days",
            delta_color="normal"
        )

    st.caption(f"Week Ending: **{week_ending}** | Estimates based on uploaded data. For audit support only.")

    # ----- WEEK-OVER-WEEK COMPARISON -----
    trend_data = get_trend_data(12)
    if len(trend_data) >= 2:
        st.markdown("---")
        wow_col1, wow_col2, wow_col3 = st.columns(3)

        latest_week = trend_data.iloc[0]['Total_Leakage']
        previous_week = trend_data.iloc[1]['Total_Leakage']
        delta = latest_week - previous_week
        delta_pct = (delta / previous_week * 100) if previous_week > 0 else 0

        with wow_col1:
            st.metric(
                "📉 This Week vs Last Week",
                f"${latest_week:,.2f}",
                delta=f"${delta:+,.2f} ({delta_pct:+.1f}%)",
                delta_color="inverse"
            )
        with wow_col2:
            latest_errors = trend_data.iloc[0]['Error_Count']
            prev_errors = trend_data.iloc[1]['Error_Count']
            st.metric(
                "📊 Error Count Trend",
                int(latest_errors),
                delta=f"{int(latest_errors - prev_errors):+d} vs last week",
                delta_color="inverse"
            )
        with wow_col3:
            st.metric(
                "📅 Weeks Tracked",
                len(trend_data),
                delta="Building history",
                delta_color="off"
            )

    # ----- FILTER PANEL -----
    st.markdown("---")
    st.subheader("🔍 Filter Results")

    filter_col1, filter_col2 = st.columns(2)
    filtered_results = results.copy()

    with filter_col1:
        if 'Error_Type' in results.columns:
            error_types = st.multiselect(
                "Error Type",
                options=results['Error_Type'].unique().tolist(),
                default=results['Error_Type'].unique().tolist()
            )
            filtered_results = filtered_results[filtered_results['Error_Type'].isin(error_types)]

    with filter_col2:
        if 'Urgency' in results.columns:
            urgency_levels = st.multiselect(
                "Urgency Level",
                options=results['Urgency'].unique().tolist(),
                default=results['Urgency'].unique().tolist()
            )
            filtered_results = filtered_results[filtered_results['Urgency'].isin(urgency_levels)]


    # ----- DATA TABLE -----
    st.subheader("📋 Discrepancy Detail")

    # Highlight critical rows with light red background
    def highlight_critical(row):
        if 'Urgency' in row.index and row['Urgency'] == '🔴 CRITICAL':
            return ['background-color: #ffe6e6'] * len(row)
        return [''] * len(row)

    if not filtered_results.empty:
        styled_results = filtered_results.style.apply(highlight_critical, axis=1)
        st.dataframe(styled_results, use_container_width=True)
    else:
        st.info("No results match your filters.")

    # ----- ROOT CAUSE ANALYSIS -----
    st.markdown("---")
    st.subheader("🔬 Root Cause Analysis")

    root_cause = generate_root_cause_summary(results)
    if not root_cause.empty:
        root_cause['Financial_Leakage'] = root_cause['Financial_Leakage'].round(2)
        st.dataframe(root_cause, use_container_width=True)
    else:
        st.info("No root cause data available.")

    # ----- TREND CHART -----
    st.markdown("---")
    st.subheader("📈 Trend: Last 12 Weeks")

    if not trend_data.empty:
        chart_data = trend_data.set_index('Week_Ending')
        st.line_chart(chart_data['Total_Leakage'])
    else:
        st.info("Run audits across multiple weeks to see trend data.")

    # ----- EMAIL SUMMARY -----
    st.markdown("---")
    col_email1, col_email2 = st.columns([2, 1])

    with col_email1:
        st.subheader("📧 Email Summary")
        st.caption("Send this report to your team with one click.")

    with col_email2:
        st.write("")  # Spacer
        if st.button("📧 Generate Email Draft", type="primary"):
            st.session_state['show_email'] = True

    if st.session_state.get('show_email'):
        top_issues = ""
        for i, row in results.head(3).iterrows():
            idx = results.index.get_loc(i) + 1
            top_issues += f"  {idx}. {row['Employee_Name']}: {row['Error_Type']} - ${row['Financial_Leakage']:,.2f}\n"

        email_text = f"""Subject: Revenue Audit Results - Week of {week_ending}

Hi Team,

This week's audit found {discrepancies} discrepancies worth ${leakage:,.2f} in recoverable revenue.

CRITICAL ISSUES: {critical_count} (needs action within 7 days)
ESTIMATED RECOVERY: ~${leakage * 0.7:,.0f} if addressed this week

Top Issues:
{top_issues}
Full report attached.

--
EnviScale Revenue Assurance
"""
        st.code(email_text, language="text")
        st.success("✅ Email draft ready! Copy the text above and paste into Outlook/Gmail. Attach the Excel report below.")

    # ----- EXCEL EXPORT -----
    st.markdown("---")
    st.subheader("📥 Download Report")

    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine='xlsxwriter') as writer:
        # Sheet 1: Exception Detail
        results.to_excel(writer, index=False, sheet_name='Exception_Detail')
        workbook = writer.book
        ws_detail = writer.sheets['Exception_Detail']

        # Formats
        header_format = workbook.add_format({
            'bold': True, 'text_wrap': True, 'valign': 'top',
            'fg_color': '#D7E4BC', 'border': 1
        })
        money_format = workbook.add_format({
            'num_format': '$#,##0.00', 'font_color': '#9C0006', 'bg_color': '#FFC7CE'
        })
        wrap_format = workbook.add_format({'text_wrap': True, 'valign': 'top'})

        # Apply Header Format
        for col_num, value in enumerate(results.columns.values):
            ws_detail.write(0, col_num, value, header_format)

        ws_detail.set_column(0, len(results.columns) - 1, 20)

        if 'Financial_Leakage' in results.columns:
            leak_idx = results.columns.get_loc('Financial_Leakage')
            ws_detail.set_column(leak_idx, leak_idx, 25, money_format)

        if 'Action_Steps' in results.columns:
            action_idx = results.columns.get_loc('Action_Steps')
            ws_detail.set_column(action_idx, action_idx, 45, wrap_format)

        # Sheet 2: Root Cause Analysis
        if not root_cause.empty:
            root_cause.to_excel(writer, index=False, sheet_name='Root_Cause_Analysis')
            ws_rca = writer.sheets['Root_Cause_Analysis']

            for col_num, value in enumerate(root_cause.columns.values):
                ws_rca.write(0, col_num, value, header_format)

            ws_rca.set_column(0, len(root_cause.columns) - 1, 22)

            if 'Financial_Leakage' in root_cause.columns:
                rca_leak_idx = root_cause.columns.get_loc('Financial_Leakage')
                ws_rca.set_column(rca_leak_idx, rca_leak_idx, 25, money_format)

    st.download_button(
        label="📥 Download Executive Report (.xlsx)",
        data=buffer.getvalue(),
        file_name="Revenue_Assurance_Report.xlsx",
        mime="application/vnd.ms-excel"
    )

elif not st.session_state.get('audit_ran'):
    st.info("📂 Please upload all three CSV files in the sidebar to begin the audit — or click **Load Sample Data** for a demo.")
