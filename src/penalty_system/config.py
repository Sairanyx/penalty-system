import os
from functools import lru_cache
from pathlib import Path

import yaml
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


@lru_cache(maxsize=1)
def load_config():
    path = PROJECT_ROOT / "configs" / "capture.yaml"
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def data_root():
    """Where data/ lives: DATA_DIR from .env if set, else the repo folder."""
    return Path(os.getenv("DATA_DIR") or PROJECT_ROOT)


def raw_dir(cfg):
    return data_root() / cfg["paths"]["raw_dir"]


def processed_dir(cfg):
    return data_root() / cfg["paths"]["processed_dir"]


def camera_urls(cfg, only=None):
    """{cam_id: rtsp url} for every camera in capture.yaml, or only the ones in `only`."""
    cam = cfg["camera"]
    password = os.getenv(cam["password_env"])
    if not password:
        raise RuntimeError(f"{cam['password_env']} is not set. Put it in .env file that stays on your machine gitignored")

    cams = cfg["cameras"]
    if only:
        unknown = [c for c in only if c not in cams]
        if unknown:
            raise RuntimeError(f"unknown camera(s): {', '.join(unknown)}")
        cams = {c: cams[c] for c in only}

    # password used as is: fine for ours, but @ : / in a password would break the url
    return {c: f"rtsp://{cam['user']}:{password}@{v['ip']}:{cam['port']}/{cam['stream']}"
            for c, v in cams.items()}

