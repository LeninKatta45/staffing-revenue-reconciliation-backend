import pandas as pd
from datetime import datetime, timedelta


# =============================================================================
# SMART COLUMN MAPPER — Handles messy/misspelled CSV headers
# =============================================================================

EXPECTED_VMS_COLUMNS = {
    'Employee_Name': ['candidate', 'candidate_name', 'worker', 'employee', 'employee_name', 'name', 'worker_name'],
    'Regular_Hours': ['reg_hours', 'regular', 'regular_hours', 'hours', 'std_hours', 'standard_hours'],
    'OT_Hours': ['overtime', 'ot', 'ot_hours', 'overtime_hours'],
    'Bill_Rate': ['rate', 'bill_rate', 'billing_rate', 'hourly_rate', 'vms_rate'],
    'Week_Ending': ['week_ending', 'week_end', 'period_end', 'pay_period', 'we_date', 'period_ending'],
    'VMS_ID': ['vms_id', 'vmsid', 'vms_number', 'assignment_id', 'placement_id'],
}

EXPECTED_PAYROLL_COLUMNS = {
    'Employee_Name': ['candidate', 'candidate_name', 'worker', 'employee', 'employee_name', 'name', 'worker_name'],
    'Pay_Code': ['pay_code', 'paycode', 'earning_code', 'earnings_code', 'code', 'type'],
    'Hours_Paid': ['hours_paid', 'hours', 'total_hours', 'hrs', 'quantity'],
    'Check_Date': ['check_date', 'pay_date', 'payment_date', 'date'],
    'Emp_ID': ['emp_id', 'empid', 'employee_id', 'worker_id', 'payroll_id'],
}

EXPECTED_CONTRACT_COLUMNS = {
    'Employee_Name': ['candidate', 'candidate_name', 'worker', 'employee', 'employee_name', 'name', 'worker_name'],
    'Contract_Bill_Rate': ['contract_bill_rate', 'contract_rate', 'bill_rate', 'agreed_rate', 'rate'],
}


def smart_column_mapper(df, expected_columns):
    """
    Auto-detect column names even if they're misspelled or formatted differently.

    Args:
        df: Input DataFrame
        expected_columns: dict like {'Employee_Name': ['candidate_name', 'worker', 'employee']}

    Returns:
        DataFrame with standardized column names
    """
    mapping = {}
    mapped_standards = set()  # Track which standard names have been mapped

    for standard_name, aliases in expected_columns.items():
        if standard_name in mapped_standards:
            continue
        for col in df.columns:
            if col in mapping:
                continue  # Already mapped this column
            # Normalize: remove spaces, lowercase, strip
            normalized_col = col.strip().replace(' ', '_').replace('-', '_').lower()

            # Exact match on normalized form
            if normalized_col == standard_name.lower():
                mapping[col] = standard_name
                mapped_standards.add(standard_name)
                break

            # Alias match
            for alias in aliases:
                if alias.lower() == normalized_col or alias.lower() in normalized_col:
                    mapping[col] = standard_name
                    mapped_standards.add(standard_name)
                    break
            if standard_name in mapped_standards:
                break

    return df.rename(columns=mapping)


# =============================================================================
# URGENCY / DEADLINE CALCULATION
# =============================================================================

def calculate_urgency(week_ending_date, billing_cutoff_days=30):
    """
    Calculate days remaining until unbillable and urgency level.

    Args:
        week_ending_date: Date of the pay period end (string or datetime)
        billing_cutoff_days: Days after week end you can still bill (default 30)

    Returns:
        dict with 'Days_Until_Unbillable', 'Urgency', and 'Deadline'
    """
    try:
        if isinstance(week_ending_date, str):
            week_end = pd.to_datetime(week_ending_date)
        else:
            week_end = pd.Timestamp(week_ending_date)

        deadline = week_end + timedelta(days=billing_cutoff_days)
        today = datetime.now()
        days_left = (deadline - today).days

        if days_left < 7:
            urgency = "🔴 CRITICAL"
        elif days_left < 14:
            urgency = "🟡 WARNING"
        else:
            urgency = "🟢 REVIEW"

        return {
            'Days_Until_Unbillable': max(0, days_left),
            'Urgency': urgency,
            'Deadline': deadline.strftime('%m/%d/%y')
        }
    except Exception:
        return {
            'Days_Until_Unbillable': 0,
            'Urgency': '🔴 CRITICAL',
            'Deadline': 'UNKNOWN'
        }


