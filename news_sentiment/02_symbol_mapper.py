import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "nse_announcements.csv"
OUTPUT_FILE = BASE_DIR / "mapped_nse_announcements.csv"

def clean_text(x):
    if pd.isna(x):
        return ""
    return str(x).strip()

def main():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Missing file: {INPUT_FILE}")

    df = pd.read_csv(INPUT_FILE)

    required_cols = ["symbol", "sm_name", "smIndustry", "desc", "attchmntText", "an_dt", "attchmntFile"]

    for col in required_cols:
        if col not in df.columns:
            df[col] = ""

    df["symbol"] = df["symbol"].apply(clean_text).str.upper()
    df["company_name"] = df["sm_name"].apply(clean_text)
    df["industry"] = df["smIndustry"].apply(clean_text)
    df["event_subject"] = df["desc"].apply(clean_text)
    df["details"] = df["attchmntText"].apply(clean_text)
    df["announcement_time"] = df["an_dt"].apply(clean_text)
    df["attachment_url"] = df["attchmntFile"].apply(clean_text)

    df["headline"] = (
        df["symbol"]
        + " | "
        + df["company_name"]
        + " | "
        + df["event_subject"]
    )

    df["is_mapped"] = df["symbol"].ne("")

    final_cols = [
        "symbol",
        "company_name",
        "industry",
        "event_subject",
        "headline",
        "details",
        "announcement_time",
        "attachment_url",
        "is_mapped",
    ]

    out = df[final_cols].copy()

    out.to_csv(OUTPUT_FILE, index=False)

    print(f"Input rows: {len(df)}")
    print(f"Mapped rows: {out['is_mapped'].sum()}")
    print(f"Saved: {OUTPUT_FILE}")

    print("\nSample:")
    print(out.head(10).to_string(index=False))

if __name__ == "__main__":
    main()
