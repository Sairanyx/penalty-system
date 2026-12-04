"""Load project YAML settings and resolve data paths for scripts."""

import os
from functools import lru_cache
from pathlib import Path

import yaml
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIGS = PROJECT_ROOT / "configs"
load_dotenv(PROJECT_ROOT / ".env")
os.environ.setdefault("QT_LOGGING_RULES", "*=false")   # hide Qt's font and wayland warnings when an OpenCV window opens


@lru_cache(maxsize=None)
def load_config(name: str = "capture") -> dict:
    """Load a YAML file from configs/, defaulting to capture.yaml."""
    path = CONFIGS / f"{name}.yaml"
    with path.open(encoding="utf-8") as stream:
        return yaml.safe_load(stream) or {}


def data_root() -> Path:
    """Return the folder containing data/, using DATA_DIR when configured."""
    return Path(os.getenv("DATA_DIR") or PROJECT_ROOT).expanduser()


def raw_dir(cfg: dict | None = None) -> Path:
    """Return the raw-data folder, accepting the project config when available."""
    relative = (cfg or {}).get("paths", {}).get("raw_dir", "data/raw")
    return data_root() / relative


def processed_dir(cfg: dict | None = None) -> Path:
    """Return the processed-data folder, accepting the project config when available."""
    relative = (cfg or {}).get("paths", {}).get("processed_dir", "data/processed")
    return data_root() / relative


def camera_urls(cfg: dict, only: list[str] | None = None) -> dict[str, str]:
    """Build RTSP URLs for configured cameras, optionally selecting camera IDs."""
    camera = cfg["camera"]
    password = os.getenv(camera["password_env"])
    if not password:
        raise RuntimeError(f"{camera['password_env']} is not set. Put it in .env")

    cameras = cfg["cameras"]
    if only:
        unknown = [name for name in only if name not in cameras]
        if unknown:
            raise RuntimeError(f"unknown camera(s): {', '.join(unknown)}")
        cameras = {name: cameras[name] for name in only}

    return {
        name: f"rtsp://{camera['user']}:{password}@{details['ip']}:{camera['port']}/{camera['stream']}"
        for name, details in cameras.items()
    }
