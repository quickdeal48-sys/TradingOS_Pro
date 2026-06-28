# -*- coding: utf-8 -*-
# =========================================================
# TradingOS_Pro — PRO Rank Scheduler
#
# Continuously refreshes signal_scores using:
# intelligence.rank_signals_pro
#
# Market-aware
# Safe loop
# Graceful Ctrl+C
# Logging
# =========================================================

import time
import traceback
from datetime import datetime, time as dt_time
import pytz

from intelligence.rank_signals_pro import main as run_pro_rank

IST = pytz.timezone("Asia/Kolkata")

REFRESH_SECONDS = 60

MARKET_OPEN = dt_time(9, 15)
MARKET_CLOSE = dt_time(15, 30)


def now_ist():
    return datetime.now(IST)


def market_is_open():
    now = now_ist()

    # Monday=0 ... Sunday=6
    if now.weekday() >= 5:
        return False

    t = now.time()

    return MARKET_OPEN <= t <= MARKET_CLOSE


def sleep_with_heartbeat(seconds):
    for i in range(seconds):
        if i % 10 == 0:
            print(f"💓 Scheduler heartbeat | next refresh in {seconds - i}s")
        time.sleep(1)


def run_once():
    start = now_ist()

    print("=" * 70)
    print(f"🧠 PRO RANK REFRESH START | {start.strftime('%Y-%m-%d %H:%M:%S IST')}")
    print("=" * 70)

    run_pro_rank()

    end = now_ist()

    print("-" * 70)
    print(f"✅ PRO RANK REFRESH COMPLETE | {end.strftime('%H:%M:%S IST')}")
    print("-" * 70)


def main():
    print("🚀 STARTING PRO RANK SCHEDULER")
    print(f"Refresh interval : {REFRESH_SECONDS}s")
    print(f"Market window    : {MARKET_OPEN} → {MARKET_CLOSE}")
    print("Ctrl+C to stop")

    while True:
        try:
            if market_is_open():
                run_once()
            else:
                now = now_ist()
                print(
                    f"⏸ Market closed ({now.strftime('%Y-%m-%d %H:%M:%S IST')})"
                )

            sleep_with_heartbeat(REFRESH_SECONDS)

        except KeyboardInterrupt:
            print("\n🛑 Scheduler stopped gracefully")
            break

        except Exception as e:
            print(f"❌ Scheduler error: {e}")
            traceback.print_exc()
            print("🔁 Retrying in 30 seconds...")
            sleep_with_heartbeat(30)


if __name__ == "__main__":
    main()
