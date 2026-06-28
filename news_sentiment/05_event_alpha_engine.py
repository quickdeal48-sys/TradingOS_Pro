import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "event_scores.csv"
OUTPUT_FILE = BASE_DIR / "event_alpha_ranked.csv"

def price_score(pct_change):
    if pct_change >= 5:
        return 3
    elif pct_change >= 2:
        return 2
    elif pct_change > 0:
        return 1
    elif pct_change <= -5:
        return -3
    elif pct_change <= -2:
        return -2
    elif pct_change < 0:
        return -1
    return 0

def volume_score(vol_ratio):
    if vol_ratio >= 5:
        return 3
    elif vol_ratio >= 3:
        return 2
    elif vol_ratio >= 1.5:
        return 1
    return 0

def main():

    df = pd.read_csv(INPUT_FILE)

    # Placeholder values for now
    # Replace with DB/Upstox values later

    df["pct_change"] = 0.0
    df["volume_ratio"] = 1.0

    df["price_strength"] = df["pct_change"].apply(
        price_score
    )

    df["volume_strength"] = df["volume_ratio"].apply(
        volume_score
    )

    df["event_alpha"] = (
        df["final_score"]
        + df["price_strength"]
        + df["volume_strength"]
    )

    df = df.sort_values(
        "event_alpha",
        ascending=False
    )

    df.to_csv(
        OUTPUT_FILE,
        index=False
    )

    print("\nTop Event Alpha Candidates\n")

    cols = [
        "symbol",
        "event_subject",
        "final_score",
        "price_strength",
        "volume_strength",
        "event_alpha"
    ]

    print(
        df[cols]
        .head(20)
        .to_string(index=False)
    )

    print(
        f"\nSaved: {OUTPUT_FILE}"
    )

if __name__ == "__main__":
    main()
