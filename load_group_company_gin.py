import pandas as pd
from sqlalchemy import create_engine

FILE = r"/mnt/e/ATUL+srn+book/Empirical List of Group Companies with GIN (Updated up to 30-Apr-2026).xlsx"

df = pd.read_excel(FILE)

# Clean column names
df.columns = [
    "sr_no",
    "company_name",
    "cin",
    "equity_isin",
    "group_name",
    "gin",
    "sector",
    "classification_type"
]

# Clean ISINs
df["equity_isin"] = df["equity_isin"].astype(str).str.strip()

engine = create_engine(
    "postgresql+psycopg2://postgres:YOUR_PASSWORD@127.0.0.1:5433/trading"
)

df.to_sql(
    "group_company_gin",
    engine,
    schema="research",
    if_exists="replace",
    index=False,
    method="multi"
)

print(f"Loaded {len(df)} rows into research.group_company_gin")
