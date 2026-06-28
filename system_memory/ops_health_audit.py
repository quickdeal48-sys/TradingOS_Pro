# -*- coding: utf-8 -*-
# =========================================================
# TradingOS_Pro — Operations Health Audit
#
# Purpose:
#   Active health verification after market / weekend.
#
# Checks:
#   - PostgreSQL connectivity
#   - critical table freshness
#   - duplicate Python processes
#   - stale WS/ranking/signal data
#   - Dhan contamination visibility
#   - disk usage
#   - scheduled task visibility
#   - critical files existence
#
# Outputs:
#   system_memory/OPS_HEALTH_REPORT.md
#   system_memory/OPS_HEALTH_REPORT.json
#
# Run:
#   PYTHONPATH=. python system_memory/ops_health_audit.py
# =========================================================

import os
import re
import json
import shutil
import subprocess
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

import psycopg2


PROJECT_ROOT = Path("/mnt/e/Trading/TradingOS_Pro")
SYSTEM_MEMORY_DIR = PROJECT_ROOT / "system_memory"

IST = ZoneInfo("Asia/Kolkata")

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 5433,
    "database": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

CRITICAL_FILES = [
    "core/orchestrator.py",
    "ingestion/upstox_ws_engine.py",
    "ingestion/upstox_orderflow_ws_engine.py",
    "intelligence/rank_signals_pro.py",
    "intelligence/signal_builder_pro.py",
    "intelligence/pro_rank_scheduler.py",
    "execution/paper_executor.py",
    "execution/exit_engine.py",
    "portfolio/risk_engine.py",
    "ui/alert_router.py",
]

WATCH_PROCESS_PATTERNS = [
    "core.orchestrator",
    "ingestion.upstox_ws_engine",
    "ingestion.upstox_orderflow_ws_engine",
    "intelligence.pro_rank_scheduler",
    "intelligence.rank_signals_pro",
    "intelligence.signal_builder_pro",
    "execution.paper_executor",
    "execution.exit_engine",
    "streamlit",
]

TABLE_CHECKS = [
    ("trading_os_pro", "ohlc_1m", "ts"),
    ("trading_os_pro", "signal_scores", "ts"),
    ("trading_os_pro", "trade_signals", "ts"),
    ("trading_os_pro", "upstox_ltpc_state", "updated_at"),
    ("trading_os_pro", "orderbook_depth_30", "ts"),
    ("trading_os_pro", "feature_intraday", "ts"),
    ("trading_os_pro", "orderflow_1m", "ts"),
]

STALE_LIMITS_HOURS = {
    "ohlc_1m": 72,
    "signal_scores": 72,
    "trade_signals": 168,
    "upstox_ltpc_state": 72,
    "orderbook_depth_30": 168,
    "feature_intraday": 168,
    "orderflow_1m": 168,
}

DHAN_TABLES = [
    ("public", "dhan_quote_state"),
    ("trading_os_pro", "dhan_quote_state"),
]

SCHEDULED_TASK_KEYWORDS = [
    "Trading",
    "NSE",
    "EOD",
    "FO",
    "Upstox",
    "Dhan",
    "Backfill",
]


def now_ist():
    return datetime.now(IST)


def now_str():
    return now_ist().strftime("%Y-%m-%d %H:%M:%S IST")


def ensure_dirs():
    SYSTEM_MEMORY_DIR.mkdir(parents=True, exist_ok=True)


def run_cmd(cmd, timeout=30):
    try:
        r = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return {
            "ok": r.returncode == 0,
            "returncode": r.returncode,
            "stdout": r.stdout.strip(),
            "stderr": r.stderr.strip(),
        }
    except Exception as e:
        return {
            "ok": False,
            "returncode": None,
            "stdout": "",
            "stderr": str(e),
        }


def check_processes():
    result = {
        "processes": [],
        "duplicates": [],
        "unexpected": [],
    }

    ps = run_cmd("ps aux | grep -E 'python|streamlit' | grep -v grep", timeout=10)

    if not ps["stdout"]:
        return result

    lines = ps["stdout"].splitlines()

    for line in lines:
        result["processes"].append(line)

    for pattern in WATCH_PROCESS_PATTERNS:
        matched = [line for line in lines if pattern in line]

        if len(matched) > 1:
            result["duplicates"].append({
                "pattern": pattern,
                "count": len(matched),
                "lines": matched,
            })

    return result


