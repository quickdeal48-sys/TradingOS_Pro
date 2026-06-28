import asyncio
import json
import uuid
import requests
import websockets
import sys
from pathlib import Path

PROTO_DIR = Path("/mnt/d/Trading/scripts/intraday")
sys.path.append(str(PROTO_DIR))

import MarketDataFeed_pb2 as market_data_pb2

TOKEN_PATH = "/mnt/d/Trading/UpstoxToken/token.json"
WS_AUTH_URL = "https://api.upstox.com/v3/feed/market-data-feed/authorize"

KEYS = [
    "NSE_EQ|INE002A01018",   # RELIANCE
]


def load_token():
    with open(TOKEN_PATH, "r", encoding="utf-8") as f:
        return json.load(f)["access_token"]


def get_ws_url(token):
    r = requests.get(
        WS_AUTH_URL,
        headers={"Authorization": f"Bearer {token}"},
        timeout=20
    )
    r.raise_for_status()
    return r.json()["data"]["authorized_redirect_uri"]


def inspect_proto(raw):
    msg = market_data_pb2.FeedResponse()
    msg.ParseFromString(raw)

    print("\n" + "=" * 100)
    print("RAW BYTES:", len(raw))

    if not msg.feeds:
        print("NO FEEDS")
        return

    for key, feed in msg.feeds.items():
        print("KEY:", key)

        print("PROTO OBJECT:")
        print(feed)

        if hasattr(feed, "full_d30"):
            d = feed.full_d30

            print("\nFULL_D30 FOUND")

            print("BIDS COUNT:", len(d.bidAskQuote.bidQ))
            print("ASKS COUNT:", len(d.bidAskQuote.askQ))

            print("TOP BID PRICES:", list(d.bidAskQuote.bidP[:10]))
            print("TOP ASK PRICES:", list(d.bidAskQuote.askP[:10]))

        elif hasattr(feed, "fullFeed"):
            print("FULL FEED PRESENT")

        else:
            print("UNKNOWN FEED TYPE")


async def main():
    token = load_token()
    ws_url = get_ws_url(token)

    async with websockets.connect(
        ws_url,
        additional_headers=[("Authorization", f"Bearer {token}")],
        ping_interval=20,
        ping_timeout=20,
        max_size=None,
    ) as ws:

        print("✅ Connected")

        payload = {
            "guid": str(uuid.uuid4()),
            "method": "sub",
            "data": {
                "mode": "full_d30",
                "instrumentKeys": KEYS,
            },
        }

        await ws.send(json.dumps(payload).encode())
        print("📡 full_d30 subscribed")

        for _ in range(10):
            raw = await ws.recv()

            if isinstance(raw, str):
                print("TEXT:", raw)
                continue

            inspect_proto(raw)


asyncio.run(main())
