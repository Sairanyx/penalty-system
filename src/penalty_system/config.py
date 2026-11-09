"""Small config and data-path helpers shared by command-line scripts."""

import os
from functools import lru_cache
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIGS = PROJECT_ROOT / "configs"


def _data_root() -> Path:
    configured = os.getenv("DATA_DIR")
    if not configured:
        env_file = PROJECT_ROOT / ".env"
        if env_file.exists():
            for line in env_file.read_text(encoding="utf-8").splitlines():
                key, separator, value = line.partition("=")
                if separator and key.strip() == "DATA_DIR":
                    configured = value.strip().strip("\"'")
                    break
    return Path(configured).expanduser() if configured else PROJECT_ROOT


@lru_cache(maxsize=None)
def load_config(name: str) -> dict:
    path = CONFIGS / f"{name}.yaml"
    with path.open(encoding="utf-8") as stream:
        return yaml.safe_load(stream) or {}


def raw_dir() -> Path:
    return _data_root() / "data" / "raw"


def processed_dir() -> Path:
    return _data_root() / "data" / "processed"
