"""Google Sheet = database (Products aur Orders tabs)."""
import json
import threading

import settings

LOCK = threading.RLock()
_client = None
_books = {}


def tab(name):
    global _client
    # Orders alag file mein ho to ORDERS_SHEET_ID, warna SHEET_ID
    key = (name == "Orders" and settings.optional("ORDERS_SHEET_ID")) or settings.get("SHEET_ID")
    if _client is None:
        import gspread
        secret = settings.optional("GOOGLE_SERVICE_ACCOUNT_JSON")  # Vercel par
        _client = (gspread.service_account_from_dict(json.loads(secret)) if secret else
                   gspread.service_account(filename=str(settings.BASE / "service_account.json")))
    if key not in _books:
        _books[key] = _client.open_by_key(key)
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
