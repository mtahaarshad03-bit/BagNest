"""WhatsApp agent: customer support + order lena.
Order ke steps code chalata hai (taake ghalti na ho), baqi sawalon ka jawab AI agent deta hai."""
import hashlib
import hmac
import json
import re
import threading
import time

import requests
from flask import request

import agent
import passcode
import settings

GRAPH = "https://graph.facebook.com/v27.0"
SEEN = []      # Meta aik message dobara bheje to do jawab na jayein
CHATS = {}     # har number ki baat cheet
LOCK = threading.Lock()
EMAIL = r"[^\s@,;]+@[^\s@,;]+\.[^\s@,;]+"
LINE = "━━━━━━━━━━━━━━"


# ---------- WhatsApp message ke format ----------
def text(body):
    return {"type": "text", "text": {"body": body[:4000]}}


def buttons(body, choices):
    """Zyada se zyada 3 buttons."""
    return {"type": "interactive", "interactive": {
        "type": "button", "body": {"text": body[:1024]},
        "action": {"buttons": [{"type": "reply", "reply": {"id": i, "title": t[:20]}} for i, t in choices]}}}


def product_list(products, page=0):
    """WhatsApp list mein 10 se zyada rows nahi ho sakti."""
    if not products:
        return text("Sorry, there are no products available right now.")
    start = page * 9 if page * 9 < len(products) else 0
    chunk = products[start:start + 9]
    rows = [{"id": f"p:{p['id']}", "title": name_of(p)[:24], "description": f"Rs {p['price']:,}"}
            for p in chunk]
    if len(products) > 9:
        rows.append({"id": f"page:{start // 9 + 1}", "title": "More products ➡️"})
    return {"type": "interactive", "interactive": {
        "type": "list",
        "body": {"text": "🛍️ *Our Collection*\nTap the button below and choose a bag."},
        "action": {"button": "View bags", "sections": [{"title": "Bags", "rows": rows}]}}}


def name_of(product):
    return str(product.get("title") or product.get("product_name"))


def card(p):
    parts = [f"👜 *{name_of(p)}*", LINE]
    if p.get("description"):
        parts.append(str(p["description"]))
    if p.get("bullets"):
        parts.append("\n" + str(p["bullets"]))
    parts.append(f"\n💰 *Price:* Rs {p['price']:,}")
    return buttons("\n".join(parts)[:1024], [("buy", "🛒 Order this"), ("products", "🔙 All bags")])


def welcome():
    return buttons("👋 *Welcome to BagNest!*\n\nI can help you choose a bag, place an order or answer your "
                   "questions.\n\n_Type *menu* any time to come back here._",
                   [("products", "🛍️ View bags"), ("ask", "💬 Ask a question")])


def summary(chat):
    items = "\n".join(f"• {i['qty']} x {i['title']}\n   Rs {i['qty'] * i['price']:,}" for i in chat["cart"])
    total = sum(i["qty"] * i["price"] for i in chat["cart"])
    return (f"🧾 *Order Summary*\n{LINE}\n{items}\n{LINE}\n*Total: Rs {total:,}*\n\n"
            f"👤 {chat['name']}\n📧 {chat['email']}\n📍 {chat['address']}\n💵 Cash on delivery")


def confirm_screen(chat):
    return buttons(summary(chat)[:1024], [("confirm", "✅ Confirm"), ("more", "➕ Add more"), ("stop", "❌ Cancel")])


# ---------- Baat cheet ----------
def reset(chat):
    chat.update(step="", cart=[], product=None)
    for key in ("name", "email", "address"):
        chat.pop(key, None)


