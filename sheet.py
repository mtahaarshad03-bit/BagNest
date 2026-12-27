"""Google Sheet = database (Products aur Orders tabs)."""
import base64
import json
import os
import threading

import settings

LOCK = threading.RLock()
_client = None
_books = {}


def load_key(secret):
    """Vercel wali value se key nikalta hai. Key kabhi print nahi hoti."""
    text = secret
    if "{" not in text:
        try:
            text = base64.b64decode(text).decode("utf-8-sig")
        except Exception:
            pass
    start, end = text.find("{"), text.rfind("}")
    try:
        info = json.loads(text[start:end + 1]) if 0 <= start < end else None
    except ValueError:
        info = None
    if not isinstance(info, dict) or "private_key" not in info:
        raise RuntimeError(
            f"KEY GHALAT HAI: length={len(secret)}, pehla character={secret[:1]!r}, "
            f"brace {{ mila={start >= 0}, brace }} mila={end >= 0}"
        )
    return info


def client():
    global _client
    if _client is None:
        import gspread
        # Vercel par key Environment Variable se, computer par service_account.json se
        secret = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
        if secret:
            _client = gspread.service_account_from_dict(load_key(secret))
        else:
            _client = gspread.service_account(filename=str(settings.BASE / "service_account.json"))
    return _client


def tab(name):
    # Orders alag file mein ho to ORDERS_SHEET_ID, warna SHEET_ID
    orders_id = os.environ.get("ORDERS_SHEET_ID") or settings.CFG.get("ORDERS_SHEET_ID")
    key = (name == "Orders" and orders_id) or settings.get("SHEET_ID")
    if key not in _books:
        _books[key] = client().open_by_key(key)
    return _books[key].worksheet(name)


def rows(name):
    return tab(name).get_all_records(numericise_ignore=["all"])


def add(name, data):
    ws = tab(name)
    head = ws.row_values(1)
    ws.append_row([data.get(h, "") for h in head], value_input_option="RAW", table_range="A1")


def _find(name, key, value):
    for number, row in enumerate(rows(name), start=2):
        if str(row.get(key)) == str(value):
            return number, row
    raise ValueError(f"{value} sheet mein nahi mila")


def find(name, key, value):
    return _find(name, key, value)[1]


def update(name, key, value, changes):
    with LOCK:
        number, _ = _find(name, key, value)
        ws = tab(name)
        head = ws.row_values(1)
        for column, new in changes.items():
            if column in head:
                ws.update_cell(number, head.index(column) + 1, new)


def delete(name, key, value):
    with LOCK:
        number, _ = _find(name, key, value)
        tab(name).delete_rows(number)
