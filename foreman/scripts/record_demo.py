"""Record the running stack's answers into frontend/src/demo/recording.json.

The recorded demo (VITE_DEMO_MODE=true) replays this file, so it shows a real run: real plan, tool
calls, approval, trace spans and numbers, with no backend behind it.

    uv run python scripts/record_demo.py            # needs the stack up and at least one task
    uv run python scripts/record_demo.py --task <id> --task <id>   # only these tasks

Everything is read-only: GET endpoints, plus (with --task) the rows behind the stats. Provider error
text is removed, because it carries account ids and billing details. The file is scanned for the secrets in .env before it is
written; if one appears the script stops and writes nothing.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from packages.orchestrator.memory.db import create_all
from packages.orchestrator.memory.persistent import (
    ApprovalRow,
    LLMCallRow,
    TaskRow,
    TaskStore,
    ToolInvocationRow,
)
from packages.shared.config import get_settings

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "frontend" / "src" / "demo" / "recording.json"
SECRET_WORDS = ("KEY", "SECRET", "TOKEN", "PASSWORD")
PROVIDER_ERROR = re.compile(r"(chain exhausted for role '[^']*').*", re.DOTALL)
ACCOUNT_ID = re.compile(r"\borg_[A-Za-z0-9]+")


def redact(value: Any) -> Any:
    """Drops raw model-provider errors and account ids; everything else stays as recorded."""
    if isinstance(value, str):
        value = PROVIDER_ERROR.sub(r"\1 (provider details removed)", value)
        return ACCOUNT_ID.sub("org_removed", value)
    if isinstance(value, list):
        return [redact(v) for v in value]
    if isinstance(value, dict):
        return {k: redact(v) for k, v in value.items()}
    return value


def stats_for(task_ids: set[str], database_url: str) -> dict[str, Any]:
    """The API's own stats, computed over the recorded tasks only (on an in-memory copy)."""
    source = sessionmaker(bind=create_engine(database_url))
    memory = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    create_all(memory)
    copy = sessionmaker(bind=memory, expire_on_commit=False)
    with source() as src, copy() as dst:
        for row, key in (
            (TaskRow, TaskRow.id),
            (LLMCallRow, LLMCallRow.task_id),
            (ToolInvocationRow, ToolInvocationRow.task_id),
            (ApprovalRow, ApprovalRow.task_id),
        ):
            for found in src.scalars(select(row).where(key.in_(task_ids))):
                names = [a.key for a in row.__mapper__.column_attrs]
                dst.add(row(**{n: getattr(found, n) for n in names}))
            dst.flush()
        dst.commit()
    return {**TaskStore(copy).stats(days=3650), "last_eval": None}


def env_secrets() -> list[str]:
    found: list[str] = []
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        name, sep, value = line.partition("=")
        value = value.strip().strip("\"'")
        if sep and len(value) >= 8 and any(w in name.upper() for w in SECRET_WORDS):
            found.append(value)
    return found


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", action="append", help="task id to record (default: all listed)")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]

    s = get_settings()
    c = httpx.Client(base_url=s.api_base_url, headers={"X-API-Key": s.api_key}, timeout=120)

    def get(path: str, **params: Any) -> Any:
        r = c.get(path, params=params)
        r.raise_for_status()
        return r.json()

    listed = get("/v1/tasks", limit=100)
    wanted = set(args.task or [t["task_id"] for t in listed])
    tasks = [t for t in listed if t["task_id"] in wanted]
    if not tasks:
        print("no tasks to record; run `uv run python scripts/demo.py` first")
        return 1

    rec: dict[str, Any] = {
        "recorded_at": dt.datetime.now(dt.UTC).isoformat(),
        "tasks": tasks,
        "task": {},
        "trace": {},
        "checkpoints": {},
    }
    for t in tasks:
        tid = t["task_id"]
        rec["task"][tid] = get(f"/v1/tasks/{tid}")
        rec["trace"][tid] = get(f"/v1/tasks/{tid}/trace")
        rec["checkpoints"][tid] = get(f"/v1/tasks/{tid}/checkpoints")
        print(f"  {tid}  {t['status']:<18} {rec['trace'][tid]['span_count']} spans")

    rec["approvals"] = [
        a for a in get("/v1/approvals", status="", limit=500) if a["task_id"] in wanted
    ]
    rec["outbox"] = [o for o in get("/v1/outbox", limit=200) if o.get("task_id") in wanted]
    users = sorted({t["user_id"] for t in rec["task"].values()})
    rec["memory_users"] = [u for u in get("/v1/memory/users") if u["user_id"] in users]
    rec["memories"] = {u: get(f"/v1/memory/users/{u}") for u in users}
    if args.task:
        rec["stats"] = {"3650": stats_for(wanted, s.database_url)}
    else:
        rec["stats"] = {str(d): get("/v1/stats", days=d) for d in (1, 7, 30)}
    rec = redact(rec)

    text = json.dumps(rec, ensure_ascii=False, separators=(",", ":"))
    leaked = [v[:4] + "…" for v in env_secrets() if v in text]
    if leaked:
        print(f"refusing to write: a secret from .env appears in the recording ({leaked})")
        return 2
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} ({len(text) / 1024:.0f} KB, {len(tasks)} tasks)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
