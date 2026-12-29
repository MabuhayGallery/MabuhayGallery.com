#!/usr/bin/env python3
"""Build one real page per ring, plus the files Google reads.

Run from the site folder after any change to pieces.json:
    python3 tools/build_pages.py

It writes:
  index.html             only the parts between the <!--head--> and <!--rings-->
                         markers; edit everything else in index.html by hand
  rings/<id>/index.html  one page per ring, readable without JavaScript,
                         with product data (price, availability, returns)
  antiques/index.html    the antiques page, from antiques.json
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
    "pay": "Pay by secure Square checkout or invoice (card, Apple Pay or Google Pay), or in the gallery.",
}
RETURN_DAYS = 14

# One footer on every page: the business's name, address, phone, email, and the
# policy pages. Google checks these when it decides whether a shop is real.
FOOTER = f"""<footer>
  Mabuhay Gallery · 404 Elk Avenue, Crested Butte, Colorado 81224<br>
  Open daily, 11 to 7 · <a class="nw" href="tel:+19709011618">{PHONE}</a><br>
  <a class="nw" href="mailto:contact@mabuhaygallery.com">contact@mabuhaygallery.com</a><br>
  <a href="/about/">About</a> · <a href="/policies/">Shipping and returns</a> · <a href="/privacy/">Privacy</a>
</footer>
<script src="/visits.js" defer></script>"""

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
    # "buy" in pieces.json is the ring's Square checkout link. Without one, the page
    # offers text to hold only (Google needs a way to buy online to list the ring).
    buy = p.get("buy") if p["status"] == "available" else None
    if buy:
        action = f"""<a class="btn" href="{esc(buy)}">Buy now</a>
          <p style="margin:12px 0 14px">Secure checkout by Square: card, Apple Pay or Google Pay. Ships free in the US, insured.</p>
          <p>Or text us and we'll hold it for 48 hours while we talk about fit and the stone.</p>
          <a class="ask" href="{esc(sms)}" style="margin:0">Text to hold</a><button class="copy" type="button" id="copy" data-msg="{esc(msg)}">Copy message</button>"""
    else:
        action = f"""<p>Text us and we'll hold it for 48 hours while we talk about fit and the stone.</p>
          <a class="btn" href="{esc(sms)}">Text to hold</a><button class="copy" type="button" id="copy" data-msg="{esc(msg)}">Copy message</button>"""
    holdbox = "" if sold else f"""<div class="holdbox">
          {action}
          <div class="copied" id="copied" aria-live="polite"></div>
          <p style="margin-top:6px">Or call <span class="nw">{PHONE}</span>. Not sure you're a size {esc(p['size'])}? We'll help you measure.</p>
        </div>"""
    stick = "" if sold else f'<div class="stick"><span><b>{money(p["price"])}</b> · Size {esc(p["size"])}</span><a class="btn" href="{esc(buy or sms)}">{"Buy now" if buy else "Text to hold"}</a></div>'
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
        <p class="price">{"Sold" if sold else f"{money(p['price'])} <small>sales tax in Colorado only</small>"}</p>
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
{FOOTER}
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
        ("Ordering", "Every piece on this site is in the gallery. Buy a ring online with the Buy now button on its page, or text us its name and we hold it for 48 hours and send a secure invoice. The price shown is the price you pay; rings ship free, and the only addition is sales tax where it applies."),
        ("Holds", "Text us about a piece and we hold it for 48 hours while you decide."),
        ("Payment", "Secure checkout and invoices by Square: credit or debit card, Apple Pay or Google Pay. Or pay in the gallery. We never see or keep your card number."),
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
{FOOTER}
</body>
</html>
"""


def simple_page(style, path, title, desc, inner, head_extra=""):
    """A plain text page in the site's style (about, privacy)."""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} · Mabuhay Gallery · Crested Butte</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{SITE}/{path}/">
