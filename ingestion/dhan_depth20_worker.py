import json
import time
import websocket

websocket.enableTrace(True)

from ingestion.load_dhan_env import load_dhan_config


WATCHLIST = [
    "1333",
    "11536",
]


def build_payload():

    return {
        "RequestCode": 23,
        "InstrumentCount": len(WATCHLIST),
        "InstrumentList": [
            {
                "ExchangeSegment": "NSE_EQ",
                "SecurityId": sid
            }
            for sid in WATCHLIST
        ]
    }


def on_open(ws):

    print("🟢 DEPTH WS CONNECTED")

    payload = build_payload()

    print("📤 SENDING:")
    print(json.dumps(payload, indent=2))

    ws.send(json.dumps(payload))


def on_message(ws, message):

    if isinstance(message, bytes):
        print(f"📦 BINARY PACKET | bytes={len(message)}")
    else:
        print(f"📨 TEXT: {message}")


def on_error(ws, error):

    print(f"❌ ERROR: {error}")


def on_close(ws, code, msg):

    print(f"🔴 CLOSED: {code} {msg}")


def run():

    cfg = load_dhan_config("/mnt/e/Trading/Config/dhan.env")

    token = cfg["DHAN_ACCESS_TOKEN"]
    client_id = cfg["DHAN_CLIENT_ID"]

    url = (
        "wss://depth-api-feed.dhan.co/twentydepth"
        f"?token={token}"
        f"&clientId={client_id}"
        "&authType=2"
    )

    print(f"🌐 URL: {url[:120]}...")

    while True:

        try:

            ws = websocket.WebSocketApp(
                url,
                on_open=on_open,
                on_message=on_message,
                on_error=on_error,
                on_close=on_close
            )

            ws.run_forever(
                ping_interval=15,
                ping_timeout=5
            )

        except Exception as e:

            print(f"❌ EXCEPTION: {e}")

        print("🔁 RECONNECTING IN 20s...")
        time.sleep(20)


if __name__ == "__main__":

    run()
