# EnviScale — Revenue Assurance Dashboard

Automated VMS/Payroll reconciliation for staffing firms.  
Flags ghost shifts, unbilled overtime, and rate leakage — with urgency tracking, fix instructions, and root cause analysis.

## Installation

```bash
cd staffing-revenue-assurance
pip install -r requirements.txt
streamlit run app.py
```

## Quick Start (Demo Mode)

1. Run the app
2. Click **📊 Load Sample Data (Demo)** in the sidebar
3. Explore the dashboard — 3 error types will populate with realistic data

## Usage (Real Data)

1. Upload your **VMS Export** (CSV)
2. Upload your **Payroll Register** (CSV)
3. Upload your **Contract Rates** (CSV)
4. Adjust the **Billing Cutoff Window** if needed
5. Click **🚀 RUN AUDIT**
6. Download the Excel report

## CSV Format Requirements

### VMS Export
| Column | Required | Aliases Accepted |
|--------|----------|------------------|
| Employee_Name | ✅ | Candidate_Name, Worker, Name |
| Regular_Hours | ✅ | Reg_Hours, Hours, Std_Hours |
| OT_Hours | ✅ | Overtime, OT |
| Bill_Rate | ✅ | Rate, Billing_Rate |
| Week_Ending | ✅ | Week_End, Period_End, Pay_Period |

### Payroll Register
| Column | Required | Aliases Accepted |
|--------|----------|------------------|
| Employee_Name | ✅ | Candidate_Name, Worker, Name |
| Pay_Code | ✅ | Earning_Code, Code, Type |
| Hours_Paid | ✅ | Hours, Total_Hours, Qty |

### Contract Rates
| Column | Required | Aliases Accepted |
|--------|----------|------------------|
| Employee_Name | ✅ | Candidate_Name, Worker, Name |
| Contract_Bill_Rate | ✅ | Bill_Rate, Agreed_Rate, Rate |

> **Note:** Column names are flexible — the smart mapper handles variations in spacing, casing, and naming.

## What Gets Detected

| Error Type | Description | How Leakage Is Calculated |
|------------|-------------|---------------------------|
| **Ghost Shift** | Employee in Payroll but missing from VMS | Hours × Contract Bill Rate |
| **Unbilled OT** | OT paid in Payroll but billed as Regular in VMS | OT Hours × (Bill Rate × 0.5) |
| **Rate Leakage** | VMS Bill Rate lower than Contract Rate | (Contract − VMS) × Hours |

## Output

### Dashboard
- 4 KPI cards (Records Scanned, Discrepancies, Critical Issues, Recoverable Revenue)
- Urgency/Error Type filters
- Root Cause Analysis table
- 12-week trend chart (builds over time)
- Week-over-week comparison
- Email draft generator

### Excel Report (2 sheets)
- **Exception_Detail** — Full error list with urgency, deadlines, and action steps
- **Root_Cause_Analysis** — Aggregated patterns by error type, urgency, and branch

## File Structure

```
staffing-revenue-assurance/
├── app.py               # Streamlit dashboard
├── logic_engine.py      # Audit engine (smart mapper, urgency, remedies)
├── database.py          # SQLite trend tracking
├── requirements.txt     # Python dependencies
├── verify_logic.py      # Test script
├── data/                # Sample CSV files
│   ├── VMS_Export.csv
│   ├── Payroll_Dump.csv
│   └── Contract_Rates.csv
└── README.md            # This file
```

## Support

Built by EnviScale. For questions or onboarding, contact your account representative.
