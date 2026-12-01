"""
Load the raw Telco Customer Churn CSV into a SQLite database.

Usage (from the project root):
    python src/load_to_sqlite.py

Creates: data/telco.db with one table, `customers`.
"""

from pathlib import Path
import re
import sqlite3

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_CSV = PROJECT_ROOT / "data" / "raw" / "WA_Fn-UseC_-Telco-Customer-Churn.csv"
DB_PATH = PROJECT_ROOT / "data" / "telco.db"


def to_snake_case(name: str) -> str:
    """customerID -> customer_id, MonthlyCharges -> monthly_charges"""
    name = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name)
    return name.lower()


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [to_snake_case(c) for c in df.columns]

    # total_charges is stored as text and is blank for brand-new customers
    # (tenure = 0). Convert to numbers; blanks become 0 because they have not
    # been billed yet.
    df["total_charges"] = pd.to_numeric(df["total_charges"], errors="coerce")
    n_blank = df["total_charges"].isna().sum()
    df["total_charges"] = df["total_charges"].fillna(0.0)

    # A 0/1 target column is easier to aggregate in SQL (AVG = churn rate).
    df["churn_flag"] = (df["churn"] == "Yes").astype(int)

    print(f"Fixed {n_blank} blank total_charges values (customers with tenure 0)")
    return df


def main() -> None:
    if not RAW_CSV.exists():
        raise FileNotFoundError(f"CSV not found: {RAW_CSV}")

    df = clean(pd.read_csv(RAW_CSV))

    with sqlite3.connect(DB_PATH) as conn:
        df.to_sql("customers", conn, if_exists="replace", index=False)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_contract ON customers(contract)")

        rows = conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
        churn_rate = conn.execute("SELECT AVG(churn_flag) FROM customers").fetchone()[0]

    print(f"Loaded {rows:,} customers into {DB_PATH.relative_to(PROJECT_ROOT)}")
    print(f"Overall churn rate: {churn_rate:.1%}")


if __name__ == "__main__":
    main()
