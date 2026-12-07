#!/usr/bin/env python3
"""Build one real page per ring, plus the files Google reads.

Run from the site folder after any change to pieces.json:
    python3 tools/build_pages.py

It writes:
  rings/<id>/index.html  one page per ring, readable without JavaScript,
                         with product data (price, availability, returns)
  feed.xml               product feed for Google Merchant Center (free listings)
  sitemap.xml, robots.txt

Plain Python, no add-ons. Shipping and the page style come from this file and
index.html; prices and words come only from pieces.json.

Free shipping is for rings only. Everything in feed.xml today is a ring and
carries shipping_label "rings". Before any non-ring piece goes into the feed,
give it its own shipping_label and a paid shipping policy in Merchant Center.
"""
import html, json, re, pathlib, datetime

SITE = "https://mabuhaygallery.com"
PHONE, SMS = "970-901-1618", "+19709011618"
ROOT = pathlib.Path(__file__).resolve().parent.parent

# Store policies. Keep in step with the hub's knowledge/policies.md and index.html.
POLICY = {
    "returns": "Full refund or exchange within 14 days of delivery.",
    "resize": "Gigs rings usually can't be resized. If a band can be, we take the resizing cost off the price.",
    "ship": "Free shipping: USPS Priority Mail, insured for the full price, signature on delivery.",
    "pay": "Pay by secure invoice sent by text (card or Apple Pay), or in the gallery.",
}
RETURN_DAYS = 14

esc = lambda s: html.escape(str(s if s is not None else ""), quote=True)
money = lambda n: "${:,}".format(int(n))
url_of = lambda p: f"{SITE}/rings/{p['id']}/"
img_url = lambda path: f"{SITE}/{path.lstrip('/')}"


def hold_msg(p):
    return f"Hi, I'd like to hold the {p['name']} ring, size {p['size']}, {money(p['price'])}."


def sms_link(body):
    from urllib.parse import quote
    return f"sms:{SMS}?&body={quote(body)}"


def availability(p):
    # A held ring is not for sale to someone else until the hold ends.
    return {"available": "in_stock"}.get(p["status"], "out_of_stock")


def product_ld(p):
    offer = {
        "@type": "Offer",
        "url": url_of(p),
        "price": f"{p['price']:.2f}",
        "priceCurrency": "USD",
        "availability": "https://schema.org/" + ("InStock" if availability(p) == "in_stock" else ("SoldOut" if p["status"] == "sold" else "OutOfStock")),
        "itemCondition": "https://schema.org/NewCondition",
        "seller": {"@type": "Organization", "name": "Mabuhay Gallery"},
        "shippingDetails": {
            "@type": "OfferShippingDetails",
            "shippingRate": {"@type": "MonetaryAmount", "value": "0.00", "currency": "USD"},
            "shippingDestination": {"@type": "DefinedRegion", "addressCountry": "US"},
            "deliveryTime": {
                "@type": "ShippingDeliveryTime",
                "handlingTime": {"@type": "QuantitativeValue", "minValue": 1, "maxValue": 2, "unitCode": "DAY"},
                "transitTime": {"@type": "QuantitativeValue", "minValue": 1, "maxValue": 3, "unitCode": "DAY"},
            },
        },
        "hasMerchantReturnPolicy": {
            "@type": "MerchantReturnPolicy",
            "applicableCountry": "US",
            "returnPolicyCategory": "https://schema.org/MerchantReturnFiniteReturnWindow",
            "merchantReturnDays": RETURN_DAYS,
            "returnMethod": ["https://schema.org/ReturnByMail", "https://schema.org/ReturnInStore"],
            "returnFees": "https://schema.org/ReturnFeesCustomerResponsibility",
        },
    }
    return {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": f"{p['name']} ring",
        "sku": p["id"],
        "description": p["description"],
        "image": [img_url(x) for x in p["photos"]],
        "brand": {"@type": "Brand", "name": p.get("designer") or "Mabuhay"},
        "category": "Apparel & Accessories > Jewelry > Rings",
        "material": p.get("setting", ""),
        "size": p.get("size", ""),
        "offers": offer,
    }


