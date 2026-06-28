# -*- coding: utf-8 -*-
# =========================================================
# TradingOS_Pro — System Memory Builder
#
# Purpose:
#   Creates a self-auditing memory layer for TradingOS_Pro.
#
# Outputs:
#   system_memory/INDEX.md
#   system_memory/ARCHITECTURE.md
#   system_memory/ORCHESTRATOR_MAP.md
#   system_memory/FILE_INVENTORY.md
#   system_memory/TASK_SCHEDULER.md
#   system_memory/SHORTCUTS.md
#   system_memory/DB_TABLES.md
#   system_memory/CHECKSUMS.json
#
# Run:
#   PYTHONPATH=. python system_memory/build_system_memory.py
# =========================================================

import os
import re
import sys
import json
import hashlib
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

SCAN_EXTENSIONS = {
    ".md",
    ".py",
    ".bat",
    ".ps1",
    ".sql",
    ".json",
    ".yaml",
    ".yml",
    ".ini",
    ".toml",
    ".env",
}

EXCLUDE_DIRS = {
    ".git",
    "__pycache__",
    ".pytest_cache",
    "venv",
    ".venv",
    "node_modules",
    "backups",
    "logs",
    "archive",
}

CRITICAL_FILES = [
    "core/orchestrator.py",
    "ingestion/upstox_ws_engine.py",
    "ingestion/upstox_orderflow_ws_engine.py",
    "intelligence/rank_signals.py",
    "intelligence/rank_signals_pro.py",
    "intelligence/signal_builder_pro.py",
    "intelligence/pro_rank_scheduler.py",
    "execution/paper_executor.py",
    "execution/exit_engine.py",
    "portfolio/risk_engine.py",
    "ui/alert_router.py",
]


def now_str():
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(PROJECT_ROOT)).replace("\\", "/")
    except Exception:
        return str(path)


def ensure_dirs():
    SYSTEM_MEMORY_DIR.mkdir(parents=True, exist_ok=True)


def write_text(path: Path, text: str):
    path.write_text(text, encoding="utf-8")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()

    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)

    return h.hexdigest()


def should_skip(path: Path) -> bool:
    parts = set(path.parts)

    for d in EXCLUDE_DIRS:
        if d in parts:
            return True

    return False


def scan_files():
    files = []

    for path in PROJECT_ROOT.rglob("*"):
        if not path.is_file():
            continue

        if should_skip(path):
            continue

        suffix = path.suffix.lower()

        if suffix in SCAN_EXTENSIONS:
            try:
                stat = path.stat()
                files.append({
                    "path": rel(path),
                    "ext": suffix,
                    "size": stat.st_size,
                    "modified": datetime.fromtimestamp(stat.st_mtime, IST).strftime("%Y-%m-%d %H:%M:%S"),
                    "sha256": sha256_file(path),
                })
            except Exception as e:
                files.append({
                    "path": rel(path),
                    "ext": suffix,
                    "size": None,
                    "modified": None,
                    "sha256": None,
                    "error": str(e),
                })

    return sorted(files, key=lambda x: x["path"])


def scan_markdown(files):
    return [f for f in files if f["ext"] == ".md"]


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


def collect_windows_tasks():
    cmd = (
        'powershell.exe -NoProfile -Command '
        '"Get-ScheduledTask | '
        'Where-Object {$_.TaskName -match \'Trading|NSE|EOD|FO|Upstox|Dhan|Backfill\'} | '
        'Select-Object TaskName,TaskPath,State | Format-Table -AutoSize"'
    )
    return run_cmd(cmd, timeout=60)


def collect_windows_tasks_verbose():
    cmd = (
        'powershell.exe -NoProfile -Command '
        '"Get-ScheduledTask | '
        'Where-Object {$_.TaskName -match \'Trading|NSE|EOD|FO|Upstox|Dhan|Backfill\'} | '
        'Format-List *"'
    )
    return run_cmd(cmd, timeout=90)


def collect_shortcuts():
    shortcut_dirs = [
        Path("/mnt/c/Users/user/Desktop"),
        Path("/mnt/c/Users/ATUL DESAI/Desktop"),
        Path("/mnt/c/Users/ATUL DESAI/OneDrive/Desktop"),
        Path("/mnt/c/Users/user/OneDrive/Desktop"),
    ]

    rows = []

    for d in shortcut_dirs:
        if not d.exists():
            continue

        for p in d.glob("*.lnk"):
            rows.append({
                "name": p.name,
                "path": str(p),
                "size": p.stat().st_size if p.exists() else None,
                "modified": datetime.fromtimestamp(p.stat().st_mtime, IST).strftime("%Y-%m-%d %H:%M:%S"),
            })

    return rows


