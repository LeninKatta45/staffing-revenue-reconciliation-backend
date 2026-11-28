import pandas as pd
from logic_engine import run_audit

def test():
    vms = pd.read_csv('data/VMS_Export.csv')
    payroll = pd.read_csv('data/Payroll_Dump.csv')
    contract = pd.read_csv('data/Contract_Rates.csv')
    
    # print("VMS Data:\n", vms)
    # print("\nPayroll Data:\n", payroll)
    # print("\nContract Data:\n", contract)
    
    results = run_audit(vms, payroll, contract)
    print("\nAudit Results:\n", results)

if __name__ == "__main__":
    test()
