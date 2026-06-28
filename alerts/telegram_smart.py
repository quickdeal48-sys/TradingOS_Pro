import os
import requests
from core.db import get_connection

# =========================
# TELEGRAM CONFIG
# =========================
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")


# =========================
# SEND TELEGRAM MESSAGE
# =========================
def send_telegram(msg: str):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("⚠️ Telegram not configured")
        return

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"

    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": msg,
        "parse_mode": "Markdown"
    }

    try:
        requests.post(url, json=payload, timeout=5)
    except Exception as e:
        print(f"⚠️ Telegram send error: {e}")


# =========================
# SYMBOL LOOKUP
# psycopg2-safe version
# =========================
def get_symbol(instrument_key):
    conn = None
    cur = None

    try:
        conn = get_connection()
        cur = conn.cursor()

        cur.execute("""
            SELECT symbol
            FROM trading_os_pro.instrument_master
            WHERE instrument_key = %s
            LIMIT 1
        """, (instrument_key,))

        row = cur.fetchone()

        if row and row[0]:
            return row[0]

        return instrument_key

    except Exception as e:
        print(f"⚠️ Symbol lookup failed for {instrument_key}: {e}")
        return instrument_key

    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()


# =========================
# STRENGTH LABEL
# =========================
def get_strength(ml_prob):
    ml_prob = float(ml_prob)

    if ml_prob >= 0.85:
        return "🔥 STRONG"
    elif ml_prob >= 0.75:
        return "⚡ GOOD"
    elif ml_prob >= 0.65:
        return "✅ MEDIUM"
    else:
        return "⚠️ WEAK"


# =========================
# ENTRY ALERT
# =========================
def send_entry_alert(instrument, side, price, qty, sl, target, ml_prob):
    symbol = get_symbol(instrument)
    strength = get_strength(ml_prob)

    price = float(price)
    qty = int(qty)
    sl = float(sl)
    target = float(target)
    ml_prob = float(ml_prob)

    risk_pct = abs(price - sl) / price * 100 if price > 0 else 0

    direction_emoji = "🟢" if side == "LONG" else "🔴"

    msg = f"""
📢 *TRADE ALERT*

{direction_emoji} *{symbol}* `{side}`

🤖 ML Confidence: `{ml_prob:.2f}` | {strength}

💰 Entry: `{price:.2f}`
📦 Qty: `{qty}`
🎯 Target: `{target:.2f}`
🛑 Stop Loss: `{sl:.2f}`

⚠️ Risk: `{risk_pct:.2f}%`
"""

    send_telegram(msg)


# =========================
# EXIT ALERT
# =========================
def send_exit_alert(instrument, pnl, exit_price, reason):
    symbol = get_symbol(instrument)

    pnl = float(pnl)
    exit_price = float(exit_price)

    pnl_emoji = "🟢" if pnl >= 0 else "🔴"

    msg = f"""
🚪 *EXIT ALERT*

{pnl_emoji} *{symbol}*

📊 P&L: `₹{pnl:,.2f}`
📉 Exit Price: `{exit_price:.2f}`

📌 Reason: `{reason}`
"""

    send_telegram(msg)
