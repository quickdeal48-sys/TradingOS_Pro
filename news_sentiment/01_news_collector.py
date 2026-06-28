import feedparser
import pandas as pd
from datetime import datetime

FEEDS = {
    "ET_MARKETS":
    "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms"
}

rows = []

for source, url in FEEDS.items():
    print(f"Fetching {source}...")

    feed = feedparser.parse(url)

    for item in feed.entries:
        rows.append({
            "source": source,
            "headline": item.title,
            "url": item.link,
            "published": item.get("published", ""),
            "fetched_at": datetime.now()
        })

df = pd.DataFrame(rows)

print(f"\nCollected {len(df)} headlines")

print(df.head())

df.to_csv(
    "et_headlines.csv",
    index=False
)

print("\nSaved et_headlines.csv")