def answer(number, message, choice, products, place_order):
    """Customer ke message par kya bhejna hai. message = likha hua, choice = dabaya hua button."""
    chat = CHATS.setdefault(number, {"history": [], "cart": [], "step": "", "product": None, "time": 0})
    if time.time() - chat["time"] > 1800:  # 30 minute baad adhoora order khatam
        reset(chat)
    chat["time"] = time.time()
    low = message.lower().strip()
    by_id = {str(p["id"]): p for p in products}
    step = chat["step"]

    if low in ("cancel", "stop") or choice == "stop":
        reset(chat)
        return text("❌ Your order has been cancelled.\nType *menu* to start again.")
    if low in ("menu", "hi", "hello", "hey", "start", "salam", "aoa", "assalam o alaikum"):
        chat["step"] = ""
        return welcome()
    if choice == "products" or choice == "more":
        chat["step"] = ""
        return product_list(products)
    if choice.startswith("page:"):
        return product_list(products, int(choice[5:]))
    if choice.startswith("p:") and choice[2:] in by_id:
        chat.update(step="", product=choice[2:])
        return card(by_id[choice[2:]])
    if choice == "ask":
        return text("💬 Sure! Type your question about our bags, payment or delivery.")
    if choice == "buy" and chat["product"] in by_id:
        chat["step"] = "qty"
        return text(f"🔢 How many *{name_of(by_id[chat['product']])}* would you like? (1-20)")
    if choice == "confirm" and step == "confirm":
        cart = chat["cart"]
        phone = "0" + number[2:]
        try:
            order = place_order({"name": chat["name"], "phone": phone, "email": chat["email"],
                                 "address": chat["address"],
                                 "items": [{"id": i["id"], "qty": i["qty"]} for i in cart]})
        except Exception as error:
            print("WhatsApp order fail:", error)
            return buttons("⚠️ Sorry, your order could not be placed. Please try again.",
                           [("confirm", "🔁 Try again"), ("stop", "❌ Cancel")])
        reset(chat)
        return text(f"🎉 *Order Placed!*\n{LINE}\n*Order no:* {order['order_no']}\n{order['items']}\n"
                    f"*Total: Rs {order['total']:,}*\n💵 Cash on delivery\n{LINE}\n"
                    "📧 A confirmation email is on its way.\nThank you for shopping with BagNest! 🛍️")

    if choice:  # purana button dobara dabaya
        return welcome()

    # Order ke steps
    question = low.endswith("?")
    if step == "qty" and not question:
        if not (low.isdigit() and 1 <= int(low) <= 20) or chat["product"] not in by_id:
            return text("Please send a number from 1 to 20. (Type *cancel* to stop.)")
        product = by_id[chat["product"]]
        chat["cart"] = [i for i in chat["cart"] if i["id"] != chat["product"]]
        chat["cart"].append({"id": chat["product"], "title": name_of(product),
                             "qty": int(low), "price": product["price"]})
        if chat.get("address"):
            chat["step"] = "confirm"
            return confirm_screen(chat)
        chat["step"] = "name"
        return text("👤 Great! What is your *full name*?")
    if step == "name" and not question:
        if len(message.strip()) < 3:
            return text("Please send your full name.")
        chat.update(name=message.strip()[:80], step="email")
        return text("📧 Your *email address*? (Order updates will be sent there.)")
    if step == "email" and not question:
        if not re.fullmatch(EMAIL, message.strip()):
            return text("That email does not look right. Please send it again, e.g. name@gmail.com")
        chat.update(email=message.strip()[:100], step="address")
        return text("📍 Your complete *delivery address*? (house, street, city)")
    if step == "address" and not question:
        if len(message.strip()) < 10:
            return text("Please send the complete address with city.")
        chat.update(address=message.strip()[:250], step="confirm")
        return confirm_screen(chat)

    # "order karna hai" jaisa message
    wants = re.search(r"\b(order|buy|purchase|khareed\w*|kharid\w*)\b", low)
    asking_about_old = re.search(r"\b(status|track|kahan|kab|cancel|return|my order|mera order)\b", low)
    if wants and not asking_about_old and not step:
        if not number.startswith("92"):
            return text("Ordering on WhatsApp is available for Pakistani numbers. Please use our website.")
        return product_list(products)

    # Baqi sab: AI support agent
    reply = agent.chat(message, chat["history"], products)
    chat["history"] = (chat["history"] + [{"who": "me", "text": message},
                                          {"who": "bot", "text": reply}])[-6:]
    if step == "confirm":
        reply += "\n\n_Your order is waiting. Please tap a button above to continue._"
    elif step:
        ask_again = {"qty": "quantity (1-20)", "name": "full name", "email": "email address",
                     "address": "delivery address"}[step]
        reply += f"\n\n_To continue your order, please send your {ask_again}._"
    return text(reply)


