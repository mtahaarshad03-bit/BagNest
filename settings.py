"""config.txt se settings parhta hai."""
from pathlib import Path

BASE = Path(__file__).parent
CFG = {}
for line in (BASE / "config.txt").read_text(encoding="utf-8-sig").splitlines():
    if "=" in line and not line.lstrip().startswith("#"):
        key, value = line.split("=", 1)
        CFG[key.strip()] = value.strip()


def get(key):
    value = CFG.get(key, "")
    if not value:
        raise RuntimeError(f"config.txt mein {key} khali hai")
    return value
