"""AI agents: Writer likhta hai, Checker jaanchta hai, ghalti ho to Writer dobara likhta hai."""
import json
import re
import time

import requests

import settings

RISKY = ["waterproof", "water-resistant", "water resistant", "warranty", "guarantee", "certified",
         "organic", "genuine leather", "eco-friendly", "durable", "long-lasting", "ergonomic",
         "lightweight", "scratch", "anti-theft", "rfid", "handmade", "premium", "health"]
FACT_KEYS = ["product_name", "category", "material", "size", "color", "features", "audience", "price"]


def ask(prompt, temperature=0.3, as_json=True):
    url = ("https://generativelanguage.googleapis.com/v1beta/models/"
           f"{settings.get('GEMINI_MODEL')}:generateContent")
    config = {"temperature": temperature}
    if as_json:
        config["responseMimeType"] = "application/json"
    body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": config}
    for attempt in range(3):
        r = requests.post(url, json=body, timeout=60,
                          headers={"x-goog-api-key": settings.get("GEMINI_API_KEY")})
        if r.status_code in (429, 500, 503) and attempt < 2:
            time.sleep(4 * (attempt + 1))
            continue
        if not r.ok:
            raise RuntimeError(f"Gemini error {r.status_code}: {r.text[:300]}")
        text = "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"])
        if not as_json:
            return text.strip()
        return json.loads(text[text.index("{"):text.rindex("}") + 1])


def write(facts, problems=()):
    prompt = (
        "You write product listings for an online bag store.\n"
        "Use ONLY the facts in the JSON below. Never add materials, sizes, certifications, warranties, "
        "health benefits or performance claims. Write in a plain, factual style.\n"
        f"Facts (price is in PKR): {json.dumps(facts)}\n"
        'Reply with JSON only, with these keys: "title" (max 70 characters), "description" (50-80 words), '
        '"bullets" (4 strings), "keywords" (8 strings), "caption" (max 200 characters)')
    if problems:
        prompt += ("\nYour previous draft was rejected. Remove these unsupported points: "
                   + "; ".join(problems))
    return ask(prompt)


def rule_check(facts, listing):
    """Code wala check: khatarnak lafz aur naye numbers."""
    out = json.dumps([listing.get(k) for k in ("title", "description", "bullets", "keywords", "caption")],
                     ensure_ascii=False).lower()
    source = " ".join(str(v) for v in facts.values()).lower()
    flags = [f"Risky word: {w}" for w in RISKY if w in out and w not in source]

    def numbers(text):
        return re.findall(r"\d+(?:\.\d+)?", re.sub(r"(\d),(?=\d{3})", r"\1", text))

    known = set(numbers(source))
    flags += [f"Number not in facts: {n}" for n in dict.fromkeys(numbers(out)) if n not in known]
    return flags


def ai_check(facts, listing):
    try:
        result = ask(
            "You check product listings for invented facts.\n"
            f"FACTS (price is in PKR): {json.dumps(facts)}\nLISTING: {json.dumps(listing)}\n"
            "Flag ONLY concrete claims that FACTS do not support: material, size, capacity, weight, "
            "certification, warranty, durability, water resistance, health benefit, performance, or a "
            "feature that does not exist. Do NOT flag currency, style words, or ordinary uses that follow "
            'from the category, features or audience.\nReply with JSON only: {"unsupported_claims": []}',
            temperature=0)
        return [f"AI checker: {c}" for c in result["unsupported_claims"]]
    except (ValueError, KeyError, TypeError):
        return ["Checker reply unreadable, review manually"]


def make_listing(row, max_tries=3):
    """Agent loop: likho -> check karo -> masla ho to dobara likho."""
    facts = {k: row.get(k, "") for k in FACT_KEYS}
    flags = []
    for attempt in range(1, max_tries + 1):
        listing = write(facts, flags)
        flags = rule_check(facts, listing) + ai_check(facts, listing)
        print(f"  Agent try {attempt}: {len(flags)} flag(s)")
        if not flags:
            break

    def as_list(value):
        return value if isinstance(value, list) else [value] if value else []

    return {
        "title": listing.get("title", ""),
        "description": listing.get("description", ""),
        "bullets": "\n".join("• " + str(b) for b in as_list(listing.get("bullets"))),
        "keywords": ", ".join(str(k) for k in as_list(listing.get("keywords"))),
        "caption": listing.get("caption", ""),
        "flags": "\n".join(flags),
        "status": "Flagged" if flags else "Generated",
    }


def chat(message, history, products):
    lines = "\n".join(
        "- " + " | ".join(str(v) for v in [p.get("title") or p.get("product_name"), p.get("category"),
                                           p.get("material"), p.get("size"), p.get("color"),
                                           p.get("features"), f"Price Rs {p.get('price')}"] if v)
        for p in products)
    past = "\n".join(("Customer: " if m.get("who") == "me" else "Assistant: ") + str(m.get("text", ""))[:300]
                     for m in history[-6:])
    return ask(
        "You are the support assistant of BagNest, a fictional demo bag store (student project).\n"
        "Reply in the customer's language (English or Roman Urdu), friendly and short. "
        "Plain text only, no markdown and no asterisks.\n"
        "FORMAT: never put product details in one paragraph. When you show products or prices, start with "
        "one short line, then each product as its own block with a blank line between blocks:\n"
        "👜 Product name\n💰 Price: Rs 3,500\n🎨 Color: Black\n"
        "Show at most 6 products and leave out any detail that is not given. When asked about one product, "
        "add Material, Size and Features on separate lines. End with one short question. "
        "For other questions use at most 3 short sentences.\nUse ONLY the information below. Never invent products, prices, materials, sizes, "
        "warranties, discounts, delivery times or return policies. If the answer is not below, say you do "
        "not know and give the email mtahaarshad03@gmail.com.\n\nSTORE INFO\n"
        "- Order: Shop page, Add to cart, open Cart, enter name, 11 digit phone starting with 03, email and "
        "address, then Place order.\n- Payment: cash on delivery. A confirmation email follows, then emails "
        "when the order is dispatched, delivered or cancelled.\n- Contact: mtahaarshad03@gmail.com, "
        f"0300 1234567\n- Address: BagNest Studio, Gulberg III, Lahore, Pakistan (demo address)\n\nPRODUCTS\n{lines or '(none)'}\n\nCHAT SO FAR\n{past}\n"
        f"Customer: {message}\nAssistant:", temperature=0.2, as_json=False)
