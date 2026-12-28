"""Order ki PDF invoice. Kisi extra library ki zaroorat nahi."""
import textwrap

DARK, GOLD, GREY, BLACK, CREAM, WHITE = "17130f", "c99b45", "6b635a", "1f1b17", "f6f0e4", "ffffff"
# Helvetica mein harf ki chaurai (amounts ko right side se seedha rakhne ke liye)
WIDTHS = {" ": 278, ",": 278, ".": 278, "R": 722, "s": 500}


def _clean(value):
    text = str(value).encode("cp1252", "replace").decode("cp1252")
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").replace("\r", " ").replace("\n", " ")


def _color(code):
    return " ".join(f"{int(code[i:i + 2], 16) / 255:.3f}" for i in (0, 2, 4))


class Page:
    def __init__(self):
        self.parts = []

    def box(self, x, y, w, h, color):
        self.parts.append(f"{_color(color)} rg {x} {y} {w} {h} re f")

    def text(self, x, y, value, size=10, color=BLACK, bold=False):
        self.parts.append(f"BT /F{2 if bold else 1} {size} Tf {_color(color)} rg {x:.1f} {y} Td "
                          f"({_clean(value)}) Tj ET")

    def right(self, x, y, value, size=10, color=BLACK, bold=False):
        width = sum(WIDTHS.get(c, 556) for c in str(value)) * size / 1000
        self.text(x - width, y, value, size, color, bold)


def _header(order):
    page = Page()
    page.box(0, 742, 595, 100, DARK)
    page.box(0, 736, 595, 6, GOLD)
    page.text(40, 790, "BagNest", 30, WHITE, True)
    page.text(40, 768, "Bags & accessories", 10, GOLD)
    page.text(440, 790, "INVOICE", 24, GOLD, True)
    page.text(440, 770, order["order_no"], 11, WHITE)
    return page


def _table_head(page, y):
    page.box(40, y - 8, 515, 26, DARK)
    for x, label in ((50, "PRODUCT"), (340, "QTY")):
        page.text(x, y, label, 9, GOLD, True)
    page.right(450, y, "PRICE", 9, GOLD, True)
    page.right(536, y, "AMOUNT", 9, GOLD, True)
    return y - 32


def make(order):
    """order dict se PDF ke bytes banata hai."""
    page = _header(order)
    pages = [page]

    page.text(40, 700, "BILL TO", 9, GOLD, True)
    page.text(40, 682, order["name"], 13, BLACK, True)
    y = 666
    for line in textwrap.wrap(str(order["address"]), 52)[:5]:
        page.text(40, y, line, 10, GREY)
        y -= 14
    page.text(40, y, order["phone"], 10, GREY)
    page.text(40, y - 14, order["email"], 10, GREY)

    page.text(380, 700, "ORDER DETAILS", 9, GOLD, True)
    for row, (label, value) in enumerate((("Date", str(order["date"]).split(",")[0]),
                                          ("Payment", order["payment"]))):
        page.text(380, 682 - row * 18, label, 10, GREY)
        page.right(555, 682 - row * 18, value, 10, BLACK)

    y = _table_head(page, min(y - 56, 570))
    for index, item in enumerate(order["lines"]):
        name = textwrap.wrap(str(item["title"]), 46) or [""]
        height = 14 * len(name) + 14
        if y - height < 150:  # agla page
            page = _header(order)
            pages.append(page)
            y = _table_head(page, 700)
        if index % 2 == 0:
            page.box(40, y - height + 18, 515, height, CREAM)
        for number, line in enumerate(name):
            page.text(50, y - number * 14, line)
        page.text(345, y, item["qty"])
        page.right(450, y, f"Rs {item['price']:,}")
        page.right(545, y, f"Rs {item['amount']:,}")
        y -= height

    page.box(330, y - 22, 225, 34, DARK)
    page.text(342, y - 9, "TOTAL", 12, GOLD, True)
    page.right(545, y - 9, f"Rs {order['total']:,}", 14, WHITE, True)
    page.text(40, y - 60, "Thank you for shopping with BagNest!", 13, BLACK, True)
    page.text(40, y - 78, "Please keep this invoice for your records.", 10, GREY)

    for each in pages:
        each.box(40, 86, 515, 1, GOLD)
        each.text(40, 68, "Contact us: 0300 1234567  |  mtahaarshad03@gmail.com", 10, BLACK)
        each.text(40, 52, "BagNest Studio, Gulberg III, Lahore, Pakistan (demo address)", 10, GREY)
        each.text(40, 36, "Demo store, student project.", 8, GREY)
    return _pdf(pages)


def _pdf(pages):
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", "",
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"]
    kids = []
    for page in pages:
        stream = "\n".join(page.parts)
        number = len(objects) + 1
        kids.append(f"{number} 0 R")
        objects.append("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
                       f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {number + 1} 0 R >>")
        objects.append(f"<< /Length {len(stream.encode('cp1252'))} >>\nstream\n{stream}\nendstream")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"

    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n{body}\nendobj\n".encode("cp1252")
    start = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += "".join(f"{o:010d} 00000 n \n" for o in offsets).encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF".encode()
    return bytes(out)
