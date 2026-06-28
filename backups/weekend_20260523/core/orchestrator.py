# ============================================
# TradingOS_Pro Master Orchestrator v2.1
# Daemon + Scheduled Job Controller
# ============================================

import os
import sys
import time
import subprocess
import datetime as dt
from pathlib import Path

import pytz

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from infra.telegram_alerts import send_telegram_message

PRE_MARKET_START = dt.time(8, 50)
MARKET_START = dt.time(9, 15)
ENTRY_STOP = dt.time(15, 15)
FORCE_EXIT_TIME = dt.time(15, 18)
MARKET_END = dt.time(15, 30)
POST_MARKET_END = dt.time(16, 0)

HEARTBEAT_SECONDS = 1800
LOOP_SLEEP_SECONDS = 10

IST = pytz.timezone("Asia/Kolkata")
PYTHON_EXE = sys.executable

# Long-running workers only
DAEMON_WORKERS = {
    "upstox_ws": "ingestion.upstox_ws_engine",
    "upstox_orderflow_ws": "ingestion.upstox_orderflow_ws_engine",
    "feature_intraday": "features.feature_intraday",
    "orderflow_engine": "features.orderflow_engine",
    "ohlc_signal_engine": "signals.ohlc_signal_engine",
}

# One-shot jobs: run periodically, do NOT watchdog-restart continuously
SCHEDULED_JOBS = {
    "signal_engine": {
        "module": "strategies.signal_engine",
        "interval": 60,
        "states": ["LIVE_MARKET", "ENTRY_CLOSED"],
    },
    "rank_signals": {
        "module": "intelligence.rank_signals",
        "interval": 60,
        "states": ["LIVE_MARKET", "ENTRY_CLOSED"],
    },
    "ml_rank_signals": {
        "module": "intelligence.ml_rank_signals",
        "interval": 90,
        "states": ["LIVE_MARKET", "ENTRY_CLOSED"],
    },
    "risk_engine": {
        "module": "portfolio.risk_engine",
        "interval": 30,
        "states": ["LIVE_MARKET", "ENTRY_CLOSED", "FORCE_EXIT"],
    },
    "paper_executor": {
        "module": "execution.paper_executor",
        "interval": 60,
        "states": ["LIVE_MARKET"],
    },
    "exit_engine": {
        "module": "execution.exit_engine",
        "interval": 30,
        "states": ["LIVE_MARKET", "ENTRY_CLOSED", "FORCE_EXIT"],
    },
    "alert_router": {
        "module": "ui.alert_router",
        "interval": 45,
        "states": ["LIVE_MARKET", "ENTRY_CLOSED", "FORCE_EXIT"],
    },
}

processes = {}
last_job_run = {}
last_heartbeat = 0
last_state = None
force_exit_done_date = None


def now_ist():
    return dt.datetime.now(IST)


def today():
    return now_ist().date()


def today_str():
    return today().isoformat()


def current_time():
    return now_ist().time()


def is_trading_day():
    try:
        from config.market_calendar import is_trading_day
        return bool(is_trading_day(today()))
    except Exception:
        return today().weekday() < 5


def get_market_state():
    if not is_trading_day():
        return "HOLIDAY"

    now = current_time()

    if PRE_MARKET_START <= now < MARKET_START:
        return "PRE_MARKET"

    if MARKET_START <= now < ENTRY_STOP:
        return "LIVE_MARKET"

    if ENTRY_STOP <= now < FORCE_EXIT_TIME:
        return "ENTRY_CLOSED"

    if FORCE_EXIT_TIME <= now < MARKET_END:
        return "FORCE_EXIT"

    if MARKET_END <= now < POST_MARKET_END:
        return "POST_MARKET"

    return "IDLE"


def env():
    e = os.environ.copy()
    e["PYTHONPATH"] = str(PROJECT_ROOT)
    return e


def start_daemon(name):
    module = DAEMON_WORKERS[name]
    proc = processes.get(name)

    if proc and proc.poll() is None:
        return

    print(f"🚀 Starting daemon: {name}")
    processes[name] = subprocess.Popen(
        [PYTHON_EXE, "-m", module],
        cwd=str(PROJECT_ROOT),
        env=env(),
    )


def stop_daemon(name):
    proc = processes.get(name)

    if proc and proc.poll() is None:
        print(f"🛑 Stopping daemon: {name}")
        proc.terminate()


def stop_all_daemons():
    for name in list(processes.keys()):
        stop_daemon(name)


