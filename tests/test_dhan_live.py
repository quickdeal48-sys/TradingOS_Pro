import json
import websocket
from ingestion.load_dhan_env import load_dhan_config

CONFIG = load_dhan_config("/mnt/e/Trading/Config/dhan.env")

CLIENT_ID = CONFIG["DHAN_CLIENT_ID"]
ACCESS_TOKEN = CONFIG["DHAN_ACCESS_TOKEN"]

WS_URL = (
    f"wss://api-feed.dhan.co?version=2"
    f"&token={ACCESS_TOKEN}"
    f"&clientId={CLIENT_ID}"
    f"&authType=2"
)

def on_open(ws):
    print("🟢 Connected")

    sub = {
        "RequestCode": 15,
        "InstrumentCount": 1,
        "InstrumentList": [
            {
                "ExchangeSegment": "NSE_EQ",
                "SecurityId": "2885"
            }
        ]
    }

    ws.send(json.dumps(sub))
    print("📡 RELIANCE live subscribed")

def on_message(ws, msg):
    print("MESSAGE:", type(msg), len(msg) if isinstance(msg, bytes) else msg)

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
