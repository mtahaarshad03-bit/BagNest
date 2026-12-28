"""Seller code badalna aur bhool jane par recover karna.
Naya code Google Sheet ke "Settings" tab mein hash (khufia shakal) mein save hota hai.
Jab tak wahan kuch nahi, SELLER_CODE wala purana code chalta hai."""
import hashlib
import hmac
import secrets
import time

from flask import jsonify, request, send_from_directory

import emails
import settings
import sheet


class Problem(Exception):
    pass


def _tab():
    try:
        return sheet.tab("Settings")
    except Exception as error:
        if type(error).__name__ == "WorksheetNotFound":
            return None
        raise  # sheet ka koi aur masla ho to purana code wapas chalu na ho


def read():
    ws = _tab()
    if ws is None:
        return {}
    return {r[0]: (r[1] if len(r) > 1 else "") for r in ws.get_all_values()[1:] if r}


def write(values):
    ws = _tab()
    if ws is None:
        raise Problem('Please add a "Settings" tab to your Google Sheet (A1: key, B1: value).')
    keys = [r[0] if r else "" for r in ws.get_all_values()]
    for key, value in values.items():
        if key in keys:
            ws.update_cell(keys.index(key) + 1, 2, value)
        else:
            ws.append_row([key, value], value_input_option="RAW", table_range="A1")
            keys.append(key)


def scramble(text, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", text.encode(), salt.encode(), 100_000).hex()
    return f"{salt}${digest}"


def matches(text, stored):
    salt = stored.split("$")[0]
    return hmac.compare_digest(scramble(text, salt).encode(), stored.encode())


def code_ok(data):
    code = str(data.get("code", ""))
    stored = read().get("code_hash")
    if stored:
        return matches(code, stored)
    return hmac.compare_digest(code.encode(), settings.get("SELLER_CODE").encode())


def set_code(new):
    if len(new) < 8:
        raise Problem("Your new code must be at least 8 characters long.")
    write({"code_hash": scramble(new), "otp": "", "otp_exp": "0"})


def register(app):
    def body():
        return request.get_json(silent=True) or {}

    @app.errorhandler(Problem)
    def problem(error):
        return jsonify(error=str(error)), 400

    @app.get("/extras.js")
    def extras_js():
        folder = settings.BASE / "public"  # purane folder mein iska naam "web" hai
        return send_from_directory(folder if folder.exists() else settings.BASE / "web", "extras.js")

    @app.post("/code/forgot")
    def forgot():
        now = int(time.time())
        if now - int(read().get("otp_sent") or 0) < 60:
            raise Problem("Please wait one minute before requesting another code.")
        otp = f"{secrets.randbelow(1_000_000):06d}"
        write({"otp": scramble(otp), "otp_exp": str(now + 600), "otp_tries": "0", "otp_sent": str(now)})
        emails.send(settings.get("OWNER_EMAIL"), "BagNest: Seller code reset",
                    emails.page("Seller code reset", "Valid for 10 minutes",
                                f'<p style="font-size:34px;letter-spacing:8px;text-align:center"><b>{otp}</b></p>'
                                "<p>If you did not request this, you can safely ignore this email.</p>"))
        return jsonify(ok=True)

    @app.post("/code/reset")
    def reset():
        data, saved = body(), read()
        tries = int(saved.get("otp_tries") or 0)
        if not saved.get("otp") or time.time() > int(saved.get("otp_exp") or 0) or tries >= 5:
            raise Problem("This verification code has expired. Please request a new one.")
        write({"otp_tries": str(tries + 1)})
        if not matches(str(data.get("otp", "")).strip(), saved["otp"]):
            raise Problem("The verification code is incorrect.")
        set_code(str(data.get("new", "")))
        return jsonify(ok=True)

    @app.post("/code/change")
    def change():
        data = body()
        if not code_ok(data):
            raise Problem("Your current code is incorrect.")
        set_code(str(data.get("new", "")))
        return jsonify(ok=True)
