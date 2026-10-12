from functools import lru_cache
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@lru_cache(maxsize=1)
def load_config():
    path = PROJECT_ROOT / "configs" / "capture.yaml"
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def raw_dir(cfg):
    return PROJECT_ROOT / cfg["paths"]["raw_dir"]


def processed_dir(cfg):
    return PROJECT_ROOT / cfg["paths"]["processed_dir"]
