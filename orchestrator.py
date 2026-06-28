# ============================================
# TradingOS_Pro Orchestrator - Full Version
# ============================================

import os
import sys
import time
import signal
import subprocess
import datetime as dt
from pathlib import Path

import pytz

# =========================
# PROJECT ROOT
# =========================
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.append(str(PROJECT_ROOT))

PYTHON_EXE = sys.executable
IST = pytz.timezone("Asia/Kolkata")

# =========================
# MARKET TIMINGS
# =========================
PRE_MARKET_START = dt.time(8, 50)
MARKET_START = dt.time(9, 15)
ENTRY_STOP = dt.time(15, 15)
FORCE_EXIT_TIME = dt.time(15, 18)
MARKET_END = dt.time(15, 30)
POST_MARKET_END = dt.time(16, 0)

HEARTBEAT_SECONDS = 1800
LOOP_SLEEP_SECONDS = 10

# =========================
# LOG DIR
# =========================
LOG_DIR = PROJECT_ROOT / "logs"
LOG_DIR.mkdir(exist_ok=True)

ORCH_LOG = LOG_DIR / "orchestrator.log"

# =========================
# TELEGRAM SAFE IMPORT
# =========================
try:
    from infra.telegram_alerts import send_telegram_message
except Exception:
    def send_telegram_message(msg: str):
        print("[TELEGRAM DISABLED]", msg)

# =========================
# WORKERS
# =========================
WORKERS = {
    # Live feed / ingestion
    "ingestion": [
        PYTHON_EXE,
        "-m",
        "ingestion.dhan_ws_engine",
    ],

    # Signal scanner / smart universe / gap breakout
    "scanner": [
        PYTHON_EXE,
        "scanner/pro_gap_breakout_scanner.py",
    ],

    # Paper trade entry engine
    "entry": [
        PYTHON_EXE,
        "-m",
        "execution.paper_executor",
    ],

    # Exit / trailing stop / force exit engine
    "exit": [
        PYTHON_EXE,
        "-m",
        "execution.exit_engine",
    ],
}

processes = {}
last_heartbeat = 0
running = True

# =========================
# LOGGING
# =========================
def log(msg: str):
    stamp = now_ist().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] {msg}"
    print(line)

    with open(ORCH_LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")

# =========================
# TIME HELPERS
# =========================
def now_ist():
    return dt.datetime.now(IST)

def current_time():
    return now_ist().time()

def is_weekend():
    return now_ist().weekday() >= 5

def get_market_state():
    if is_weekend():
        return "IDLE"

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
def start_worker(name: str):
    cmd = WORKERS.get(name)

    if not cmd:
        log(f"⚠️ Unknown worker: {name}")
        return

    proc = processes.get(name)

    if proc and proc.poll() is None:
        return

    log(f"🚀 Starting worker: {name}")

    log_file = LOG_DIR / f"{name}.log"

    with open(log_file, "a", encoding="utf-8") as lf:
        proc = subprocess.Popen(
            cmd,
            cwd=str(PROJECT_ROOT),
            stdout=lf,
            stderr=lf,
            env={
                **os.environ,
                "PYTHONPATH": str(PROJECT_ROOT),
            },
        )

    processes[name] = proc

def stop_worker(name: str):
    proc = processes.get(name)

    if proc and proc.poll() is None:
        log(f"🛑 Stopping worker: {name}")
        proc.terminate()

        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            log(f"⚠️ Force killing worker: {name}")
            proc.kill()

def stop_all_workers():
    for name in list(processes.keys()):
        stop_worker(name)

def watchdog(active_workers):
    for name in active_workers:
        proc = processes.get(name)

        if proc is None:
            log(f"♻️ Worker missing, restarting: {name}")
            start_worker(name)

        elif proc.poll() is not None:
            log(f"♻️ Worker crashed, restarting: {name}")
            start_worker(name)

# =========================
# STATE HANDLERS
# =========================
def handle_pre_market():
    log("📊 PRE-MARKET MODE")

    start_worker("ingestion")
    stop_worker("entry")
    stop_worker("exit")
    stop_worker("scanner")

def handle_live_market():
    now = current_time()

    log("📈 LIVE MARKET MODE")

    start_worker("ingestion")
    start_worker("scanner")
    start_worker("exit")

    if now < ENTRY_STOP:
        start_worker("entry")
    else:
        log("⏸ Entry window closed")
        stop_worker("entry")

def handle_post_market():
    log("📉 POST-MARKET MODE")

    stop_worker("entry")
    stop_worker("scanner")
    stop_worker("exit")
    stop_worker("ingestion")

def handle_idle():
    log("🌙 IDLE MODE")

    stop_worker("entry")
    stop_worker("scanner")
    stop_worker("exit")
    stop_worker("ingestion")

# =========================
# HEARTBEAT
# =========================
def heartbeat():
    global last_heartbeat

    if time.time() - last_heartbeat >= HEARTBEAT_SECONDS:
        active = [
            name for name, proc in processes.items()
            if proc and proc.poll() is None
        ]

        msg = f"💓 TradingOS Alive\nState: {get_market_state()}\nRunning: {active}"
        log(msg)
        send_telegram_message(msg)

        last_heartbeat = time.time()

# =========================
# SIGNAL HANDLING
# =========================
def shutdown_handler(signum, frame):
    global running

    log("🛑 Shutdown signal received")
    running = False
    stop_all_workers()
    send_telegram_message("🛑 TradingOS Orchestrator stopped")
    sys.exit(0)

signal.signal(signal.SIGINT, shutdown_handler)
signal.signal(signal.SIGTERM, shutdown_handler)

# =========================
# MAIN LOOP
# =========================
def run():
    log("🚀 TradingOS Orchestrator Started")
    send_telegram_message("🚀 TradingOS Orchestrator Started")

    last_state = None

    while running:
        try:
            state = get_market_state()

            if state != last_state:
                log(f"🔁 STATE CHANGE → {state}")
                send_telegram_message(f"🔁 TradingOS Mode → {state}")

                if state == "PRE_MARKET":
                    handle_pre_market()

                elif state == "LIVE_MARKET":
                    handle_live_market()

                elif state == "POST_MARKET":
                    handle_post_market()

                else:
                    handle_idle()

                last_state = state

            if state == "PRE_MARKET":
                watchdog(["ingestion"])

            elif state == "LIVE_MARKET":
                active = ["ingestion", "scanner", "exit"]

                if current_time() < ENTRY_STOP:
                    active.append("entry")

                watchdog(active)

            heartbeat()
            time.sleep(LOOP_SLEEP_SECONDS)

        except Exception as e:
            log(f"❌ Orchestrator error: {e}")
            send_telegram_message(f"❌ Orchestrator error\n{e}")
            time.sleep(5)

# =========================
# ENTRY
# =========================
if __name__ == "__main__":
    run()
