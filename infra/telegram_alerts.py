import os
from dotenv import load_dotenv

# 🔥 Load CENTRAL ENV (D drive - confirmed path)
load_dotenv("/mnt/d/Trading/Config/01_.env", override=True)

import requests

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")


def send_telegram_message(text):
    if not BOT_TOKEN or not CHAT_ID:
        print("❌ Telegram not configured")
        return

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    payload = {
        "chat_id": CHAT_ID,
        "text": text
    }

    try:
        r = requests.post(url, json=payload, timeout=5)
        print("📨 Telegram:", r.text)
    except Exception as e:
        print("❌ Telegram error:", e)