def check_disk_usage():
    paths = [
        "/mnt/e",
        "/mnt/d",
        "/mnt/postgres_fast",
        "/",
    ]

    rows = []

    for p in paths:
        if not Path(p).exists():
            rows.append({
                "path": p,
                "exists": False,
            })
            continue

        usage = shutil.disk_usage(p)

        total_gb = usage.total / (1024 ** 3)
        used_gb = usage.used / (1024 ** 3)
        free_gb = usage.free / (1024 ** 3)
        used_pct = (usage.used / usage.total) * 100 if usage.total else 0

        rows.append({
            "path": p,
            "exists": True,
            "total_gb": round(total_gb, 2),
            "used_gb": round(used_gb, 2),
            "free_gb": round(free_gb, 2),
            "used_pct": round(used_pct, 2),
            "warning": used_pct >= 85,
        })

    return rows


def get_conn():
    return psycopg2.connect(**DB_CONFIG)


def table_exists(cur, schema, table):
    cur.execute("""
        SELECT EXISTS (
            SELECT 1
            FROM information_schema.tables
            WHERE table_schema=%s
              AND table_name=%s
        );
    """, (schema, table))
    return bool(cur.fetchone()[0])


def check_db():
    result = {
        "ok": False,
        "error": None,
        "database_size": None,
        "tables": [],
        "dhan_tables": [],
        "future_timestamps": [],
        "locks": [],
        "active_sessions": [],
        "duplicate_checks": [],
    }

    try:
        conn = get_conn()
        cur = conn.cursor()

        result["ok"] = True

        cur.execute("SELECT pg_size_pretty(pg_database_size(current_database()));")
        result["database_size"] = cur.fetchone()[0]

        for schema, table, ts_col in TABLE_CHECKS:
            item = {
                "schema": schema,
                "table": table,
                "exists": False,
                "rows": None,
                "latest_ts": None,
                "age_hours": None,
                "stale": None,
                "error": None,
            }

            try:
                if not table_exists(cur, schema, table):
                    result["tables"].append(item)
                    continue

                item["exists"] = True

                cur.execute(f'SELECT COUNT(*) FROM "{schema}"."{table}";')
                item["rows"] = cur.fetchone()[0]

                cur.execute(f'SELECT MAX("{ts_col}") FROM "{schema}"."{table}";')
                latest = cur.fetchone()[0]

                if latest:
                    item["latest_ts"] = str(latest)

                    if latest.tzinfo is None:
                        latest_aware = latest.replace(tzinfo=IST)
                    else:
                        latest_aware = latest.astimezone(IST)

                    age_hours = (now_ist() - latest_aware).total_seconds() / 3600
                    item["age_hours"] = round(age_hours, 2)

                    limit = STALE_LIMITS_HOURS.get(table, 168)
                    item["stale"] = age_hours > limit
                else:
                    item["stale"] = True

            except Exception as e:
                item["error"] = str(e)
                conn.rollback()

            result["tables"].append(item)

        # Dhan visibility
        for schema, table in DHAN_TABLES:
            item = {
                "schema": schema,
                "table": table,
                "exists": False,
                "rows": None,
                "latest": None,
                "note": "Legacy Dhan table present; verify if intentionally retained.",
            }

            try:
                if not table_exists(cur, schema, table):
                    result["dhan_tables"].append(item)
                    continue

                item["exists"] = True

                cur.execute(f'SELECT COUNT(*) FROM "{schema}"."{table}";')
                item["rows"] = cur.fetchone()[0]

                cur.execute("""
                    SELECT column_name
                    FROM information_schema.columns
                    WHERE table_schema=%s AND table_name=%s
                      AND column_name IN ('updated_at', 'last_ts', 'ts')
                    LIMIT 1;
                """, (schema, table))
                col = cur.fetchone()

                if col:
                    cur.execute(f'SELECT MAX("{col[0]}") FROM "{schema}"."{table}";')
                    item["latest"] = str(cur.fetchone()[0])

            except Exception as e:
                item["note"] = f"check failed: {e}"
                conn.rollback()

            result["dhan_tables"].append(item)

        # Future timestamps
        for schema, table, ts_col in TABLE_CHECKS:
            try:
                if not table_exists(cur, schema, table):
                    continue

                cur.execute(
                    f'''
                    SELECT COUNT(*)
                    FROM "{schema}"."{table}"
                    WHERE "{ts_col}" > NOW() + INTERVAL '1 day';
                    '''
                )
                cnt = cur.fetchone()[0]

                if cnt:
                    result["future_timestamps"].append({
                        "schema": schema,
                        "table": table,
                        "ts_col": ts_col,
                        "count": cnt,
                    })

            except Exception as e:
                result["future_timestamps"].append({
                    "schema": schema,
                    "table": table,
                    "ts_col": ts_col,
                    "error": str(e),
                })
                conn.rollback()

        # Duplicate checks: logical duplicates in signal/trade tables
        duplicate_queries = [
            {
                "name": "trade_signals_same_symbol_signal_minute",
                "sql": f"""
                    SELECT instrument_key, signal, date_trunc('minute', ts) AS minute_ts, COUNT(*)
                    FROM {DB_CONFIG['database'] and 'trading_os_pro'}.trade_signals
                    GROUP BY instrument_key, signal, date_trunc('minute', ts)
                    HAVING COUNT(*) > 1
                    ORDER BY COUNT(*) DESC
                    LIMIT 20;
                """,
            },
            {
                "name": "signal_scores_duplicate_rank_per_ts",
                "sql": """
                    SELECT ts, rank, COUNT(*)
                    FROM trading_os_pro.signal_scores
                    WHERE rank IS NOT NULL
                    GROUP BY ts, rank
                    HAVING COUNT(*) > 1
                    ORDER BY ts DESC, rank ASC
                    LIMIT 20;
                """,
            },
        ]

        for q in duplicate_queries:
            item = {"name": q["name"], "rows": [], "error": None}
            try:
                cur.execute(q["sql"])
                rows = cur.fetchall()
                item["rows"] = [tuple(str(x) for x in r) for r in rows]
            except Exception as e:
                item["error"] = str(e)
                conn.rollback()

            result["duplicate_checks"].append(item)

        # Locks
        try:
            cur.execute("""
                SELECT
                    pid,
                    usename,
                    state,
                    wait_event_type,
                    wait_event,
                    query
                FROM pg_stat_activity
                WHERE datname = current_database()
                  AND state <> 'idle'
                ORDER BY pid
                LIMIT 20;
            """)
            result["active_sessions"] = [
                {
                    "pid": r[0],
                    "user": r[1],
                    "state": r[2],
                    "wait_type": r[3],
                    "wait_event": r[4],
                    "query": (r[5] or "")[:300],
                }
                for r in cur.fetchall()
            ]
        except Exception as e:
            result["active_sessions"] = [{"error": str(e)}]
            conn.rollback()

        cur.close()
        conn.close()

    except Exception as e:
        result["error"] = str(e)

    return result


