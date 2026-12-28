"""Order emails (Gmail). Status wali emails Google Sheet ki Apps Script bhejti hai."""
import smtplib
from email.message import EmailMessage
from html import escape

import invoice
import settings


def send(to, subject, html, pdf=None, filename="invoice.pdf"):
    msg = EmailMessage()
    msg["From"] = f"BagNest <{settings.get('GMAIL_ADDRESS')}>"
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content("Please open this email in an app that shows HTML.")
    msg.add_alternative(html, subtype="html")
    if pdf:
        msg.add_attachment(pdf, maintype="application", subtype="pdf", filename=filename)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as smtp:
        smtp.login(settings.get("GMAIL_ADDRESS"), settings.get("GMAIL_APP_PASSWORD").replace(" ", ""))
        smtp.send_message(msg)


def page(title, subtitle, body):
    return f"""<div style="background:#f4efe6;padding:24px 10px;font-family:Arial,sans-serif;color:#2a2420">
<div style="max-width:600px;margin:auto;background:#fff;border-radius:18px;overflow:hidden">
<div style="background:#17130f;padding:22px;text-align:center;font:30px Georgia,serif;color:#fff">Bag<span style="color:#e3b85c">Nest</span></div>
<div style="background:#c2416b;background-image:linear-gradient(120deg,#5b2a86,#c2416b,#e8913a);padding:30px;text-align:center;color:#fff">
<div style="font-size:25px;font-weight:bold">{title}</div><div>{subtitle}</div></div>
<div style="padding:24px">{body}</div>
<div style="background:#17130f;color:#bdb2a6;text-align:center;padding:22px;font-size:13px;line-height:2">
<b style="color:#e3b85c;letter-spacing:2px">CONTACT US</b><br>
📞 <a href="tel:03001234567" style="color:#fff;text-decoration:none">0300 1234567</a><br>
✉️ <a href="mailto:mtahaarshad03@gmail.com" style="color:#fff;text-decoration:none">mtahaarshad03@gmail.com</a><br>
📍 BagNest Studio, Gulberg III, Lahore, Pakistan (demo address)<br>
<span style="font-size:11px">BagNest · Demo store, student project</span></div></div></div>"""


def items_table(order):
    rows = "".join(
        f'<tr><td style="padding:12px;border-bottom:1px solid #f1e3c8">{escape(l["title"])}</td>'
        f'<td style="padding:12px;text-align:center">{l["qty"]}</td>'
        f'<td style="padding:12px;text-align:right">Rs {l["amount"]:,}</td></tr>' for l in order["lines"])
    return (f'<table width="100%" cellspacing="0"><tr style="background:#17130f;color:#e3b85c">'
            f'<th style="padding:10px;text-align:left">Product</th><th>Qty</th><th style="padding:10px;text-align:right">Amount</th></tr>'
            f'{rows}<tr style="background:#e8f6ee"><td colspan="2" style="padding:14px"><b>Total</b></td>'
            f'<td style="padding:14px;text-align:right"><b>Rs {order["total"]:,}</b></td></tr></table>')


def address_box(order):
    return (f'<p style="background:#eef4ff;border-left:5px solid #3b6fd4;padding:14px">'
            f'<b>{escape(order["name"])}</b><br>{escape(order["address"])}<br>{escape(order["phone"])}<br>'
            f'{order["payment"]}</p>')


def order_emails(order, confirm_link):
    """Customer aur owner dono ko email. Email fail ho to bhi order save rehta hai."""
    button = (f'<p style="text-align:center"><a href="{escape(confirm_link)}" style="background:#17803a;'
              f'color:#fff;padding:14px 28px;border-radius:30px;text-decoration:none">Confirm order</a></p>')
    try:
        pdf = invoice.make(order)
    except Exception as error:  # PDF na bane to bhi email jaye
        print("Invoice PDF nahi bani:", error)
        pdf = None
    jobs = [
        (lambda: order["email"], f"Order received: {order['order_no']}",
         page(f"Thank you, {escape(order['name'])}!", order["order_no"],
              items_table(order) + address_box(order))),
        (lambda: settings.get("OWNER_EMAIL"), f"New order {order['order_no']}",
         page("New order", order["order_no"], items_table(order) + address_box(order) + button)),
    ]
    for to, subject, html in jobs:
        try:
            send(to(), subject, html, pdf, f"BagNest-Invoice-{order['order_no']}.pdf")
        except Exception as error:
            print("Email nahi gayi:", error)
