import sqlite3
import pandas as pd
from datetime import datetime
import os


# Database file is stored alongside the app
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'audit_history.db')


def _get_connection():
    """Get a SQLite connection, creating the table if needed."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS audit_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            Employee_Name TEXT,
            Error_Type TEXT,
            Affected_Hours REAL,
            Financial_Leakage REAL,
            Week_Ending TEXT,
            Urgency TEXT,
            Days_Until_Unbillable INTEGER,
            Deadline TEXT,
            Action_Steps TEXT,
            Audit_Date TEXT,
            UNIQUE(Employee_Name, Error_Type, Week_Ending)
        )
    """)
    conn.commit()
    return conn


def save_audit_results(results_df, week_ending=None):
    """
    Save audit results to local SQLite database for history tracking.
    
    Args:
        results_df: DataFrame of audit results
        week_ending: Week ending date string (fallback if not in DataFrame)
    """
    if results_df.empty:
        return

    conn = _get_connection()
    try:
        save_df = results_df.copy()
        save_df['Audit_Date'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        if 'Week_Ending' not in save_df.columns and week_ending:
            save_df['Week_Ending'] = week_ending

        # Only save columns that exist in the table
        valid_columns = [
            'Employee_Name', 'Error_Type', 'Affected_Hours', 'Financial_Leakage',
            'Week_Ending', 'Urgency', 'Days_Until_Unbillable', 'Deadline',
            'Action_Steps', 'Audit_Date'
        ]
        cols_to_save = [c for c in valid_columns if c in save_df.columns]
        # Use INSERT OR REPLACE to handle re-runs for the same week
        for _, row in save_df[cols_to_save].iterrows():
            placeholders = ', '.join(['?'] * len(cols_to_save))
            columns = ', '.join(cols_to_save)
            conn.execute(
                f"INSERT OR REPLACE INTO audit_results ({columns}) VALUES ({placeholders})",
                tuple(row[cols_to_save].values)
            )
        conn.commit()
    finally:
        conn.close()


def get_trend_data(last_n_weeks=12):
    """
    Retrieve historical audit data for trend chart.
    
    Args:
        last_n_weeks: Number of weeks to look back
    
    Returns:
        DataFrame with Week_Ending, Total_Leakage, Error_Count
    """
    conn = _get_connection()
    try:
        query = """
        SELECT 
            Week_Ending,
            SUM(Financial_Leakage) as Total_Leakage,
            COUNT(*) as Error_Count
        FROM audit_results
        WHERE Week_Ending IS NOT NULL AND Week_Ending != 'N/A'
        GROUP BY Week_Ending
        ORDER BY Week_Ending DESC
        LIMIT ?
        """
        df = pd.read_sql_query(query, conn, params=(last_n_weeks,))
    finally:
        conn.close()

    return df