# =============================================================================
# REMEDY INSTRUCTIONS — Tells controllers exactly what to do
# =============================================================================

REMEDY_INSTRUCTIONS = {
    'Ghost Shift': [
        "1. Contact branch manager to verify hours worked",
        "2. Submit corrected timesheet in VMS system for this worker",
        "3. Add to this week's invoice before billing deadline"
    ],
    'Unbilled OT': [
        "1. Correct timesheet in VMS to include OT hours",
        "2. Update invoice with OT premium (1.5x rate)",
        "3. Notify client of billing adjustment"
    ],
    'Rate Leakage': [
        "1. Update VMS bill rate to match contract rate",
        "2. Submit rate correction for affected period",
        "3. Verify contract rate is current in system"
    ]
}


def add_remedies(df):
    """Add 'Action_Steps' column with fix instructions based on Error_Type."""
    df = df.copy()
    df['Action_Steps'] = df['Error_Type'].map(
        lambda x: '\n'.join(REMEDY_INSTRUCTIONS.get(x, ['Review manually']))
    )
    return df


# =============================================================================
# ROOT CAUSE SUMMARY — Aggregated pattern analysis
# =============================================================================

def generate_root_cause_summary(errors_df):
    """
    Generate aggregated root cause analysis.
    Returns a DataFrame with patterns grouped by error type (and branch if available).
    """
    if errors_df.empty:
        return pd.DataFrame(columns=['Category', 'Subcategory', 'Count', 'Financial_Leakage'])

    summary_parts = []

    # By Error Type
    by_type = errors_df.groupby('Error_Type').agg(
        Financial_Leakage=('Financial_Leakage', 'sum'),
        Count=('Employee_Name', 'count')
    ).reset_index()
    by_type['Category'] = 'Error Type'
    by_type = by_type.rename(columns={'Error_Type': 'Subcategory'})
    summary_parts.append(by_type)

    # By Branch (if available)
    if 'Branch' in errors_df.columns:
        by_branch = errors_df.groupby('Branch').agg(
            Financial_Leakage=('Financial_Leakage', 'sum'),
            Count=('Employee_Name', 'count')
        ).reset_index()
        by_branch['Category'] = 'Branch'
        by_branch = by_branch.rename(columns={'Branch': 'Subcategory'})
        summary_parts.append(by_branch)

    # By Urgency (if available)
    if 'Urgency' in errors_df.columns:
        by_urgency = errors_df.groupby('Urgency').agg(
            Financial_Leakage=('Financial_Leakage', 'sum'),
            Count=('Employee_Name', 'count')
        ).reset_index()
        by_urgency['Category'] = 'Urgency Level'
        by_urgency = by_urgency.rename(columns={'Urgency': 'Subcategory'})
        summary_parts.append(by_urgency)

    result = pd.concat(summary_parts, ignore_index=True)
    result = result.sort_values('Financial_Leakage', ascending=False)

    return result[['Category', 'Subcategory', 'Count', 'Financial_Leakage']]


# =============================================================================
# NORMALIZATION & PREPROCESSING
# =============================================================================

def normalize_data(df, column_name):
    """Normalizes the specified column by stripping whitespace and converting to uppercase."""
    target_col = 'Employee_Name'

    # Simple mapping for common variations (kept as safety net alongside smart_column_mapper)
    col_mapping = {
        'Candidate_Name': 'Employee_Name',
        'Candidate Name': 'Employee_Name',
        'Employee Name': 'Employee_Name'
    }
    df = df.rename(columns=col_mapping)

    if target_col in df.columns:
        df[target_col] = df[target_col].astype(str).str.strip().str.upper()
    return df


