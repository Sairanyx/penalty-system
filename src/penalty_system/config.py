""" This config is to load the YAML config files from folder configs
wherever the script is run from."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]   # this means this file and up 2 folders so the repo root
CONFIGS = ROOT / "configs"

def load_config(name):
    """Loads configs/...yaml and returns it as a dict"""
    with open(CONFIGS / f"{name}.yaml") as f:
        return yaml.safe_load(f)