def collect_db_tables():
    result = {
        "ok": False,
        "error": None,
        "schemas": [],
        "tables": [],
        "indexes": [],
    }

    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor()

        cur.execute("""
            SELECT schema_name
            FROM information_schema.schemata
            WHERE schema_name IN ('public', 'trading_os_pro')
            ORDER BY schema_name;
        """)
        result["schemas"] = [r[0] for r in cur.fetchall()]

        cur.execute("""
            SELECT
                table_schema,
                table_name
            FROM information_schema.tables
            WHERE table_schema IN ('public', 'trading_os_pro')
              AND table_type='BASE TABLE'
            ORDER BY table_schema, table_name;
        """)
        tables = cur.fetchall()

        table_rows = []

        for schema, table in tables:
            row = {
                "schema": schema,
                "table": table,
                "count": None,
                "latest_ts": None,
                "error": None,
            }

            try:
                cur.execute(f'SELECT COUNT(*) FROM "{schema}"."{table}";')
                row["count"] = cur.fetchone()[0]
            except Exception as e:
                row["error"] = f"count failed: {e}"
                conn.rollback()

            try:
                cur.execute("""
                    SELECT column_name
                    FROM information_schema.columns
                    WHERE table_schema=%s AND table_name=%s
                      AND column_name IN ('ts', 'updated_at', 'created_at', 'last_ts')
                    ORDER BY
                        CASE column_name
                            WHEN 'ts' THEN 1
                            WHEN 'updated_at' THEN 2
                            WHEN 'last_ts' THEN 3
                            WHEN 'created_at' THEN 4
                            ELSE 9
                        END
                    LIMIT 1;
                """, (schema, table))
                col = cur.fetchone()

                if col:
                    ts_col = col[0]
                    cur.execute(f'SELECT MAX("{ts_col}") FROM "{schema}"."{table}";')
                    row["latest_ts"] = str(cur.fetchone()[0])
            except Exception as e:
                row["error"] = (row["error"] or "") + f" latest_ts failed: {e}"
                conn.rollback()

            table_rows.append(row)

        result["tables"] = table_rows

        cur.execute("""
            SELECT
                schemaname,
                tablename,
                indexname,
                indexdef
            FROM pg_indexes
            WHERE schemaname IN ('public', 'trading_os_pro')
            ORDER BY schemaname, tablename, indexname;
        """)
        result["indexes"] = [
            {
                "schema": r[0],
                "table": r[1],
                "index": r[2],
                "def": r[3],
            }
            for r in cur.fetchall()
        ]

        cur.close()
        conn.close()

        result["ok"] = True

    except Exception as e:
        result["error"] = str(e)

    return result


def parse_orchestrator():
    path = PROJECT_ROOT / "core" / "orchestrator.py"

    info = {
        "exists": path.exists(),
        "daemon_workers": {},
        "scheduled_jobs": {},
        "error": None,
    }

    if not path.exists():
        return info

    text = path.read_text(encoding="utf-8", errors="ignore")

    try:
        daemon_block = re.search(
            r"DAEMON_WORKERS\s*=\s*\{(.*?)\n\}",
            text,
            flags=re.S,
        )

        if daemon_block:
            entries = re.findall(
                r'"([^"]+)"\s*:\s*"([^"]+)"',
                daemon_block.group(1),
            )
            info["daemon_workers"] = dict(entries)

        sched_block = re.search(
            r"SCHEDULED_JOBS\s*=\s*\{(.*?)\n\}",
            text,
            flags=re.S,
        )

        if sched_block:
            jobs = re.findall(
                r'"([^"]+)"\s*:\s*\{\s*"module"\s*:\s*"([^"]+)"',
                sched_block.group(1),
                flags=re.S,
            )
            info["scheduled_jobs"] = dict(jobs)

    except Exception as e:
        info["error"] = str(e)

    return info