def watchdog_daemons(names):
    for name in names:
        proc = processes.get(name)
        if proc is None or proc.poll() is not None:
            print(f"♻️ Restarting daemon: {name}")
            send_telegram_message(f"♻️ Restarting daemon: {name}")
            start_daemon(name)


def run_job(name, force=False, extra_env=None):
    job = SCHEDULED_JOBS[name]
    module = job["module"]
    now = time.time()
    interval = job["interval"]

    if not force and now - last_job_run.get(name, 0) < interval:
        return

    print(f"⚙️ Running job: {name}")

    e = env()
    if extra_env:
        e.update(extra_env)

    try:
        subprocess.Popen(
            [PYTHON_EXE, "-m", module],
            cwd=str(PROJECT_ROOT),
            env=e,
        )
        last_job_run[name] = now
    except Exception as ex:
        print(f"❌ Job start failed {name}: {ex}")
        send_telegram_message(f"❌ Job failed to start: {name}\n{ex}")


def run_scheduled_jobs(state):
    for name, job in SCHEDULED_JOBS.items():
        if state in job["states"]:
            run_job(name)


def handle_holiday():
    print("🏖️ HOLIDAY MODE")
    stop_all_daemons()


def handle_idle():
    print("🌙 IDLE MODE")
    stop_all_daemons()


def handle_pre_market():
    print("📊 PRE-MARKET MODE")
    start_daemon("upstox_ws")
    start_daemon("upstox_orderflow_ws")


def handle_live_market():
    print("📈 LIVE MARKET MODE")
    for name in DAEMON_WORKERS:
        start_daemon(name)


def handle_entry_closed():
    print("⛔ ENTRY CLOSED MODE")
    for name in DAEMON_WORKERS:
        start_daemon(name)


def handle_force_exit():
    global force_exit_done_date

    print("🚨 FORCE EXIT MODE")

    start_daemon("upstox_ws")
    start_daemon("upstox_orderflow_ws")

    if force_exit_done_date != today_str():
        send_telegram_message("🚨 FORCE EXIT TRIGGERED")
        run_job("exit_engine", force=True, extra_env={"FORCE_EXIT_NOW": "1"})
        force_exit_done_date = today_str()


def handle_post_market():
    print("📉 POST MARKET MODE")
    stop_all_daemons()
    send_telegram_message("📉 TradingOS post-market shutdown complete")


def heartbeat():
    global last_heartbeat

    if time.time() - last_heartbeat > HEARTBEAT_SECONDS:
        running = [k for k, v in processes.items() if v and v.poll() is None]
        send_telegram_message(
            f"💓 TradingOS Alive\nState: {last_state}\nRunning daemons: {running}"
        )
        last_heartbeat = time.time()


def run():
    global last_state

    print("🚀 TradingOS Master Orchestrator v2.1 STARTED")
    send_telegram_message("🚀 TradingOS Master Orchestrator v2.1 STARTED")

    while True:
        try:
            state = get_market_state()

            if state != last_state:
                print(f"\n🔁 STATE CHANGE → {state}")
                send_telegram_message(f"🔁 TradingOS Mode → {state}")

                if state == "HOLIDAY":
                    handle_holiday()
                elif state == "PRE_MARKET":
                    handle_pre_market()
                elif state == "LIVE_MARKET":
                    handle_live_market()
                elif state == "ENTRY_CLOSED":
                    handle_entry_closed()
                elif state == "FORCE_EXIT":
                    handle_force_exit()
                elif state == "POST_MARKET":
                    handle_post_market()
                elif state == "IDLE":
                    handle_idle()

                last_state = state

            if state == "PRE_MARKET":
                watchdog_daemons(["upstox_ws", "upstox_orderflow_ws"])

            elif state in ["LIVE_MARKET", "ENTRY_CLOSED"]:
                watchdog_daemons(list(DAEMON_WORKERS.keys()))
                run_scheduled_jobs(state)

            elif state == "FORCE_EXIT":
                watchdog_daemons(["upstox_ws", "upstox_orderflow_ws"])
                run_scheduled_jobs(state)

            heartbeat()
            time.sleep(LOOP_SLEEP_SECONDS)

        except KeyboardInterrupt:
            print("🛑 Stop signal received")
            stop_all_daemons()
            break

        except Exception as e:
            print("❌ Orchestrator error:", e)
            send_telegram_message(f"❌ Orchestrator error\n{e}")
            time.sleep(5)


if __name__ == "__main__":
    run()