<meta name="theme-color" content="#F6EFDE">
<link rel="icon" href="/favicon.ico" sizes="16x16 32x32 48x48">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Marcellus&family=EB+Garamond:ital,wght@0,400;0,500;1,400&display=swap">
{head_extra}
<style>{style}</style>
</head>
<body>
<main>
  <div class="col mast small"><a href="/"><img src="/img/brand/mark-ink.png" width="48" height="49" alt=""><div class="name">Mabuhay</div></a></div>
  <div class="col" style="max-width:760px">
    <a class="back" href="/">← Mabuhay</a>
    <div class="pc" style="display:block;padding:0 0 80px">
      <h1>{esc(title)}</h1>
      {inner}
    </div>
  </div>
</main>
{FOOTER}
</body>
</html>
"""


# Business identity, as Google Business Profile and Merchant Center should show it.
BUSINESS = {
    "@context": "https://schema.org",
    "@type": "JewelryStore",
    "name": "Mabuhay Gallery",
    "url": SITE + "/",
    "logo": SITE + "/img/brand/mark-ink.png",
    "image": SITE + "/img/site/house-summer.jpg",
    "telephone": "+1-970-901-1618",
    "email": "contact@mabuhaygallery.com",
    "address": {"@type": "PostalAddress", "streetAddress": "404 Elk Avenue", "addressLocality": "Crested Butte",
                "addressRegion": "CO", "postalCode": "81224", "addressCountry": "US"},
    "openingHours": "Mo-Su 11:00-19:00",
}


def about_page(style):
    dl = lambda rows: "<dl>" + "".join(f"<dt>{esc(k)}</dt><dd>{v}</dd>" for k, v in rows) + "</dl>"
    inner = f"""<p class="desc">Mabuhay Gallery is a shop in a historic house at 404 Elk Avenue, on the main street of Crested Butte, Colorado. We sell jewelry, minerals, Southeast Asian antiques and clothing made in Thailand. Everything on this site is in the gallery, and you can see it there until it sells.</p>
      <p class="desc">The signature rings are made one at a time by Gigs, a designer in Bangkok with her own silversmiths. They are sterling silver with 18k gold plating and natural stones. We have carried her work for about six years.</p>
      {dl([
        ("Address", "404 Elk Avenue, Crested Butte, Colorado 81224"),
        ("Hours", "Open daily, 11 to 7"),
        ("Phone and text", f'<a class="nw" href="tel:+19709011618">{PHONE}</a>'),
        ("Email", '<a class="nw" href="mailto:contact@mabuhaygallery.com">contact@mabuhaygallery.com</a>'),
        ("Buying online", 'Buy a ring on its page, or text us to hold it and we send a secure Square invoice. Rings ship free in the US from the Crested Butte post office. <a href="/policies/" style="border-bottom:1px solid var(--rule)">Shipping and returns</a>'),
      ])}"""
    ld = '<script type="application/ld+json">' + json.dumps(BUSINESS, ensure_ascii=False) + "</script>"
    return simple_page(style, "about", "About Mabuhay Gallery",
                       "Mabuhay Gallery, 404 Elk Avenue, Crested Butte, Colorado: jewelry, minerals, antiques and clothing. Phone 970-901-1618.",
                       inner, ld)


def privacy_page(style):
    rows = [
        ("What we keep", "Only what you give us to buy or ask about a piece: your name, phone number, email and shipping address."),
        ("Payments", "Card payments are handled by Square. We never see or keep your full card number."),
        ("How we use it", "To answer you, complete and ship your order, and handle a return. If you sign up for our letters, to send them; every letter has a way to stop them."),
        ("Who sees it", "Square (payments and invoices) and the US Postal Service or our label service (shipping). We never sell or trade your details."),
        ("This site", "No ads, no tracking cookies and no accounts. We count visits with GoatCounter: the page, the site that sent you, the type of browser and the country. It doesn't tell us who you are."),
        ("Your choice", "Ask us to show or delete what we hold about you at contact@mabuhaygallery.com or 970-901-1618."),
    ]
    inner = "<dl>" + "".join(f"<dt>{esc(k)}</dt><dd>{esc(v)}</dd>" for k, v in rows) + "</dl>"
    return simple_page(style, "privacy", "Privacy", "How Mabuhay Gallery handles your details.", inner)


def antiques_page(style, a):
    """The antiques page: what is in the gallery, then the archive. Words come only from antiques.json."""
    def label(p, tag):
        when = " · ".join(x for x in (p["place"], p["date"]) if x)
        how = f'<p class="how">{esc(p["how"])}</p>' if p.get("how") else ""
        note = f'<p class="how"><a href="{esc(p["link"])}">{esc(p["note"])}</a></p>' if p.get("note") else ""
        return f"""<{tag}>{esc(p['name'])}</{tag}><p class="when">{esc(when)}</p><p>{esc(p['text'])}</p>{how}{note}"""
    now = "".join(f"""<figure class="here" id="{esc(p['id'])}"><img src="/{esc(p['photo'])}" alt="{esc(p['alt'])}"><figcaption>{label(p, 'h3')}</figcaption></figure>""" for p in a["gallery"])
    past = "".join(f"""<figure id="{esc(p['id'])}"><img src="/{esc(p['photo'])}" alt="{esc(p['alt'])}" loading="lazy"><figcaption>{label(p, 'h3')}</figcaption></figure>""" for p in a["archive"])
    also = "".join(f"<dt>{esc(k)}</dt><dd>{esc(v)}</dd>" for k, v in a["also"])
    css = """
