#!/usr/bin/env python3
"""Small, safe changes to the shop from a phone. Run by the "Change a ring" and
"Add a ring" buttons. No AI. It stops with a plain message if anything is unclear,
and then nothing on the site changes."""
import json, os, re, sys, pathlib, unicodedata, html

ROOT = pathlib.Path(os.environ.get("SHOP_ROOT", "."))
PIECES, TURQ = ROOT / "pieces.json", ROOT / "turquoise" / "index.html"
LINKS = ("https://square.link/", "https://checkout.square.site/")
env = lambda k: os.environ.get(k, "").strip()


def stop(msg):
    print("STOPPED, nothing changed: " + msg)
    sys.exit(1)


def plain(s):
    return unicodedata.normalize("NFKD", s.lower()).replace("-", " ").replace("&", " ").split()


def money(text):
    t = text.replace("$", "").replace(",", "").strip()
    if not re.fullmatch(r"\d+(\.00)?", t) or not 1 <= int(float(t)) <= 100000:
        stop(f'"{text}" is not a whole-dollar price.')
    return int(float(t))


def check_link(text):
    if not text.startswith(LINKS) or re.search(r"[\s\"'<>]", text):
        stop("the link must be a Square link starting https://square.link/")
    return text


def load():
    return json.loads(PIECES.read_text(encoding="utf8"))


def save(pieces):
    PIECES.write_text("[\n" + ",\n".join(json.dumps(p, ensure_ascii=False) for p in pieces) + "\n]\n", encoding="utf8")


def find(name, items):
    """items: list of (key, spoken names). One clear match, or stop."""
    want = plain(name)
    if not want:
        stop("type the ring's name.")
    exact = [k for k, names in items if any(plain(n) == want for n in names)]
    if len(exact) == 1:
        return exact[0]
    hits = [k for k, names in items if all(any(w.startswith(t) for w in plain(" ".join(names))) for t in want)]
    if len(hits) != 1:
        names = "; ".join(n[0] for k, n in items if not hits or k in hits)
        stop(f'"{name}" matches {len(hits)} rings. Use one of these names: {names}')
    return hits[0]


def change():
    what, name, value = env("WHAT"), env("RING"), env("VALUE")
    pieces = load()
    page = TURQ.read_text(encoding="utf8") if TURQ.exists() else ""
    turq = re.findall(r"<h3>([^<]*)</h3><p class=\"when\">", page)
    items = [(("ring", p["id"]), [p["name"], p["id"]]) for p in pieces]
    items += [(("turq", t), [html.unescape(t)]) for t in turq]
    kind, key = find(name, items)

    if kind == "turq":
        if what not in ("sold", "hold", "available", "price"):
            stop("turquoise rings have no Buy button or separate words here. Edit turquoise/index.html.")
        rx = re.compile(r"(<h3>" + re.escape(key) + r"</h3><p class=\"when\">)([^<·]*)( · )")
        if what in ("available", "price"):
            if not value:
                stop("type the price in the last box.")
            new = f"${money(value):,}"
        else:
            new = {"sold": "Sold", "hold": "On hold"}[what]
        old = rx.search(page).group(2)
        TURQ.write_text(rx.sub(lambda m: m.group(1) + new + m.group(3), page, count=1), encoding="utf8")
        print(f"DONE: {html.unescape(key)}: {old} is now {new}.")
        return

    p = next(x for x in pieces if x["id"] == key)
    note = ""
    if what in ("sold", "hold", "available"):
        old, p["status"] = p["status"], what
        if what == "sold" and p.get("buy"):
            note = f" Its Buy link was {p['buy']}. Delete that link in the Square app so it can't take money."
            p["buy"] = ""
        if what == "available" and not p.get("buy"):
            note = " It shows Text to hold. Add a Square link to bring back Buy now."
        msg = f"{p['name']}: {old} is now {what}."
    elif what == "price":
        old, p["price"] = p["price"], money(value)
        if old == p["price"]:
            stop(f"{p['name']} is already ${old:,}.")
        if p.get("buy"):
            note = f" Buy now is off, because {p['buy']} still charges ${old:,}. Delete it in the Square app, make a new link, then add it here."
            p["buy"] = ""
        msg = f"{p['name']}: ${old:,} is now ${p['price']:,}."
    elif what == "buy link":
        p["buy"] = check_link(value)
        msg = f"{p['name']}: Buy now opens {value}. Press it on the site and check it says ${p['price']:,}."
    elif what == "words":
        if len(value) < 10:
            stop("type the new description in the last box.")
        msg = f"{p['name']}: words changed. They were: {p['description']}"
        p["description"] = value
    else:
        stop(f'"{what}" is not one of the choices.')
    save(pieces)
    print("DONE: " + msg + note)


def photo(filename, out):
    from PIL import Image, ImageOps
    try:
        from pillow_heif import register_heif_opener
        register_heif_opener()
    except ImportError:
        pass
    wanted = pathlib.PurePosixPath(filename.strip()).name
    src = [f for f in (ROOT / "img").iterdir() if wanted.lower() in (f.name.lower(), f.stem.lower())]
    if len(src) != 1:
        stop(f'no single photo called "{wanted}" in the img folder. Upload it there first.')
    try:
        im = ImageOps.exif_transpose(Image.open(src[0])).convert("RGB")
    except Exception:
        stop(f"{src[0].name} could not be opened as a photo.")
    if im.width >= im.height:
        stop("the photo must be upright, not sideways or square.")
    if im.width < 1000:
        stop("the photo is too small. Use the original from the phone.")
    im = ImageOps.fit(im, (1000, 1333), Image.LANCZOS)
    return src[0], im


def add():
    pieces = load()
    need = {k: env(k) for k in ("NAME", "PRICE", "SIZE", "STONE", "SETTING", "DESCRIPTION", "PHOTO")}
    empty = [k.lower() for k, v in need.items() if not v]
    if empty:
        stop("still needed: " + ", ".join(empty))
    pid = re.sub(r"[^a-z0-9]+", "-", need["NAME"].lower()).strip("-")
    if not pid or any(p["id"] == pid for p in pieces):
        stop(f'there is already a ring called "{need["NAME"]}". Give this one a different name.')
    target = ROOT / "img" / f"{pid}.jpg"
    buy = check_link(env("BUY")) if env("BUY") else ""
    price = money(need["PRICE"])
    src, im = photo(need["PHOTO"], target)
    if target.exists() and target.resolve() != src.resolve():
        stop(f"img/{pid}.jpg already exists.")
    im.save(target, "JPEG", quality=85, progressive=True, optimize=True)  # drops location data
    if src.name != target.name:
        src.unlink()
    pieces.insert(0, {"id": pid, "name": need["NAME"], "status": "available", "price": price,
                      "size": need["SIZE"], "stone": need["STONE"], "accents": env("ACCENTS") or "None",
                      "setting": need["SETTING"], "designer": "Gigs", "pending": [],
                      "description": need["DESCRIPTION"], "photos": [f"img/{pid}.jpg"],
                      "short": env("SHORT") or need["STONE"], "buy": buy})
    save(pieces)
    print(f"DONE: {need['NAME']} added at ${price:,}, size {need['SIZE']}. "
          + ("It has Buy now." if buy else "It shows Text to hold until you add a Square link."))


if __name__ == "__main__":
    {"change": change, "add": add}[sys.argv[1]]()
