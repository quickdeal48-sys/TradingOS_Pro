import pandas as pd
from transformers import pipeline
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "mapped_nse_announcements.csv"
OUTPUT_FILE = BASE_DIR / "nse_sentiment.csv"

print("Loading FinBERT...")

pipe = pipeline(
    "text-classification",
    model="ProsusAI/finbert",
    device=0
)

df = pd.read_csv(INPUT_FILE)

texts = []

for _, row in df.iterrows():

    event_subject = str(row["event_subject"])
    details = str(row["details"])

    text = f"{event_subject}. {details}"

    texts.append(text[:4000])

print(f"Scoring {len(texts)} announcements...")

results = pipe(texts)

df["sentiment"] = [x["label"] for x in results]
df["sentiment_score"] = [x["score"] for x in results]

df.to_csv(
    OUTPUT_FILE,
    index=False
)

print("\nSummary:")

print(
    df["sentiment"]
    .value_counts()
)

print(
    f"\nSaved: {OUTPUT_FILE}"
)
