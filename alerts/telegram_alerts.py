import requests
import os
from datetime import datetime

# =========================
# CONFIG
# =========================
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

# =========================
# SEND MESSAGE
# =========================
def send_telegram_message(message: str):
    if not BOT_TOKEN or not CHAT_ID:
        print("⚠️ Telegram not configured")
        return

    try:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

        payload = {
            "chat_id": CHAT_ID,
            "text": message,
            "parse_mode": "Markdown"
        }

        r = requests.post(url, data=payload, timeout=10)

        if r.status_code != 200:
            print("❌ Telegram error:", r.text)
        else:
            print("📩 Telegram sent")

    except Exception as e:
        print("❌ Telegram exception:", e)


# =========================
# TRADE ALERT FORMATTER
# =========================
def send_trade_alert(signal):
    msg = f"""
📊 *TradingOS Signal*

🕒 {datetime.now().strftime('%H:%M:%S')}

📈 Instrument: {signal['instrument_key']}
📌 Direction: {signal['direction']}
🎯 Score: {round(signal['score'], 2)}

🚀 Action: EXECUTE
"""

    send_telegram_message(msg)
