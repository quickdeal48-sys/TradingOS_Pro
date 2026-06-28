import asyncio, json, uuid, requests, websockets, sys
from pathlib import Path
from google.protobuf.json_format import MessageToDict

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
    print("AUTH STATUS:", r.status_code)
    print("AUTH TEXT:", r.text[:300])
    r.raise_for_status()
    return r.json()["data"]["authorized_redirect_uri"]

def decode(raw):
    msg = market_data_pb2.FeedResponse()
    msg.ParseFromString(raw)
    return MessageToDict(msg, preserving_proto_field_name=True)

async def main():
    token = load_token()
    ws_url = get_ws_url(token)

    async with websockets.connect(
        ws_url,
        additional_headers=[("Authorization", f"Bearer {token}")],
        ping_interval=20,
        ping_timeout=20,
        max_size=None,
        max_queue=None,
    ) as ws:

        print("✅ Connected Upstox WS")

        payload = {
            "guid": str(uuid.uuid4()),
            "method": "sub",
            "data": {
                "mode": "full_d30",
                "instrumentKeys": KEYS,
            },
        }

        await ws.send(json.dumps(payload).encode("utf-8"))
        print("📡 Sent full_d30 subscription:", payload)

        for i in range(20):
            raw = await asyncio.wait_for(ws.recv(), timeout=10)

            if isinstance(raw, str):
                print("TEXT:", raw)
                continue

            msg = decode(raw)
            print("\n" + "=" * 80)
            print("MESSAGE", i + 1)
            print(json.dumps(msg, indent=2)[:5000])

asyncio.run(main())