def page(p, by_id, style):
    sold, hold = p["status"] == "sold", p["status"] == "hold"
    msg, sms = hold_msg(p), sms_link(hold_msg(p))
    row = lambda k, v: f"<dt>{k}</dt><dd>{esc(v)}</dd>" if v and v != "None" else ""
    pair = by_id.get(p.get("pair"))
    photos = p["photos"]
    thumbs = ""
    if len(photos) > 1:
        thumbs = '<div class="thumbs">' + "".join(
            f'<button type="button" data-src="/{esc(s)}" aria-current="{str(i == 0).lower()}" aria-label="Photo {i+1}"><img src="/{esc(s)}" alt=""></button>'
            for i, s in enumerate(photos)) + "</div>"
    holdbox = "" if sold else f"""<div class="holdbox">
          <p>Text us and we'll hold it for 48 hours while we talk about fit and the stone.</p>
          <a class="btn" href="{esc(sms)}">Text to hold</a><button class="copy" type="button" id="copy" data-msg="{esc(msg)}">Copy message</button>
          <div class="copied" id="copied" aria-live="polite"></div>
          <p style="margin-top:6px">Or call <span class="nw">{PHONE}</span>. Not sure you're a size {esc(p['size'])}? We'll help you measure.</p>
        </div>"""
    stick = "" if sold else f'<div class="stick"><span><b>{money(p["price"])}</b> · Size {esc(p["size"])}</span><a class="btn" href="{esc(sms)}">Text to hold</a></div>'
    pair_html = f'<p class="pair">Its counterpart: <a href="/rings/{esc(pair["id"])}/">{esc(pair["name"])}</a>, {money(pair["price"])}.</p>' if pair else ""
    title = f"{p['name']} ring · Mabuhay · Crested Butte"
    desc = f"{p['name']} ring by {p.get('designer','')}, size {p['size']}, {money(p['price'])}. {p.get('short','')}. One of one, at Mabuhay, 404 Elk Avenue, Crested Butte."
    ld = json.dumps(product_ld(p), ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url_of(p)}">
<meta property="og:type" content="product">
<meta property="og:site_name" content="Mabuhay">
<meta property="og:title" content="{esc(p['name'])} ring · Mabuhay">
<meta property="og:description" content="{esc(p.get('short',''))} · {money(p['price'])}">
<meta property="og:url" content="{url_of(p)}">
<meta property="og:image" content="{img_url(photos[0])}">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#F6EFDE">
<link rel="icon" href="/favicon.ico" sizes="16x16 32x32 48x48">
<link rel="icon" href="/favicon-192.png" type="image/png" sizes="192x192">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Marcellus&family=EB+Garamond:ital,wght@0,400;0,500;1,400&display=swap">
<script type="application/ld+json">{ld}</script>
<style>{style}</style>
</head>
<body class="{'' if sold else 'has-stick'}">
<main id="view">
    <div class="col mast small"><a href="/"><img src="/img/brand/mark-ink.png" width="48" height="49" alt=""><div class="name">Mabuhay</div></a></div>
    <div class="col" style="max-width:1000px"><a class="back" href="/#rings">← Signature rings</a></div>
    <div class="pc">
      <div>
        <img class="main" id="main" src="/{esc(photos[0])}" alt="{esc(p['name'])} ring">
        {thumbs}
      </div>
      <div>
        <h1>{esc(p['name'])}</h1>
        <p class="price">{"Sold" if sold else f"{money(p['price'])} <small>plus sales tax</small>"}</p>
        <p class="status">{"On hold" if hold else "Sold" if sold else "One of one"}</p>
        <p class="desc">{esc(p['description'])}</p>
        <dl>{row("Size", p.get("size"))}{row("Stone", p.get("stone"))}{row("Accents", p.get("accents"))}{row("Setting", p.get("setting"))}{row("Designer", p.get("designer"))}</dl>
        {holdbox}
        <ul class="fine">
          <li>{POLICY['returns']}</li><li>{POLICY['resize']}</li><li>{POLICY['ship']}</li><li>{POLICY['pay']}</li>
          <li>On view at the gallery, 404 Elk Avenue, Crested Butte.</li>
          <li><a class="ask" href="/policies/" style="margin:0">Shipping and returns</a></li>
        </ul>
        {pair_html}
        {stick}
      </div>
    </div>
