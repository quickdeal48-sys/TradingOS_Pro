import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "nse_sentiment.csv"
OUTPUT_FILE = BASE_DIR / "event_scores.csv"

EVENT_SCORES = {
    "Acquisition": 4,
    "Merger": 4,
    "Press Release": 2,
    "Allotment of Securities": 2,
    "Order": 5,
    "Contract": 5,
    "Dividend": 3,
    "Bonus": 3,
    "Stock Split": 3,
    "Rights Issue": 1,
    "Takeover": 1,
    "Board Meeting": 0,
    "Trading Window": 0,
    "Newspaper Publication": 0,
    "Credit Rating Upgrade": 4,
    "Credit Rating Downgrade": -5,
    "Insolvency": -5,
    "Resignation": -2
}

def get_event_score(subject):

    subject = str(subject)

    for key, score in EVENT_SCORES.items():

        if key.lower() in subject.lower():
            return score

    return 0


def get_sentiment_adjustment(sentiment, confidence):

    sentiment = str(sentiment).lower()

    if sentiment == "positive":
        return confidence * 2

    if sentiment == "negative":
        return -confidence * 2

    return 0


def main():

    df = pd.read_csv(INPUT_FILE)

    df["event_score"] = df["event_subject"].apply(
        get_event_score
    )

    df["sentiment_adjustment"] = df.apply(
        lambda row: get_sentiment_adjustment(
            row["sentiment"],
            row["sentiment_score"]
        ),
        axis=1
    )

    df["final_score"] = (
        df["event_score"]
        + df["sentiment_adjustment"]
    )

    df = df.sort_values(
        "final_score",
        ascending=False
    )

    df.to_csv(
        OUTPUT_FILE,
        index=False
    )

    print("\nTop Events:\n")

    print(
        df[
            [
                "symbol",
                "event_subject",
                "sentiment",
                "event_score",
                "sentiment_adjustment",
                "final_score"
            ]
        ]
        .head(20)
        .to_string(index=False)
    )

    print(
        f"\nSaved: {OUTPUT_FILE}"
    )


if __name__ == "__main__":
    main()
