
"""Vercel Environment Variables aur local config.txt se settings parhta hai."""

import os
from pathlib import Path

BASE = Path(__file__).resolve().parent
CFG = {}

# Local development ke liye config.txt optional rakho.
config_file = BASE / "config.txt"

if config_file.exists():
    for line in config_file.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()

        if "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            CFG[key.strip()] = value.strip()


def get(key):
    # Vercel Environment Variables ko priority do.
    value = os.environ.get(key) or CFG.get(key, "")

    if not value:
        raise RuntimeError(
            f"Required configuration missing: {key}"
        )

    return value
