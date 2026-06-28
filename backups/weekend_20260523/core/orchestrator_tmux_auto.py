# ============================================
# TradingOS_Pro tmux Auto Orchestrator
# Starts each service in its own tmux window
# ============================================

import os
import sys
import time
import subprocess
import datetime as dt
from pathlib import Path
from zoneinfo import ZoneInfo

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

try:
    from infra.telegram_alerts import send_telegram_message
except Exception:
    def send_telegram_message(msg):
        print("Telegram disabled:", msg)


# =========================
# CONFIG
# =========================

TMUX_SESSION = "TradingOS_Pro"

PRE_MARKET_START = dt.time(8, 50)
MARKET_START = dt.time(9, 15)
ENTRY_STOP = dt.time(15, 15)
MARKET_END = dt.time(15, 30)
POST_MARKET_END = dt.time(16, 0)

HEARTBEAT_SECONDS = 1800

BASE_CMD = (
    "cd /mnt/e/Trading/TradingOS_Pro && "
    "source venv/bin/activate && "
)

WORKERS = {
    "ingestion": {
        "window": "ingestion",
        "cmd": BASE_CMD + "python3 -m ingestion.dhan_multi_ws_batch_engine",
    },
    "entry": {
        "window": "paper_executor",
        "cmd": BASE_CMD + "python3 -m execution.paper_executor",
    },
    "exit": {
        "window": "exit_engine",
        "cmd": BASE_CMD + "python3 -m execution.exit_engine",
    },
    "logs": {
        "window": "logs",
        "cmd": "tail -f /mnt/e/Trading/Logs/dhan_multi_ws_batch_engine.log",
    },
}

last_heartbeat = 0


# =========================
# TIME HELPERS
# =========================

def now_ist():
    return dt.datetime.now(ZoneInfo("Asia/Kolkata"))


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
# TMUX HELPERS
# =========================

def run_cmd(cmd):
    return subprocess.run(
        cmd,
        shell=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def tmux_session_exists():
    result = run_cmd(f"tmux has-session -t {TMUX_SESSION}")
    return result.returncode == 0


def ensure_tmux_session():
    if tmux_session_exists():
        return

    print(f"🧱 Creating tmux session: {TMUX_SESSION}")

    run_cmd(
        f"tmux new-session -d -s {TMUX_SESSION} "
        f"-n orchestrator 'cd /mnt/e/Trading/TradingOS_Pro && bash'"
    )


def tmux_window_exists(window_name):
    result = run_cmd(
        f"tmux list-windows -t {TMUX_SESSION} -F '#W' "
        f"| grep -x '{window_name}'"
    )
    return result.returncode == 0


def start_tmux_worker(name):
    ensure_tmux_session()

    worker = WORKERS[name]
    window = worker["window"]
    cmd = worker["cmd"]

    if tmux_window_exists(window):
        return

    print(f"🚀 Starting tmux worker: {name} → {window}")

    safe_cmd = cmd.replace("'", "'\"'\"'")

    run_cmd(
        f"tmux new-window -t {TMUX_SESSION} "
        f"-n {window} "
        f"'bash -lc \"{safe_cmd}\"'"
    )

    send_telegram_message(f"🚀 Started worker: {name}")


def stop_tmux_worker(name):
    ensure_tmux_session()

    worker = WORKERS[name]
    window = worker["window"]

    if not tmux_window_exists(window):
        return

    print(f"🛑 Stopping tmux worker: {name} → {window}")

    run_cmd(f"tmux kill-window -t {TMUX_SESSION}:{window}")

    send_telegram_message(f"🛑 Stopped worker: {name}")


def active_tmux_windows():
    ensure_tmux_session()

    result = run_cmd(f"tmux list-windows -t {TMUX_SESSION} -F '#W'")

    if result.returncode != 0:
        return []

    return [
        x.strip()
        for x in result.stdout.splitlines()
        if x.strip()
    ]


def watchdog(required_workers):
    for name in required_workers:
        window = WORKERS[name]["window"]

        if not tmux_window_exists(window):
            print(f"♻️ Restarting missing worker: {name}")
            send_telegram_message(f"♻️ Restarting missing worker: {name}")
            start_tmux_worker(name)


# =========================
# MODE HANDLERS
# =========================

def handle_pre_market():
    print("📊 PRE-MARKET MODE")

    start_tmux_worker("ingestion")
    start_tmux_worker("logs")

    stop_tmux_worker("entry")
    stop_tmux_worker("exit")


def handle_live_market():
    print("📈 LIVE MARKET MODE")

    start_tmux_worker("ingestion")
    start_tmux_worker("logs")
    start_tmux_worker("exit")

    if current_time() < ENTRY_STOP:
        start_tmux_worker("entry")
    else:
        stop_tmux_worker("entry")


def handle_post_market():
    print("📉 POST-MARKET MODE")

    stop_tmux_worker("entry")
    stop_tmux_worker("exit")
    stop_tmux_worker("ingestion")

    start_tmux_worker("logs")


def handle_idle():
    print("🌙 IDLE MODE")

    stop_tmux_worker("entry")
    stop_tmux_worker("exit")
    stop_tmux_worker("ingestion")

    start_tmux_worker("logs")


# =========================
# HEARTBEAT
# =========================

def heartbeat():
    global last_heartbeat

    if time.time() - last_heartbeat < HEARTBEAT_SECONDS:
        return

    windows = active_tmux_windows()

    msg = (
        "💓 TradingOS tmux Auto Alive\n"
        f"State windows: {windows}\n"
        f"Time: {now_ist()}"
    )

    print(msg)
    send_telegram_message(msg)

    last_heartbeat = time.time()


# =========================
# MAIN LOOP
# =========================

def run():
    ensure_tmux_session()

    print("🚀 TMUX AUTO ORCHESTRATOR STARTED")
    send_telegram_message("🚀 TradingOS tmux Auto Orchestrator Started")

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

                else:
                    handle_idle()

                last_state = state

            if state == "PRE_MARKET":
                watchdog(["ingestion", "logs"])

            elif state == "LIVE_MARKET":
                required = ["ingestion", "exit", "logs"]

                if current_time() < ENTRY_STOP:
                    required.append("entry")

                watchdog(required)

            elif state in ("POST_MARKET", "IDLE"):
                watchdog(["logs"])

            heartbeat()

            time.sleep(10)

        except KeyboardInterrupt:
            print("\n🛑 tmux Auto Orchestrator stopped manually")
            send_telegram_message("🛑 tmux Auto Orchestrator stopped manually")
            break

        except Exception as e:
            print("❌ Orchestrator error:", e)
            send_telegram_message(f"❌ tmux Auto Orchestrator error\n{e}")
            time.sleep(5)


if __name__ == "__main__":
    run()