def build_index(md_files):
    lines = [
        "# TradingOS_Pro System Memory Index",
        "",
        f"Generated: {now_str()}",
        "",
        "## Markdown Documents Found",
        "",
    ]

    if not md_files:
        lines.append("_No markdown files found._")
    else:
        for f in md_files:
            lines.append(f"- `{f['path']}` ({f['size']} bytes, modified {f['modified']})")

    lines += [
        "",
        "## Generated Memory Files",
        "",
        "- `ARCHITECTURE.md`",
        "- `ORCHESTRATOR_MAP.md`",
        "- `FILE_INVENTORY.md`",
        "- `TASK_SCHEDULER.md`",
        "- `SHORTCUTS.md`",
        "- `DB_TABLES.md`",
        "- `CHECKSUMS.json`",
        "",
    ]

    write_text(SYSTEM_MEMORY_DIR / "INDEX.md", "\n".join(lines))


def build_architecture_doc(orchestrator):
    lines = [
        "# TradingOS_Pro Architecture Memory",
        "",
        f"Generated: {now_str()}",
        "",
        "## Current Architecture Principle",
        "",
        "TradingOS_Pro uses a controlled modular architecture:",
        "",
        "- Windows controls scheduled/manual launch points.",
        "- WSL executes Python trading services.",
        "- PostgreSQL/TimescaleDB is the central data plane.",
        "- `core/orchestrator.py` controls intraday daemons and jobs.",
        "- Post-market/night jobs may be controlled by Windows Task Scheduler.",
        "",
        "## Live Trading Layer",
        "",
        "Expected live components:",
        "",
    ]

    for name, module in orchestrator.get("daemon_workers", {}).items():
        lines.append(f"- `{name}` → `{module}`")

    lines += [
        "",
        "## Scheduled Intraday Jobs",
        "",
    ]

    for name, module in orchestrator.get("scheduled_jobs", {}).items():
        lines.append(f"- `{name}` → `{module}`")

    lines += [
        "",
        "## Recommended Ownership",
        "",
        "| Area | Owner | Notes |",
        "|---|---|---|",
        "| Intraday live trading | `core/orchestrator.py` | WebSockets, ranking, signals, execution |",
        "| Post-market EOD / NSE FO | Windows Task Scheduler / future `batch/night_orchestrator.py` | Keep separate from live engine |",
        "| Data persistence | PostgreSQL / TimescaleDB | Shared truth |",
        "| Alerts | Telegram via `infra.telegram_alerts` | Centralized monitoring |",
        "| Dashboard | Streamlit/dashboard modules | Visual command center |",
        "",
    ]

    write_text(SYSTEM_MEMORY_DIR / "ARCHITECTURE.md", "\n".join(lines))


def build_orchestrator_map(orchestrator):
    lines = [
        "# Orchestrator Map",
        "",
        f"Generated: {now_str()}",
        "",
        "## Daemon Workers",
        "",
    ]

    if orchestrator["daemon_workers"]:
        for name, module in orchestrator["daemon_workers"].items():
            lines.append(f"- `{name}` → `{module}`")
    else:
        lines.append("_No daemon workers parsed._")

    lines += [
        "",
        "## Scheduled Jobs",
        "",
    ]

    if orchestrator["scheduled_jobs"]:
        for name, module in orchestrator["scheduled_jobs"].items():
            lines.append(f"- `{name}` → `{module}`")
    else:
        lines.append("_No scheduled jobs parsed._")

    if orchestrator.get("error"):
        lines += ["", "## Parse Error", "", f"`{orchestrator['error']}`"]

    write_text(SYSTEM_MEMORY_DIR / "ORCHESTRATOR_MAP.md", "\n".join(lines))


def build_file_inventory(files):
    lines = [
        "# File Inventory",
        "",
        f"Generated: {now_str()}",
        "",
        "| File | Type | Size | Modified | SHA256 |",
        "|---|---:|---:|---|---|",
    ]

    for f in files:
        sha = f.get("sha256") or ""
        sha_short = sha[:12] if sha else ""
        lines.append(
            f"| `{f['path']}` | `{f['ext']}` | {f.get('size')} | {f.get('modified')} | `{sha_short}` |"
        )

    write_text(SYSTEM_MEMORY_DIR / "FILE_INVENTORY.md", "\n".join(lines))


