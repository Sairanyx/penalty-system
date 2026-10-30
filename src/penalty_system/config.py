"""Loads the YAML files in configs/ and the settings in .env from wherever a script is run."""

import os
from functools import lru_cache
from pathlib import Path

import yaml
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]   # this file and up 2 folders = repo root
CONFIGS = PROJECT_ROOT / "configs"
load_dotenv(PROJECT_ROOT / ".env")


@lru_cache(maxsize=None) # remembers each file after the first read until the program ends
def load_config(name="capture"):
    """This function reads configs/<name>.yaml and gives back a dict, e.g. load_config("markers")."""
    path = CONFIGS / (name + ".yaml")
    if not path.exists():
        raise FileNotFoundError(f"No file {name}.yaml in {CONFIGS}. Maybe check the spelling.")
    with open(path, encoding="utf-8") as f: # this opens the file and closes it again by itself once done
        data = yaml.safe_load(f)
    return data


def data_root():
    """Where data/ lives: DATA_DIR from .env if set, else the repo folder."""
    data_dir = os.getenv("DATA_DIR") # looks at the environment and .env is loaded on it from line 12
    if data_dir:
        return Path(data_dir) # it will return this if set 
    return PROJECT_ROOT # if not it will return the default set on line 10 in this script


def raw_dir(cfg):
    return data_root() / cfg["paths"]["raw_dir"]


def processed_dir(cfg):
    return data_root() / cfg["paths"]["processed_dir"]


def camera_urls(cfg, only=None):
    """{cam_id: rtsp url} for every camera in capture.yaml, or only the ones in `only`."""
    cam = cfg["camera"]
    password = os.getenv(cam["password_env"])
    if not password:
        raise RuntimeError(f"{cam['password_env']} is not set. Put it in .env")

    cams = cfg["cameras"]
    if only:
        unknown = [c for c in only if c not in cams]
        if unknown:
            raise RuntimeError(f"unknown camera(s): {', '.join(unknown)}")
        cams = {c: cams[c] for c in only}

    # password used as is: fine for ours, but @ : / in a password would break the url
    return {c: f"rtsp://{cam['user']}:{password}@{v['ip']}:{cam['port']}/{cam['stream']}"
            for c, v in cams.items()}