.ant{max-width:860px;margin:0 auto;padding:0 max(6vw,22px) 80px}
.ant h1{font-size:clamp(34px,5vw,46px);text-align:center}
.ant .in{max-width:34em;margin:18px auto 0;text-align:center;color:var(--soft)}
.ant h2{font-size:clamp(26px,3.4vw,34px);text-align:center;margin:clamp(56px,8vw,96px) 0 clamp(28px,4vw,44px)}
.ant figure img{width:100%;height:auto}
.ant h3{font-size:23px;margin-top:16px}
.ant figcaption p{margin:8px 0 0}
.ant .when{margin-top:2px;color:var(--soft);font-style:italic}
.ant .how{color:var(--soft);font-size:17px}
.ant .how a{border-bottom:1px solid var(--rule)}
.arch{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:clamp(40px,6vw,68px) clamp(24px,5vw,56px)}
.arch img{aspect-ratio:1;object-fit:cover}
.also{margin:0;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.3fr);border-top:1px solid var(--rule)}
.also dt,.also dd{margin:0;padding:12px 0;border-bottom:1px solid var(--rule)}
.also dt{padding-right:20px;font-family:var(--display);font-size:18px}
.also dd{color:var(--soft);font-size:17px}
.ant .end{text-align:center;margin-top:56px}
@media(max-width:560px){.arch,.also{grid-template-columns:minmax(0,1fr)}.also dt{border:0;padding-bottom:0}.also dd{padding-top:2px}}
"""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Antiques · Mabuhay · Crested Butte</title>
<meta name="description" content="Antiques from Burma, Thailand, Laos and India at Mabuhay Gallery, 404 Elk Avenue, Crested Butte, with an archive of past pieces.">
<link rel="canonical" href="{SITE}/antiques/">
<meta property="og:title" content="Antiques · Mabuhay">
<meta property="og:url" content="{SITE}/antiques/">
<meta property="og:image" content="{img_url(a['gallery'][0]['photo'] if a['gallery'] else a['archive'][0]['photo'])}">
<meta name="theme-color" content="#F6EFDE">
<link rel="icon" href="/favicon.ico" sizes="16x16 32x32 48x48">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Marcellus&family=EB+Garamond:ital,wght@0,400;0,500;1,400&display=swap">
<style>{style}{css}</style>
</head>
<body>
<main>
  <div class="col mast small"><a href="/"><img src="/img/brand/mark-ink.png" width="48" height="49" alt=""><div class="name">Mabuhay</div></a></div>
  <div class="ant">
    <a class="back" href="/">← Mabuhay</a>
    <h1>Antiques</h1>
    {"".join(f'<p class="in">{esc(t)}</p>' for t in a["intro"])}
    {f'<h2>In the gallery</h2>{now}' if now else ''}
    <h2>From the archive</h2>
    <div class="arch">{past}</div>
    <h2>Also carried</h2>
    <dl class="also">{also}</dl>
    <p class="end"><a class="ask" href="sms:{SMS}">Ask about a piece</a><br><span class="nw">{PHONE}</span></p>
  </div>
</main>
{FOOTER}
</body>
</html>
"""