def build_task_scheduler_doc(tasks, verbose):
    lines = [
        "# Windows Task Scheduler Inventory",
        "",
        f"Generated: {now_str()}",
        "",
        "## Matching Tasks",
        "",
        "```text",
        tasks["stdout"] if tasks["stdout"] else "(no matching tasks or command failed)",
        "```",
        "",
        "## Errors",
        "",
        "```text",
        tasks["stderr"] if tasks["stderr"] else "(none)",
        "```",
        "",
        "## Verbose Dump",
        "",
        "```text",
        verbose["stdout"][:20000] if verbose["stdout"] else "(no verbose output)",
        "```",
    ]

    write_text(SYSTEM_MEMORY_DIR / "TASK_SCHEDULER.md", "\n".join(lines))


def build_shortcuts_doc(shortcuts):
    lines = [
        "# Windows Shortcut Inventory",
        "",
        f"Generated: {now_str()}",
        "",
        "| Name | Path | Size | Modified |",
        "|---|---|---:|---|",
    ]

    if not shortcuts:
        lines.append("| _none found_ | | | |")
    else:
        for s in shortcuts:
            lines.append(
                f"| `{s['name']}` | `{s['path']}` | {s['size']} | {s['modified']} |"
            )

    write_text(SYSTEM_MEMORY_DIR / "SHORTCUTS.md", "\n".join(lines))


def build_db_doc(db):
    lines = [
        "# Database Tables Memory",
        "",
        f"Generated: {now_str()}",
        "",
    ]

    if not db["ok"]:
        lines += [
            "## DB Connection Failed",
            "",
            f"`{db['error']}`",
        ]
        write_text(SYSTEM_MEMORY_DIR / "DB_TABLES.md", "\n".join(lines))
        return

    lines += [
        "## Schemas",
        "",
    ]

    for s in db["schemas"]:
        lines.append(f"- `{s}`")

    lines += [
        "",
        "## Tables",
        "",
        "| Schema | Table | Rows | Latest Timestamp | Notes |",
        "|---|---|---:|---|---|",
    ]

    for t in db["tables"]:
        lines.append(
            f"| `{t['schema']}` | `{t['table']}` | {t['count']} | {t['latest_ts']} | {t['error'] or ''} |"
        )

    lines += [
        "",
        "## Indexes",
        "",
    ]

    for idx in db["indexes"]:
        lines.append(f"- `{idx['schema']}.{idx['table']}` → `{idx['index']}`")

    write_text(SYSTEM_MEMORY_DIR / "DB_TABLES.md", "\n".join(lines))


def build_checksums(files):
    data = {
        "generated_at": now_str(),
        "project_root": str(PROJECT_ROOT),
        "critical_files": {},
        "all_files": {},
    }

    file_map = {f["path"]: f for f in files}

    for cf in CRITICAL_FILES:
        p = PROJECT_ROOT / cf
        if p.exists():
            data["critical_files"][cf] = {
                "sha256": sha256_file(p),
                "size": p.stat().st_size,
                "modified": datetime.fromtimestamp(p.stat().st_mtime, IST).strftime("%Y-%m-%d %H:%M:%S"),
            }
        else:
            data["critical_files"][cf] = {
                "missing": True,
            }

    for f in files:
        data["all_files"][f["path"]] = {
            "sha256": f.get("sha256"),
            "size": f.get("size"),
            "modified": f.get("modified"),
        }

    (SYSTEM_MEMORY_DIR / "CHECKSUMS.json").write_text(
        json.dumps(data, indent=2),
        encoding="utf-8",
    )


def main():
    print("🧠 Building TradingOS System Memory...")
    ensure_dirs()

    print("📂 Scanning files...")
    files = scan_files()
    md_files = scan_markdown(files)

    print("🧭 Parsing orchestrator...")
    orchestrator = parse_orchestrator()

    print("🪟 Collecting Windows scheduled tasks...")
    tasks = collect_windows_tasks()
    verbose_tasks = collect_windows_tasks_verbose()

    print("🔗 Collecting shortcuts...")
    shortcuts = collect_shortcuts()

    print("🗄 Collecting DB schema/tables...")
    db = collect_db_tables()

    print("📝 Writing memory files...")
    build_index(md_files)
    build_architecture_doc(orchestrator)
    build_orchestrator_map(orchestrator)
    build_file_inventory(files)
    build_task_scheduler_doc(tasks, verbose_tasks)
    build_shortcuts_doc(shortcuts)
    build_db_doc(db)
    build_checksums(files)

    print("✅ System memory build complete")
    print(f"📁 Output: {SYSTEM_MEMORY_DIR}")


if __name__ == "__main__":
    main()
