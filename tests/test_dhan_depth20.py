import json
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

def on_open(ws):
    print("🟢 Connected Dhan 20 DEPTH")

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

    print("📡 Sending:", payload)
    ws.send(json.dumps(payload))

def on_message(ws, msg):
    if isinstance(msg, bytes):
        print(f"DEPTH PACKET: {len(msg)} bytes")
        print(msg[:120].hex())
    else:
        print("TEXT:", msg)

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