# ---------- Adhoora order yaad rakhna ----------
# Vercel memory mein yaad nahi rakhta, is liye order ke steps sheet ke "Settings" tab mein bhi save hote hain.
# Chat ki history save nahi hoti.
SAVED = ("step", "cart", "product", "name", "email", "address", "time", "last")


def load(number):
    try:
        stored = passcode.read().get(f"wa_{number}")
        if stored:
            old = CHATS.get(number, {})
            CHATS[number] = {"history": old.get("history", []), "cart": [], "step": "", "product": None,
                             "time": 0, **json.loads(stored)}
    except Exception as error:
        print("WhatsApp state read fail:", error)


def save(number, message_id):
    chat = CHATS.get(number)
    if chat is None:
        return
    chat["last"] = message_id
    keep = {key: chat[key] for key in SAVED if key in chat}
    if not chat.get("step") and not chat.get("cart"):  # order khatam: naam, email, address mita do
        keep = {key: chat[key] for key in ("step", "cart", "product", "time", "last") if key in chat}
    try:
        passcode.write({f"wa_{number}": json.dumps(keep)})
    except Exception as error:
        print("WhatsApp state save fail:", error)


# ---------- Meta se connection ----------
def signature_ok():
    secret = settings.get("WHATSAPP_APP_SECRET").encode()
    expected = "sha256=" + hmac.new(secret, request.get_data(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode(), request.headers.get("X-Hub-Signature-256", "").encode())


def send(phone_number_id, to, content):
    r = requests.post(f"{GRAPH}/{phone_number_id}/messages", timeout=30,
                      headers={"Authorization": f"Bearer {settings.get('WHATSAPP_TOKEN')}"},
                      json={"messaging_product": "whatsapp", "to": to, **content})
    if not r.ok:
        print("WhatsApp error", r.status_code, r.text[:300])


def register(app, get_products, place_order):
    @app.get("/whatsapp")
    def verify():
        args = request.args
        if (args.get("hub.mode") == "subscribe"
                and args.get("hub.verify_token") == settings.get("WHATSAPP_VERIFY_TOKEN")):
            return args.get("hub.challenge", ""), 200, {"Content-Type": "text/plain"}
        return "Forbidden", 403

    @app.post("/whatsapp")
    def incoming():
        if not signature_ok():
            return "Forbidden", 403
        data = request.get_json(silent=True) or {}
        for entry in data.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})
                for message in value.get("messages", []):
                    with LOCK:
                        if message.get("id") in SEEN:
                            continue
                        SEEN.append(message.get("id"))
                        del SEEN[:-200]
                    number_id = value["metadata"]["phone_number_id"]
                    try:
                        kind = message.get("type")
                        typed, choice = "", ""
                        if kind == "text":
                            typed = message["text"]["body"][:300]
                        elif kind == "interactive":
                            inner = message["interactive"]
                            choice = (inner.get("button_reply") or inner.get("list_reply") or {}).get("id", "")
                        if typed or choice:
                            load(message["from"])
                            if CHATS.get(message["from"], {}).get("last") == message.get("id"):
                                continue
                            reply = answer(message["from"], typed, choice, get_products(), place_order)
                            save(message["from"], message.get("id"))
                        else:
                            reply = text("Please type your message or use the buttons. Type *menu* to start.")
                        send(number_id, message["from"], reply)
                    except Exception as error:
                        print("WhatsApp reply fail:", error)
        return "OK"
