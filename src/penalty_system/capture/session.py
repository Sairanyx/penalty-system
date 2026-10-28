"""Session folder names and session.yaml."""

from datetime import date
from pathlib import Path

import yaml


def next_session_name(raw_dir: Path, suffix: str = "") -> str:
    """<YYYY-MM-DD>_s<NN>[_<suffix>]; NN counts the sessions of today."""
    today = date.today().isoformat()
    n = 1
    if raw_dir.is_dir():
        n += sum(1 for p in raw_dir.iterdir() if p.is_dir() and p.name.startswith(today + "_s"))
    return f"{today}_s{n:02d}" + (f"_{suffix}" if suffix else "")


def read_session(session_dir: Path) -> dict:
    p = session_dir / "session.yaml"
    if not p.exists():
        return {}
    with open(p, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def write_session(session_dir: Path, data: dict) -> None:
    with open(session_dir / "session.yaml", "w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, sort_keys=False, allow_unicode=True)


def update_session(session_dir: Path, **fields) -> dict:
    data = read_session(session_dir)
    data.update(fields)
    write_session(session_dir, data)
    return data
