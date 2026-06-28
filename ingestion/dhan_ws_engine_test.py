import json
import time
import websocket
import pandas as pd
from urllib.parse import quote_plus
from ingestion.load_dhan_env import load_dhan_config

CONFIG_PATH = "/mnt/e/Trading/Config/dhan.env"
DATA_FILE = "/mnt/e/Trading/Config/dhan_nse_equity_master.csv"

CHUNK_SIZE = 100
SLEEP_BETWEEN = 1.0

# =========================
# LOAD CONFIG
# =========================
config = load_dhan_config(CONFIG_PATH)
CLIENT_ID = config.get("DHAN_CLIENT_ID")
TOKEN = config.get("DHAN_ACCESS_TOKEN")

def build_ws_url():
    return (
        "wss://api-feed.dhan.co"
        f"?version=2&token={quote_plus(TOKEN)}"
        f"&clientId={quote_plus(CLIENT_ID)}&authType=2"
    )

# =========================
# CLEAN INSTRUMENTS
# =========================
def load_instruments():
    df = pd.read_csv(DATA_FILE)

    # Basic cleaning
    df = df[df["security_id"].notna()]
    df["security_id"] = df["security_id"].astype(float).astype(int)

    df = df[df["security_id"] > 0]
    df = df.drop_duplicates(subset=["security_id"])

    instruments = df["security_id"].astype(str).tolist()

    print(f"📊 CLEAN INSTRUMENTS: {len(instruments)}")

    return instruments

instrument_keys = load_instruments()

# Chunking
chunks = [
    instrument_keys[i:i + CHUNK_SIZE]
    for i in range(0, len(instrument_keys), CHUNK_SIZE)
]

print(f"📦 TOTAL CHUNKS: {len(chunks)}")

bad_ids = []

# =========================
# WS HANDLERS
# =========================
def on_open(ws):
    print("🟢 WS CONNECTED (SAFE MODE)")

    for i, chunk in enumerate(chunks, 1):

        print(f"\n📤 CHUNK {i}/{len(chunks)}")

        try:
            msg = {
                "RequestCode": 17,
                "InstrumentCount": len(chunk),
                "InstrumentList": [
                    {"ExchangeSegment": "NSE_EQ", "SecurityId": k}
                    for k in chunk
                ],
            }

            ws.send(json.dumps(msg))
            print(f"✔ Sent {len(chunk)} instruments")

            time.sleep(SLEEP_BETWEEN)

        except Exception as e:
            print(f"❌ CHUNK FAILED: {i}")
            print(f"🔍 Investigating chunk...")

            # 🔥 FALLBACK: test individually
            for sid in chunk:
                try:
                    single_msg = {
                        "RequestCode": 17,
                        "InstrumentCount": 1,
                        "InstrumentList": [
                            {"ExchangeSegment": "NSE_EQ", "SecurityId": sid}
                        ],
                    }

                    ws.send(json.dumps(single_msg))
                    time.sleep(0.2)

                except:
                    print(f"🚨 BAD ID DETECTED: {sid}")
                    bad_ids.append(sid)

            print(f"⚠️ Skipping bad chunk {i}")
            continue

    print("\n✅ ALL CHUNKS PROCESSED")
    print(f"🚨 BAD IDS: {bad_ids}")

def on_error(ws, error):
    print("❌ WS ERROR:", error)

def on_close(ws, close_status_code, close_msg):
    print("🔴 WS CLOSED")

def on_message(ws, message):
    pass  # No processing for test

# =========================
# RUN
# =========================
def run():
    ws = websocket.WebSocketApp(
        build_ws_url(),
        on_open=on_open,
        on_error=on_error,
        on_close=on_close,
        on_message=on_message
    )

    ws.run_forever(ping_interval=20, ping_timeout=10)

if __name__ == "__main__":
    print("🚀 STARTING SAFE WS TEST ENGINE")
    run()