def check_scheduled_tasks():
    # Use CMD schtasks to avoid PowerShell escaping issues.
    cmd = 'cmd.exe /c schtasks /query /fo LIST /v'
    raw = run_cmd(cmd, timeout=90)

    result = {
        "ok": raw["ok"],
        "error": raw["stderr"],
        "matches": [],
    }

    if not raw["stdout"]:
        return result

    text = raw["stdout"]
    blocks = re.split(r"\r?\n\r?\n", text)

    for block in blocks:
        b = block.strip()

        if not b:
            continue

        if any(k.lower() in b.lower() for k in SCHEDULED_TASK_KEYWORDS):
            result["matches"].append(b[:3000])

    return result


def check_critical_files():
    rows = []

    for cf in CRITICAL_FILES:
        p = PROJECT_ROOT / cf

        rows.append({
            "file": cf,
            "exists": p.exists(),
            "size": p.stat().st_size if p.exists() else None,
            "modified": datetime.fromtimestamp(p.stat().st_mtime, IST).strftime("%Y-%m-%d %H:%M:%S") if p.exists() else None,
        })

    return rows


def severity_summary(processes, disks, db, tasks, files):
    issues = []

    if processes["duplicates"]:
        issues.append(f"Duplicate processes detected: {len(processes['duplicates'])}")

    for d in disks:
        if d.get("warning"):
            issues.append(f"Disk usage high: {d['path']} {d['used_pct']}%")

    if not db["ok"]:
        issues.append(f"DB connection failed: {db['error']}")
    else:
        for t in db["tables"]:
            if not t["exists"]:
                issues.append(f"Missing table: {t['schema']}.{t['table']}")
            elif t.get("stale"):
                issues.append(f"Stale table: {t['schema']}.{t['table']} age={t.get('age_hours')}h")

        if db["future_timestamps"]:
            issues.append(f"Future timestamp rows found in {len(db['future_timestamps'])} table(s)")

        for dup in db["duplicate_checks"]:
            if dup.get("rows"):
                issues.append(f"Duplicate issue: {dup['name']} rows={len(dup['rows'])}")

    if not tasks["ok"]:
        issues.append("Scheduled task query failed")

    if not tasks["matches"]:
        issues.append("No matching scheduled tasks found")

    for f in files:
        if not f["exists"]:
            issues.append(f"Missing critical file: {f['file']}")

    status = "PASS" if not issues else "WARN"

    return status, issues