def preprocess_payroll(df):
    """
    Pivots the transactional Payroll data to a flat format.
    Input: Employee_Name, Pay_Code (REG/OT), Hours_Paid
    Output: Employee_Name, Hours_Payroll (REG), OT_Hours_Payroll (OT)
    """
    df = normalize_data(df, 'Employee_Name')

    pivot_df = df.pivot_table(
        index='Employee_Name',
        columns='Pay_Code',
        values='Hours_Paid',
        aggfunc='sum'
    ).fillna(0).reset_index()

    if 'REG' not in pivot_df.columns:
        pivot_df['REG'] = 0
    if 'OT' not in pivot_df.columns:
        pivot_df['OT'] = 0

    pivot_df = pivot_df.rename(columns={'REG': 'Hours_Payroll', 'OT': 'OT_Hours_Payroll'})
    return pivot_df


# =============================================================================
# MAIN AUDIT ENGINE
# =============================================================================

def run_audit(vms_df, payroll_df, contract_df, billing_cutoff_days=30):
    """
    Runs the full audit logic on the provided DataFrames.

    Args:
        vms_df: VMS Export DataFrame
        payroll_df: Payroll Register DataFrame
        contract_df: Master Contract Rates DataFrame
        billing_cutoff_days: Days after week end you can still bill (default 30)

    Returns:
        DataFrame with enriched error rows including Urgency, Deadline, and Action_Steps
    """

    # 0. SMART COLUMN MAPPING — Handle messy headers
    vms_df = smart_column_mapper(vms_df, EXPECTED_VMS_COLUMNS)
    payroll_df = smart_column_mapper(payroll_df, EXPECTED_PAYROLL_COLUMNS)
    contract_df = smart_column_mapper(contract_df, EXPECTED_CONTRACT_COLUMNS)

    # Extract Week_Ending from VMS (before renaming)
    # Use mode() to handle multi-week exports — picks the most common week
    week_ending_value = None
    if 'Week_Ending' in vms_df.columns and len(vms_df) > 0:
        week_ending_value = vms_df['Week_Ending'].mode()[0]

    # 1. PRE-PROCESSING & NORMALIZATION

    # Payroll: Handle Pivot
    if 'Pay_Code' in payroll_df.columns:
        p_df = preprocess_payroll(payroll_df)
    else:
        p_df = normalize_data(payroll_df, 'Employee_Name')
        p_df = p_df.rename(columns={'Hours': 'Hours_Payroll', 'OT_Hours': 'OT_Hours_Payroll'})

    # VMS: Normalize and Rename
    vms_df = normalize_data(vms_df, 'Employee_Name')
    v_df = vms_df.rename(columns={
        'Regular_Hours': 'Hours_VMS',
        'OT_Hours': 'OT_Hours_VMS',
        'Bill_Rate': 'Bill_Rate_VMS'
    })

    # Contract: Normalize and Rename
    contract_df = normalize_data(contract_df, 'Employee_Name')
    c_df = contract_df.rename(columns={
        'Contract_Bill_Rate': 'Bill_Rate_Contract',
        'Bill_Rate': 'Bill_Rate_Contract'
    })

    # 2. GHOST SHIFT Check
    ghost_base = pd.merge(p_df, c_df, on='Employee_Name', how='left')
    ghost_merge = pd.merge(ghost_base, v_df, on='Employee_Name', how='left')

    ghost_rows = ghost_merge[ghost_merge['Hours_VMS'].isnull()].copy()

    ghost_rows['Error_Type'] = 'Ghost Shift'
    ghost_rows['Affected_Hours'] = ghost_rows['Hours_Payroll']
    ghost_rows['Financial_Leakage'] = (
        ghost_rows['Hours_Payroll'] *
        ghost_rows['Bill_Rate_Contract'].fillna(ghost_rows.get('Bill_Rate_VMS', 0)).fillna(0)
    )

    final_ghost = ghost_rows[['Employee_Name', 'Error_Type', 'Affected_Hours', 'Financial_Leakage']]

    # 3. UNBILLED OT Check
    ot_check = ghost_merge[ghost_merge['Hours_VMS'].notnull()].copy()

    ot_check['OT_Hours_Payroll'] = pd.to_numeric(ot_check['OT_Hours_Payroll'], errors='coerce').fillna(0)
    ot_check['OT_Hours_VMS'] = pd.to_numeric(ot_check['OT_Hours_VMS'], errors='coerce').fillna(0)
    ot_check['Bill_Rate_VMS'] = pd.to_numeric(ot_check['Bill_Rate_VMS'], errors='coerce').fillna(0)

    ot_errors = ot_check[
        (ot_check['OT_Hours_Payroll'] > 0) &
        (ot_check['OT_Hours_VMS'] == 0)
    ].copy()

    ot_errors['Error_Type'] = 'Unbilled OT'
    ot_errors['Affected_Hours'] = ot_errors['OT_Hours_Payroll']
    ot_errors['Financial_Leakage'] = ot_errors['OT_Hours_Payroll'] * (ot_errors['Bill_Rate_VMS'] * 0.5)

    final_ot = ot_errors[['Employee_Name', 'Error_Type', 'Affected_Hours', 'Financial_Leakage']]

    # 4. RATE LEAKAGE Check
    rate_check = pd.merge(v_df, c_df, on='Employee_Name', how='inner')

    rate_check['Bill_Rate_VMS'] = pd.to_numeric(rate_check['Bill_Rate_VMS'], errors='coerce').fillna(0)
    rate_check['Bill_Rate_Contract'] = pd.to_numeric(rate_check['Bill_Rate_Contract'], errors='coerce').fillna(0)
    rate_check['Hours_VMS'] = pd.to_numeric(rate_check['Hours_VMS'], errors='coerce').fillna(0)

    rate_errors = rate_check[rate_check['Bill_Rate_VMS'] < rate_check['Bill_Rate_Contract']].copy()

    rate_errors['Error_Type'] = 'Rate Leakage'
    rate_errors['Affected_Hours'] = rate_errors['Hours_VMS']
    rate_errors['Financial_Leakage'] = (
        (rate_errors['Bill_Rate_Contract'] - rate_errors['Bill_Rate_VMS']) * rate_errors['Hours_VMS']
    )

    final_rate = rate_errors[['Employee_Name', 'Error_Type', 'Affected_Hours', 'Financial_Leakage']]

    # 5. COMBINE ALL ERRORS
    all_errors = pd.concat([final_ghost, final_ot, final_rate], ignore_index=True)

    # Early return for clean audits (no errors found)
    if all_errors.empty:
        return pd.DataFrame(columns=[
            'Urgency', 'Employee_Name', 'Error_Type', 'Affected_Hours',
            'Financial_Leakage', 'Week_Ending', 'Days_Until_Unbillable',
            'Deadline', 'Action_Steps'
        ])

    # Enforce numeric and clip negatives
    all_errors['Financial_Leakage'] = pd.to_numeric(all_errors['Financial_Leakage'], errors='coerce').fillna(0)
    all_errors['Financial_Leakage'] = all_errors['Financial_Leakage'].clip(lower=0)
    all_errors = all_errors.drop_duplicates()

    # 6. ENRICH WITH WEEK_ENDING, URGENCY, AND REMEDIES
    if week_ending_value is not None and len(all_errors) > 0:
        all_errors['Week_Ending'] = week_ending_value
        urgency_data = all_errors['Week_Ending'].apply(
            lambda x: calculate_urgency(x, billing_cutoff_days)
        )
        urgency_df = pd.DataFrame(urgency_data.tolist(), index=all_errors.index)
        all_errors = pd.concat([all_errors, urgency_df], axis=1)
    elif len(all_errors) > 0:
        all_errors['Week_Ending'] = 'N/A'
        all_errors['Days_Until_Unbillable'] = 0
        all_errors['Urgency'] = '🔴 CRITICAL'
        all_errors['Deadline'] = 'UNKNOWN'

    # Add remedy instructions
    if len(all_errors) > 0:
        all_errors = add_remedies(all_errors)

        # Reorder columns for clarity
        desired_order = [
            'Urgency', 'Employee_Name', 'Error_Type', 'Affected_Hours',
            'Financial_Leakage', 'Week_Ending', 'Days_Until_Unbillable',
            'Deadline', 'Action_Steps'
        ]
        existing_cols = [c for c in desired_order if c in all_errors.columns]
        all_errors = all_errors[existing_cols]

    return all_errors
