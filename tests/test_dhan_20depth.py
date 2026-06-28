import json
import websocket
import time
from ingestion.load_dhan_env import load_dhan_config

CONFIG = load_dhan_config("/mnt/e/Trading/Config/dhan.env")

CLIENT_ID = CONFIG["DHAN_CLIENT_ID"]
ACCESS_TOKEN = CONFIG["DHAN_ACCESS_TOKEN"]

# RELIANCE NSE cash
SECURITY_ID = "2885"
EXCHANGE_SEGMENT = "NSE_EQ"

WS_URL = (
    f"wss://api-feed.dhan.co?version=2"
    f"&token={ACCESS_TOKEN}"
    f"&clientId={CLIENT_ID}"
    f"&authType=2"
)

packet_count = 0
start_time = time.time()


def parse_depth_packet(data):
    print(f"\n📦 Packet size: {len(data)} bytes")
    print("HEX preview:", data[:100].hex())


def on_open(ws):
    print("🟢 Connected to Dhan Full Market Depth WS")

    sub = {
        "RequestCode": 23,
        "InstrumentCount": 1,
        "InstrumentList": [
            {
                "ExchangeSegment": EXCHANGE_SEGMENT,
                "SecurityId": SECURITY_ID
            }
        ]
    }

    ws.send(json.dumps(sub))
    print("📡 Subscribed RELIANCE 20-depth")


def on_message(ws, message):
    global packet_count

    packet_count += 1
    elapsed = time.time() - start_time

    print(f"\n🔄 Packet #{packet_count} | elapsed={elapsed:.2f}s")

    if isinstance(message, bytes):
        parse_depth_packet(message)
    else:
        print("TEXT:", message)

    if packet_count % 20 == 0:
        rate = packet_count / elapsed
        print(f"\n⚡ Rate: {rate:.2f} packets/sec")


def on_error(ws, error):
    print("❌ ERROR:", error)


def on_close(ws, code, msg):
    print(f"🔴 CLOSED code={code} msg={msg}")


if __name__ == "__main__":
    websocket.enableTrace(False)

    ws = websocket.WebSocketApp(
        WS_URL,
        on_open=on_open,
        on_message=on_message,
        on_error=on_error,
        on_close=on_close,
    )

    ws.run_forever(
        ping_interval=20,
        ping_timeout=10
    )