def write_report_md(report):
    lines = [
        "# TradingOS_Pro Operations Health Report",
        "",
        f"Generated: {report['generated_at']}",
        "",
        f"## Overall Status: {report['status']}",
        "",
    ]

    if report["issues"]:
        lines += ["## Issues", ""]
        for i in report["issues"]:
            lines.append(f"- ⚠️ {i}")
    else:
        lines += ["## Issues", "", "- ✅ No major issues detected."]

    lines += [
        "",
        "## Process Check",
        "",
    ]

    if report["processes"]["duplicates"]:
        lines.append("### Duplicate Processes")
        for d in report["processes"]["duplicates"]:
            lines.append(f"- `{d['pattern']}` count={d['count']}")
    else:
        lines.append("- ✅ No duplicate watched processes detected.")

    lines += [
        "",
        "### Running Python/Streamlit Processes",
        "",
        "```text",
        "\n".join(report["processes"]["processes"][:80]) or "(none)",
        "```",
        "",
        "## Disk Usage",
        "",
        "| Path | Exists | Used % | Free GB | Warning |",
        "|---|---|---:|---:|---|",
    ]

    for d in report["disk"]:
        lines.append(
            f"| `{d['path']}` | {d.get('exists')} | {d.get('used_pct', '')} | {d.get('free_gb', '')} | {d.get('warning', '')} |"
        )

    lines += [
        "",
        "## DB Health",
        "",
        f"- DB OK: `{report['db']['ok']}`",
        f"- DB Size: `{report['db'].get('database_size')}`",
        "",
        "### Critical Tables",
        "",
        "| Table | Rows | Latest TS | Age Hours | Stale | Error |",
        "|---|---:|---|---:|---|---|",
    ]

    for t in report["db"].get("tables", []):
        lines.append(
            f"| `{t['schema']}.{t['table']}` | {t['rows']} | {t['latest_ts']} | {t['age_hours']} | {t['stale']} | {t['error'] or ''} |"
        )

    lines += [
        "",
        "### Dhan Legacy Tables",
        "",
        "| Table | Exists | Rows | Latest | Note |",
        "|---|---|---:|---|---|",
    ]

    for t in report["db"].get("dhan_tables", []):
        lines.append(
            f"| `{t['schema']}.{t['table']}` | {t['exists']} | {t['rows']} | {t['latest']} | {t['note']} |"
        )

    lines += [
        "",
        "### Future Timestamp Issues",
        "",
    ]

    if report["db"].get("future_timestamps"):
        for ft in report["db"]["future_timestamps"]:
            lines.append(f"- `{ft}`")
    else:
        lines.append("- ✅ No future timestamp issues detected.")

    lines += [
        "",
        "### Duplicate Checks",
        "",
    ]

    for dup in report["db"].get("duplicate_checks", []):
        lines.append(f"#### {dup['name']}")
        if dup.get("error"):
            lines.append(f"- Error: `{dup['error']}`")
        elif dup.get("rows"):
            lines.append("```text")
            for r in dup["rows"]:
                lines.append(str(r))
            lines.append("```")
        else:
            lines.append("- ✅ No duplicates detected.")

    lines += [
        "",
        "## Scheduled Tasks",
        "",
        f"- Query OK: `{report['tasks']['ok']}`",
        f"- Matches: `{len(report['tasks']['matches'])}`",
        "",
    ]

    if report["tasks"]["matches"]:
        for i, block in enumerate(report["tasks"]["matches"], start=1):
            lines.append(f"### Task Match {i}")
            lines.append("```text")
            lines.append(block)
            lines.append("```")
    else:
        lines.append("_No matching tasks found._")

    lines += [
        "",
        "## Critical Files",
        "",
        "| File | Exists | Size | Modified |",
        "|---|---|---:|---|",
    ]

    for f in report["files"]:
        lines.append(
            f"| `{f['file']}` | {f['exists']} | {f['size']} | {f['modified']} |"
        )

    (SYSTEM_MEMORY_DIR / "OPS_HEALTH_REPORT.md").write_text(
        "\n".join(lines),
        encoding="utf-8",
    )


def main():
    ensure_dirs()

    print("🩺 Running TradingOS operations health audit...")

    print("🔎 Checking processes...")
    processes = check_processes()

    print("💽 Checking disk usage...")
    disk = check_disk_usage()

    print("🗄 Checking database...")
    db = check_db()

    print("🪟 Checking Windows scheduled tasks...")
    tasks = check_scheduled_tasks()

    print("📄 Checking critical files...")
    files = check_critical_files()

    status, issues = severity_summary(processes, disk, db, tasks, files)

    report = {
        "generated_at": now_str(),
        "status": status,
        "issues": issues,
        "processes": processes,
        "disk": disk,
        "db": db,
        "tasks": tasks,
        "files": files,
    }

    (SYSTEM_MEMORY_DIR / "OPS_HEALTH_REPORT.json").write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    write_report_md(report)

    print(f"✅ Health audit complete: {status}")
    print(f"📄 Report: {SYSTEM_MEMORY_DIR / 'OPS_HEALTH_REPORT.md'}")

    if issues:
        print("⚠️ Issues:")
        for i in issues:
            print(f" - {i}")
    else:
        print("✅ No major issues detected")


if __name__ == "__main__":
    main()