def home_page(src, pieces):
    """Fill the home page's generated parts, so the rings are in the page itself
    and can be read by search engines and AI assistants that don't run scripts."""
    avail = [p for p in pieces if p["status"] != "sold"]
    sold = [p for p in pieces if p["status"] == "sold"]

    def card(p, eager):
        gone, hold = p["status"] == "sold", p["status"] == "hold"
        link = f"rings/{esc(p['id'])}/"
        ask = "" if gone else '<span class="ask tag">On hold</span>' if hold else f'<a class="ask" href="{esc(sms_link(hold_msg(p)))}">Text to hold</a>'
        return f"""<div class="ring{' sold' if gone else ''}" id="ring-{esc(p['id'])}">
    <a class="im" href="{link}"><img src="{esc(p['photos'][0])}" alt="{esc(p['name'])} ring"{'' if eager else ' loading="lazy"'}></a>
    <a class="t" href="{link}">{esc(p['name'])}</a>
    <div class="m"><span>Size {esc(p['size'])}</span><b>{"Sold" if gone else money(p['price'])}</b></div>
    {ask}
  </div>"""

    past = f"""<div class="hd" style="margin:72px 0 40px"><h2>Past rings</h2></div><div class="rings">{"".join(card(p, False) for p in sold)}</div>""" if sold else ""
    words = "None One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve".split()
    n = words[len(avail)] if len(avail) < len(words) else len(avail)
    count = f"{n} from our collection of rings by Gigs, each made once." if avail else "Rings by Gigs, each made once."
    rings = f"""<section class="col drop" id="rings">
      <div class="hd"><h2>Signature rings</h2><p>{count}</p></div>
      <div class="rings">{"".join(card(p, i < 2) for i, p in enumerate(avail))}</div>
      {past}
    </section>"""
    names = ", ".join(p["name"].replace(" & ", " and ") for p in avail[:4])
    head = f"""<title>Mabuhay Gallery · Signature rings, minerals and antiques · Crested Butte</title>
<meta name="description" content="{esc(f'Rings by Gigs, each made once: {names} and more. Mabuhay Gallery, 404 Elk Avenue, Crested Butte, Colorado. Rings ship free in the US.')}">
<script type="application/ld+json">{json.dumps(BUSINESS, ensure_ascii=False)}</script>"""
    for name, new in (("head", head), ("rings", rings)):
        src, n = re.subn(f"<!--{name}-->.*?<!--/{name}-->", lambda m: f"<!--{name}-->{new}<!--/{name}-->", src, flags=re.S)
        if n != 1:
            raise SystemExit(f"index.html: expected one {name} marker pair, found {n}")
    return src


def main():
    pieces = json.loads((ROOT / "pieces.json").read_text())
    by_id = {p["id"]: p for p in pieces}
    style = re.search(r"<style>(.*?)</style>", (ROOT / "index.html").read_text(), re.S).group(1)
    index = ROOT / "index.html"
    index.write_text(home_page(index.read_text(), pieces))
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
    for name, build in (("about", about_page), ("privacy", privacy_page)):
        (ROOT / name).mkdir(exist_ok=True)
        (ROOT / name / "index.html").write_text(build(style))
    (ROOT / "antiques").mkdir(exist_ok=True)
    (ROOT / "antiques" / "index.html").write_text(antiques_page(style, json.loads((ROOT / "antiques.json").read_text())))
    (ROOT / "feed.xml").write_text(feed(pieces))
    today = datetime.date.today().isoformat()
    urls = [f"{SITE}/", f"{SITE}/turquoise/", f"{SITE}/antiques/", f"{SITE}/about/", f"{SITE}/policies/", f"{SITE}/privacy/"] + [url_of(p) for p in pieces]
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{u}</loc><lastmod>{today}</lastmod></url>\n" for u in urls)
        + "</urlset>\n")
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    print(f"Built {len(pieces)} ring pages, feed.xml ({sum(p['status'] != 'sold' for p in pieces)} items), sitemap.xml, robots.txt")


if __name__ == "__main__":
    main()
