# ============================================
# TradingOS_Pro Orchestrator (FINAL UPGRADED)
# ============================================

import os
import sys
import time
import subprocess
import datetime as dt
from pathlib import Path
import pytz

# =========================
# PROJECT ROOT
# =========================
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

from infra.telegram_alerts import send_telegram_message

# =========================
# CONFIG
# =========================
PRE_MARKET_START = dt.time(8, 50)
MARKET_START = dt.time(9, 15)
ENTRY_STOP = dt.time(15, 15)
FORCE_EXIT_TIME = dt.time(15, 18)
MARKET_END = dt.time(15, 30)
POST_MARKET_END = dt.time(16, 0)

HEARTBEAT_SECONDS = 1800

PYTHON_EXE = sys.executable

# =========================
# WORKERS
# =========================

WORKERS = {

    "ingestion": [
        PYTHON_EXE,
        "-m",
    "ingestion.upstox_ws_engine"
    ],

    "entry": [
        PYTHON_EXE,
        "-m",
        "execution.paper_executor"
    ],

    "exit": [
        PYTHON_EXE,
        "-m",
        "execution.exit_engine"
    ],
}

processes = {}
last_heartbeat = 0

# =========================
# TIME HELPERS
# =========================
def now_ist():
    return dt.datetime.now(pytz.timezone("Asia/Kolkata"))

def current_time():
    return now_ist().time()

def get_market_state():
    now = current_time()

    if PRE_MARKET_START <= now < MARKET_START:
        return "PRE_MARKET"

    if MARKET_START <= now < MARKET_END:
        return "LIVE_MARKET"

    if MARKET_END <= now < POST_MARKET_END:
        return "POST_MARKET"

    return "IDLE"

# =========================
# WORKER CONTROL
# =========================
def start_worker(name, cmd):
    proc = processes.get(name)

    if proc and proc.poll() is None:
        return

    print(f"🚀 Starting: {name}")

    proc = subprocess.Popen(
        cmd,
        cwd=str(PROJECT_ROOT),
        env={**os.environ, "PYTHONPATH": str(PROJECT_ROOT)},
    )

    processes[name] = proc

def stop_worker(name):
    proc = processes.get(name)

    if proc and proc.poll() is None:
        print(f"🛑 Stopping: {name}")
        proc.terminate()

def watchdog(active):
    for name in active:
        proc = processes.get(name)

        if proc is None or proc.poll() is not None:
            print(f"♻️ Restarting: {name}")
            start_worker(name, WORKERS[name])

# =========================
# MODE HANDLERS
# =========================
def handle_pre_market():
    print("📊 PRE-MARKET")

    start_worker("ingestion", WORKERS["ingestion"])
    stop_worker("entry")
    stop_worker("exit")

def handle_live_market():
    now = current_time()

    print("📈 LIVE MARKET")

    start_worker("ingestion", WORKERS["ingestion"])
    start_worker("exit", WORKERS["exit"])  # ALWAYS running

    if now < ENTRY_STOP:
        start_worker("entry", WORKERS["entry"])
    else:
        stop_worker("entry")

def handle_post_market():
    print("📉 POST MARKET")

    stop_worker("entry")
    stop_worker("exit")
    stop_worker("ingestion")

def handle_idle():
    print("🌙 IDLE")

    stop_worker("entry")
    stop_worker("exit")
    stop_worker("ingestion")

# =========================
# HEARTBEAT
# =========================
def heartbeat():
    global last_heartbeat

    if time.time() - last_heartbeat > HEARTBEAT_SECONDS:
        running = [k for k, v in processes.items() if v and v.poll() is None]

        send_telegram_message(
            f"💓 TradingOS Alive\nRunning: {running}"
        )

        last_heartbeat = time.time()

# =========================
# MAIN LOOP
# =========================
def run():
    print("🚀 ORCHESTRATOR STARTED")

    last_state = None

    while True:
        try:
            state = get_market_state()

            if state != last_state:
                print(f"\n🔁 STATE → {state}")
                send_telegram_message(f"🔁 Mode → {state}")

                if state == "PRE_MARKET":
                    handle_pre_market()

                elif state == "LIVE_MARKET":
                    handle_live_market()

                elif state == "POST_MARKET":
                    handle_post_market()

                elif state == "IDLE":
                    handle_idle()

                last_state = state

            # WATCHDOG
            if state == "PRE_MARKET":
                watchdog(["ingestion"])

            elif state == "LIVE_MARKET":
                watchdog(["ingestion", "exit"])
                if current_time() < ENTRY_STOP:
                    watchdog(["entry"])

            heartbeat()

            time.sleep(10)

        except Exception as e:
            print("❌ Error:", e)
            send_telegram_message(f"❌ Orchestrator error\n{e}")
            time.sleep(5)

# =========================
# ENTRY
# =========================
if __name__ == "__main__":
    run()
