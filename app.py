"""BagNest backend. Chalane ke liye:  python app.py
   Sheet ke New products ki listing:  python app.py new
   Setup check karne ke liye:         python app.py check"""
import hmac
import re
import secrets
import sys
import time
from datetime import datetime
from html import escape

from flask import Flask, jsonify, redirect, request, send_from_directory

import agent
import emails
import settings
import sheet

app = Flask(__name__, static_folder=None)
WEB = settings.BASE / "public"
# Email ke Confirm button ka address. PUBLIC_URL na ho to online website wala.
ADDRESS = settings.optional("PUBLIC_URL", "https://bag-nest.vercel.app").rstrip("/")


class BadRequest(Exception):
    pass


@app.after_request
def cors(response):
    # index.html ko seedha file se kholne par bhi chale
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    response.headers["Access-Control-Allow-Private-Network"] = "true"
    return response


@app.errorhandler(BadRequest)
def bad_request(error):
    return jsonify(error=str(error)), 400


def body():
    return request.get_json(silent=True) or {}


def code_ok(data):
    return hmac.compare_digest(str(data.get("code", "")).encode(), settings.get("SELLER_CODE").encode())


def seller():
    data = body()
    if not code_ok(data):
        raise BadRequest("Wrong seller code")
    return data


def price_of(value):
    return int(float(re.sub(r"[^0-9.]", "", str(value)).strip(".") or 0))


def approved():
    # sheet se "Rs 4,500" aata hai, website ko sirf number chahiye
    return [{**p, "price": price_of(p.get("price"))}
            for p in sheet.rows("Products") if p.get("status") == "Approved" and p.get("id")]


# ---------- Website files ----------
@app.get("/")
def home():
    return redirect("/index.html")


@app.get("/index.html")
def index():
    return send_from_directory(WEB, "index.html")


@app.get("/images/<path:name>")
def images(name):
    return send_from_directory(WEB / "images", name)


# ---------- Seller Studio ----------
@app.post("/login")
def login():
    return jsonify(ok=code_ok(body()))


@app.post("/generate")
def generate():
    data = seller()
    row = {k: str(data.get(k, "")).strip() for k in agent.FACT_KEYS + ["image"]}
    if not row["product_name"] or not row["category"]:
        raise BadRequest("Name and category are required")
    row["price"] = price_of(row["price"])
    row["id"] = "W" + str(time.time_ns())[-9:-3]
    row.update(agent.make_listing(row))
    sheet.add("Products", row)
    return jsonify(row)


@app.post("/approve")
def approve():
    data = seller()
    changes = {k: str(data[k]) for k in ("title", "description", "bullets", "caption", "image") if data.get(k)}
    changes["status"] = "Approved"
    sheet.update("Products", "id", data.get("id"), changes)
    return jsonify(ok=True)


@app.post("/delete")
def delete():
    data = seller()
    sheet.delete("Products", "id", data.get("id"))
    return jsonify(ok=True)


# ---------- Store ----------
@app.get("/products")
def products():
    return jsonify(approved())


def place_order(data):
    """Website aur WhatsApp dono isi se order save karte hain."""
    name = str(data.get("name", "")).strip()[:80]
    phone = str(data.get("phone", "")).strip()
    email = str(data.get("email", "")).strip()[:100]
    address = str(data.get("address", "")).strip()[:250]
    if not (name and address and re.fullmatch(r"03\d{9}", phone)
            and re.fullmatch(r"[^\s@,;]+@[^\s@,;]+\.[^\s@,;]+", email)):
        raise BadRequest("Customer details are not valid")

    catalogue = {str(p["id"]): p for p in approved()}
    lines = []
    for item in data.get("items") or []:
        product = catalogue.get(str(item.get("id")))
        qty = item.get("qty")
        if not product or not isinstance(qty, int) or not 1 <= qty <= 20:
            raise BadRequest("Invalid item in cart")
        price = price_of(product["price"])  # qeemat sheet se, website se nahi
        lines.append({"title": str(product.get("title") or product.get("product_name")),
                      "qty": qty, "price": price, "amount": qty * price})
    if not lines:
        raise BadRequest("Cart is empty")

    new = {
        "order_no": "BN-" + str(int(time.time() * 1000))[-8:],
        "date": datetime.now().strftime("%d/%m/%Y, %H:%M:%S"),
        "name": name, "phone": phone, "email": email, "address": address,
        "items": "\n".join(f"• {l['qty']} x {l['title']}" for l in lines),
        "total": sum(l["amount"] for l in lines),
        "payment": "Cash on delivery", "status": "New",
    }
    token = secrets.token_urlsafe(16)
    sheet.add("Orders", {**new, "token": token})
    new["lines"] = lines
    emails.order_emails(new, f"{ADDRESS}/confirm?order_no={new['order_no']}&token={token}")
    return new


@app.post("/order")
def order():
    return jsonify(place_order(body()))


@app.get("/confirm")
def confirm():
    number = request.args.get("order_no", "")
    token = request.args.get("token", "")
    try:
        row = sheet.find("Orders", "order_no", number)
    except ValueError:
        row = {}
    if not token or not hmac.compare_digest(str(row.get("token", "")).encode(), token.encode()):
        message = "Invalid link"
    elif row.get("status") == "New":
        sheet.update("Orders", "order_no", number, {"status": "Confirmed"})
        message = "Order confirmed"
    else:
        message = f"No change. Order is already {row.get('status')}"
    return (f'<body style="background:#17130f;color:#fff;font-family:Arial;text-align:center;padding:60px">'
            f'<h1 style="color:#e3b85c">{escape(message)}</h1><p>{escape(number)}</p></body>')


# ---------- Chatbot ----------
@app.post("/chat")
def chat():
    data = body()
    message = str(data.get("message", ""))[:300]
    return jsonify(reply=agent.chat(message, list(data.get("history") or []), approved()))


def process_new():
    """Listing agent: sheet ke New products."""
    new = [p for p in sheet.rows("Products") if p.get("status") == "New" and p.get("id")]
    print(len(new), "new product(s)")
    for product in new:
        print(product["id"], product.get("product_name"))
        sheet.update("Products", "id", product["id"], agent.make_listing(product))


def check():
    print("Sheet...", len(sheet.rows("Products")), "products,", len(sheet.rows("Orders")), "orders")
    print("Gemini...", agent.ask("Reply with the single word OK", as_json=False))
    emails.send(settings.get("OWNER_EMAIL"), "BagNest test", "<p>Email chal rahi hai.</p>")
    print("Email... bhej di, inbox check karein")


# ---------- Extra files: seller code recovery aur WhatsApp ----------
import passcode
import whatsapp_bot

code_ok = passcode.code_ok  # ab code sheet se check hota hai
passcode.register(app)
whatsapp_bot.register(app, approved, place_order)


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "new":
        process_new()
    elif command == "check":
        check()
    else:
        print("BagNest chal raha hai: http://127.0.0.1:5000")
        app.run(host="127.0.0.1", port=5000)
