import json
import struct
import websocket
from ingestion.load_dhan_env import load_dhan_config

CONFIG = load_dhan_config("/mnt/e/Trading/Config/dhan.env")

CLIENT_ID = CONFIG["DHAN_CLIENT_ID"]
ACCESS_TOKEN = CONFIG["DHAN_ACCESS_TOKEN"]

WS_URL = (
    f"wss://depth-api-feed.dhan.co/twentydepth"
    f"?token={ACCESS_TOKEN}"
    f"&clientId={CLIENT_ID}"
    f"&authType=2"
)

PACKET_SIZE = 332
HEADER_SIZE = 12
LEVEL_SIZE = 16


def decode_packet(packet):
    feed_code = packet[2]
    security_id = struct.unpack("<I", packet[4:8])[0]

    side = "BID" if feed_code == 41 else "ASK" if feed_code == 51 else f"UNKNOWN({feed_code})"

    print("\n" + "=" * 80)
    print(f"{side} | SECURITY={security_id}")
    print("=" * 80)

    offset = HEADER_SIZE

    for level in range(20):
        chunk = packet[offset:offset + LEVEL_SIZE]

        price = struct.unpack("<d", chunk[0:8])[0]
        qty = struct.unpack("<I", chunk[8:12])[0]
        orders = struct.unpack("<I", chunk[12:16])[0]

        print(
            f"L{level+1:02d} "
            f"Price={price:10.2f} "
            f"Qty={qty:10} "
            f"Orders={orders:6}"
        )

        offset += LEVEL_SIZE


def on_open(ws):
    print("🟢 Connected")

    payload = {
        "RequestCode": 23,
        "InstrumentCount": 1,
        "InstrumentList": [
            {
                "ExchangeSegment": "NSE_EQ",
                "SecurityId": "2885"
            }
        ]
    }

    ws.send(json.dumps(payload))
    print("📡 RELIANCE 20-depth subscribed")


def on_message(ws, msg):
    if not isinstance(msg, bytes):
        print("TEXT:", msg)
        return

    total = len(msg)
    print(f"\n📦 FRAME SIZE = {total}")

    count = total // PACKET_SIZE

    for i in range(count):
        start = i * PACKET_SIZE
        end = start + PACKET_SIZE
        decode_packet(msg[start:end])


def on_error(ws, err):
    print("❌ ERROR:", err)


def on_close(ws, code, msg):
    print("🔴 CLOSED:", code, msg)


ws = websocket.WebSocketApp(
    WS_URL,
    on_open=on_open,
    on_message=on_message,
    on_error=on_error,
    on_close=on_close
)

ws.run_forever(ping_interval=20)