</main>
<footer>
  Mabuhay · 404 Elk Avenue, Crested Butte, Colorado<br>
  Open daily, 11 to 7 · <a class="nw" href="tel:+19709011618">{PHONE}</a><br>
  <a class="nw" href="mailto:contact@mabuhaygallery.com">contact@mabuhaygallery.com</a>
</footer>
<script>
document.querySelectorAll(".thumbs button").forEach(b => b.addEventListener("click", () => {{
  document.getElementById("main").src = b.dataset.src;
  document.querySelectorAll(".thumbs button").forEach(x => x.setAttribute("aria-current", x === b));
}}));
const c = document.getElementById("copy");
if (c) c.addEventListener("click", async () => {{
  const msg = c.dataset.msg, out = document.getElementById("copied");
  try {{ await navigator.clipboard.writeText(msg + " (text to {PHONE})"); out.textContent = "Copied. Paste it into a text to {PHONE}."; }}
  catch(e) {{ out.textContent = "Text {PHONE}: " + msg; }}
}});
</script>
</body>
</html>
"""


def feed(pieces):
    items = []
    for p in pieces:
        if p["status"] == "sold":
            continue
        extra = "".join(f"<g:additional_image_link>{esc(img_url(x))}</g:additional_image_link>" for x in p["photos"][1:])
        items.append(f"""  <item>
    <g:id>{esc(p['id'])}</g:id>
    <g:title>{esc(p['name'])} Ring, {esc(p.get('designer',''))}, Sterling Silver, Size {esc(p['size'])}</g:title>
    <g:description>{esc(p['description'])} Stone: {esc(p.get('stone',''))}. Setting: {esc(p.get('setting',''))}. One of one.</g:description>
    <g:link>{esc(url_of(p))}</g:link>
    <g:image_link>{esc(img_url(p['photos'][0]))}</g:image_link>{extra}
    <g:availability>{availability(p)}</g:availability>
    <g:price>{p['price']:.2f} USD</g:price>
    <g:condition>new</g:condition>
    <g:shipping_label>rings</g:shipping_label>
    <g:shipping><g:country>US</g:country><g:service>USPS Priority Mail, insured, signature</g:service><g:price>0.00 USD</g:price><g:min_handling_time>1</g:min_handling_time><g:max_handling_time>2</g:max_handling_time><g:min_transit_time>1</g:min_transit_time><g:max_transit_time>3</g:max_transit_time></g:shipping>
    <g:brand>{esc(p.get('designer') or 'Mabuhay')}</g:brand>
    <g:identifier_exists>no</g:identifier_exists>
    <g:google_product_category>200</g:google_product_category>
    <g:product_type>Jewelry &gt; Rings &gt; Signature rings</g:product_type>
    <g:size>{esc(p['size'])}</g:size>
    <g:material>Sterling silver</g:material>
    <g:age_group>adult</g:age_group>
    <g:gender>unisex</g:gender>
    <g:color>Silver</g:color>
  </item>""")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:g="http://base.google.com/ns/1.0">
<channel>
  <title>Mabuhay Gallery</title>
  <link>{SITE}/</link>
  <description>Signature rings at Mabuhay, 404 Elk Avenue, Crested Butte, Colorado.</description>
{chr(10).join(items)}
</channel>
</rss>
"""


