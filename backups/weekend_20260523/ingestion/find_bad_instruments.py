import json
import time
import websocket
from urllib.parse import quote_plus
from ingestion.load_dhan_env import load_dhan_config

CONFIG_PATH = "/mnt/e/Trading/Config/dhan.env"

BAD_CHUNK = [
'13859','13868','13870','13875','13880','13890','13900','13920','13925','1394',
'13941','13951','13966','13976','13982','14008','14014','14019','1403','14043',
'14058','1406','14064','14068','14086','14096','14101','14106','14111','14116',
'1412','14134','14139','1415','14150','14154','14180','14194','14198','14203',
'14218','14223','1424','14245','14255','14260','14278','14296','14299','14304',
'14305','14309','14319','14329','14334','14339','14346','14361','14366','14385',
'14398','144','14403','14413','14418','1442','14423','14428','14435','14440',
'14445','14479','1448','14480','14485','14490','14501','14511','14523','14537',
'14547','1455','14552','14557','14562','14582','14592','14597','14599','14602',
'14607','14618','14627','1465','14657','14667','1467','14672','14677','14687'
]

config = load_dhan_config(CONFIG_PATH)
CLIENT_ID = config["DHAN_CLIENT_ID"]
TOKEN = config["DHAN_ACCESS_TOKEN"]

def build_ws_url():
    return (
        "wss://api-feed.dhan.co"
        f"?version=2&token={quote_plus(TOKEN)}"
        f"&clientId={quote_plus(CLIENT_ID)}&authType=2"
    )

bad_ids = []

def test_one_by_one():
    global bad_ids

    for sid in BAD_CHUNK:
        print(f"\n🔍 Testing ID: {sid}")

        def on_open(ws):
            msg = {
                "RequestCode": 17,
                "InstrumentCount": 1,
                "InstrumentList": [
                    {"ExchangeSegment": "NSE_EQ", "SecurityId": sid}
                ],
            }

            try:
                ws.send(json.dumps(msg))
                time.sleep(1)
                ws.close()
            except:
                pass

        def on_error(ws, e):
            print(f"❌ BAD ID: {sid}")
            bad_ids.append(sid)

        ws = websocket.WebSocketApp(
            build_ws_url(),
            on_open=on_open,
            on_error=on_error
        )

        ws.run_forever()

    print("\n🚨 BAD IDS FOUND:")
    print(bad_ids)

if __name__ == "__main__":
    test_one_by_one()
