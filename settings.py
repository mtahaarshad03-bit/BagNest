"""Settings: laptop par config.txt se, Vercel par Environment Variables se."""
import os
from pathlib import Path

BASE = Path(__file__).parent
CFG = {}
CONFIG = BASE / "config.txt"
if CONFIG.exists():
    for line in CONFIG.read_text(encoding="utf-8-sig").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            CFG[key.strip()] = value.strip()


def optional(key, default=""):
    return os.environ.get(key) or CFG.get(key) or default


def get(key):
    value = optional(key)
    if not value:
        raise RuntimeError(f"{key} set nahi hai (config.txt ya Vercel Environment Variables)")
    return value