def policies_page(style):
    items = [
        ("Returns", "Full refund within 14 days of delivery. Text or call us to start a return, then bring the piece to the gallery or mail it back. Return shipping is yours to arrange and pay; please send it insured. No restocking fee. Your refund goes out within 5 days of the piece reaching us."),
        ("Exchanges", "Welcome within the same 14 days, for any piece in the gallery or on the site, on the same terms as a return."),
        ("Shipping", "Rings ship free within the United States by USPS Priority Mail, insured for the full price, with a signature on delivery. They usually arrive in 1 to 3 days after we pack them. We confirm your address by text before shipping."),
        ("Holds", "Text us about a piece and we hold it for 48 hours while you decide."),
        ("Payment", "A secure Square invoice sent by text (card or Apple Pay), or in the gallery."),
        ("Sales tax", "Colorado sales include Crested Butte sales tax (9.4%). No sales tax on rings shipped out of state."),
        ("Resizing", "Gigs rings usually can't be resized. If a band can be, we take the resizing cost off the price."),
        ("Seeing a piece", "Every ring is on view at the gallery, 404 Elk Avenue, Crested Butte, until it sells."),
    ]
    body = "".join(f"<dt>{esc(k)}</dt><dd>{esc(v)}</dd>" for k, v in items)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Shipping and returns · Mabuhay · Crested Butte</title>
<meta name="description" content="Mabuhay Gallery shipping and returns: free insured shipping on rings, full refund within 14 days.">
<link rel="canonical" href="{SITE}/policies/">
<meta name="theme-color" content="#F6EFDE">
<link rel="icon" href="/favicon.ico" sizes="16x16 32x32 48x48">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Marcellus&family=EB+Garamond:ital,wght@0,400;0,500;1,400&display=swap">
<style>{style}</style>
</head>
<body>
<main>
  <div class="col mast small"><a href="/"><img src="/img/brand/mark-ink.png" width="48" height="49" alt=""><div class="name">Mabuhay</div></a></div>
  <div class="col" style="max-width:760px">
    <a class="back" href="/">← Mabuhay</a>
    <div class="pc" style="display:block;padding:0 0 80px">
      <h1>Shipping and returns</h1>
      <dl>{body}</dl>
      <p class="desc">Questions: text or call <a class="nw" href="tel:+19709011618">{PHONE}</a>, or email <a class="nw" href="mailto:contact@mabuhaygallery.com">contact@mabuhaygallery.com</a>.</p>
    </div>
  </div>
</main>
<footer>
  Mabuhay · 404 Elk Avenue, Crested Butte, Colorado<br>
  Open daily, 11 to 7 · <a class="nw" href="tel:+19709011618">{PHONE}</a><br>
  <a class="nw" href="mailto:contact@mabuhaygallery.com">contact@mabuhaygallery.com</a>
</footer>
</body>
</html>
"""


def main():
    pieces = json.loads((ROOT / "pieces.json").read_text())
    by_id = {p["id"]: p for p in pieces}
    style = re.search(r"<style>(.*?)</style>", (ROOT / "index.html").read_text(), re.S).group(1)
    out = ROOT / "rings"
    keep = set()
    for p in pieces:
        d = out / p["id"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(page(p, by_id, style))
        keep.add(p["id"])
    for d in out.iterdir():  # a ring taken off pieces.json loses its page
        if d.is_dir() and d.name not in keep:
            (d / "index.html").unlink(missing_ok=True)
            d.rmdir()
    (ROOT / "policies").mkdir(exist_ok=True)
    (ROOT / "policies" / "index.html").write_text(policies_page(style))
    (ROOT / "feed.xml").write_text(feed(pieces))
    today = datetime.date.today().isoformat()
    urls = [f"{SITE}/", f"{SITE}/policies/"] + [url_of(p) for p in pieces]
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{u}</loc><lastmod>{today}</lastmod></url>\n" for u in urls)
        + "</urlset>\n")
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    print(f"Built {len(pieces)} ring pages, feed.xml ({sum(p['status'] != 'sold' for p in pieces)} items), sitemap.xml, robots.txt")


if __name__ == "__main__":
    main()
