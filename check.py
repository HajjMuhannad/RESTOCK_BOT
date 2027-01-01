"""Restock checker: no AI, runs free on GitHub Actions, alerts your phone via ntfy."""
import json
import time
import os
import sys

import requests

NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "moe-restock-dbb0b5d05f")
STATE_FILE = "state.json"

# How each store page is read:
#   (default)      "out": phrases -> if any is on the page it's out of stock, otherwise in stock
#   "mode": "ld"    the page's built-in product data (schema.org availability)
#   "mode": "og"    the page's product:availability tag
#   "mode": "stock" in stock only if the page shows "Stock Available: N" with N >= 1
# Pre-order / backorder counts as "you can order now" and gets its own alert.
BOE = "BOE IncoLite 9M"
SC = "CAT SC-B1"
MOB = "CAT MOB"
PRODUCTS = [
    # ---- BOE IncoLite 9M ----
    {"name": f"{BOE} @ KYGUNCO", "url": "https://www.kygunco.com/product/323045", "out": ["get notified", "out of stock"]},
    {"name": f"{BOE} @ AR15Discounts", "url": "https://ar15discounts.com/products/boe-suppression-incolite-9m-9mm-inconel-suppressor-black/", "out": ['content="out of stock"', "join waitlist"]},
    {"name": f"{BOE} @ Primary Arms", "url": "https://www.primaryarms.com/incolite-9m-9mm-inconel-modular-pistol-caliber-suppressor", "mode": "ld"},
    {"name": f"{BOE} @ Global Ordnance", "url": "https://globalordnance.com/boe-incolite-9m-9mm-inconel-suppressor-1-2x28/", "mode": "og"},
    {"name": f"{BOE} @ SW Rifleworks", "url": "https://swrifleworks.com/boe-incolite-9m/", "mode": "ld"},
    {"name": f"{BOE} @ Shark Coast Tactical", "url": "https://sharkcoasttactical.com/product/boe-suppression-incolite-9m-modular-suppressor/", "mode": "ld"},
    {"name": f"{BOE} @ AIM Surplus", "url": "https://aimsurplus.com/products/boe-suppression-incolite-9m-9mm-inconel-modular-suppressor", "out": ["out of stock"]},
    {"name": f"{BOE} @ Tombstone Tactical", "url": "https://tombstonetactical.com/product/boe-suppression-boe-il9m-incolite-9-9mmluger-1.50-718-inconel-1-2x28", "mode": "ld"},
    {"name": f"{BOE} @ Monadnock", "url": "https://monadnockfirearms.com/product/boe-suppression-boe-il9m-incolite-9-9mmluger-1-50-718-inconel-1-2x28/", "mode": "ld"},
    {"name": f"{BOE} @ Double M Defense", "url": "https://doublemdefense.com/product/boe-incolite-9m/", "mode": "ld"},
    {"name": f"{BOE} @ Down Range", "url": "https://downrangemn.com/product/boe-suppression-incolite-9m-9mm-suppressor/", "out": ["out of stock"]},
    {"name": f"{BOE} @ City Arsenal", "url": "https://cityarsenal.com/product/boe-suppression-boe-il9m-incolite-9-9mmluger-1-50-718-inconel-1-2x28/", "mode": "ld"},
    {"name": f"{BOE} @ Elk River Guns", "url": "https://elkriverguns.com/product/boe-suppression-boe-il9m-incolite-9-9mmluger-1-50-718-inconel-1-2x28/", "mode": "ld"},
    {"name": f"{BOE} @ SC Elite Firearms", "url": "https://scelitefirearms.com/boe-suppression-boe-il9m-incolite-9-9mmluger-1-50-718-inconel-1-2x28/", "mode": "ld"},
    {"name": f"{BOE} @ BOE Suppression (maker)", "url": "https://boe-suppression.com/incolite-9m/", "mode": "ld"},
    # ---- CAT SC-B1 Street Crack ----
    {"name": f"{SC} @ Capitol Armory", "url": "https://www.capitolarmory.com/cat-sc-b1-modular-9mm-titanium-suppressor.html", "out": ["out of stock", "notification when this product is back in stock"]},
    {"name": f"{SC} @ Down Range", "url": "https://downrangemn.com/product/cat-sc-b1-street-crack/", "out": ["out of stock"]},
    {"name": f"{SC} @ POMG", "url": "https://pomg.com/product/cat-sc-b1-street-crack", "mode": "ld"},
    {"name": f"{SC} @ LTT Armory", "url": "https://lttarmory.com/shop/item/25037", "mode": "ld"},
    {"name": f"{SC} @ TAG Firearms", "url": "https://tagfirearms.com/street-crack-9mm/", "mode": "ld"},
    {"name": f"{SC} @ Northwest Defense", "url": "https://nwdef.com/shop/nfa/suppressors-silencers/cat-street-crack-9mm/", "mode": "ld"},
    {"name": f"{SC} @ Bauer Precision", "url": "https://www.bauer-precision.com/cat-street-crack-9mm-suppressor/", "mode": "ld"},
    {"name": f"{SC} @ AR15Discounts", "url": "https://ar15discounts.com/products/cat-sc-modular-ti-9mm-suppressor-including-1-2x28-booster/", "mode": "ld"},
    {"name": f"{SC} @ Ready Gunner", "url": "https://readygunner.com/cat-sc-modular-9mm-suppressor-titanium-1-2x28-piston-short-long-config/", "mode": "ld"},
    {"name": f"{SC} @ Shark Coast Tactical", "url": "https://sharkcoasttactical.com/product/specters-cat-street-crack-9mm-suppressor/", "mode": "ld"},
    {"name": f"{SC} @ Swamp Yankee Arms", "url": "https://www.swampyankeearms.com/cat-sc-b1-street-crack-modular-9mm-silencer/", "mode": "og"},
    {"name": f"{SC} @ Kombat Solutions", "url": "https://shop.kombatsolutions.com/product/cat-sc-b1-street-crack-2-piece-modular-1-2x28-piston", "out": ["out of stock"]},
    {"name": f"{SC} @ Specters CAT (maker)", "url": "https://specterscat.com/product/cat-sc/", "mode": "stock"},
    # ---- Geissele Super Duty MOD1 11.5" Black (08-561B): only alert if in stock AND under max_price ----
    {"name": "Geissele SD MOD1 11.5 Blk @ Proven Outfitters", "url": "https://www.provenoutfitters.com/geissele/super-duty-mod1-pistol-11-5-5-56mm-black-3293", "out": ["notify me when this item is back in stock"], "max_price": 2000},
    {"name": "Geissele SD MOD1 11.5 Blk @ Classic Firearms", "url": "https://www.classicfirearms.com/geissele-automatics-super-duty-mod-1-pistol", "mode": "og", "max_price": 2000},
    # ---- CAT MOB (Mobster), every version ----
    {"name": f"{MOB} @ Capitol Armory", "url": "https://www.capitolarmory.com/cat-mob-mobster-9mm-pcc-suppressor.html", "out": ["out of stock", "notification when this product is back in stock"]},
    {"name": f"{MOB} (all versions) @ Specters CAT", "url": "https://specterscat.com/product/cat-mob/", "mode": "stock"},
    {"name": f"{MOB} Ti QD @ POMG", "url": "https://pomg.com/product/cat-mob-titanium-qd", "mode": "ld"},
    {"name": f"{MOB} Inconel HUB @ Allen Arms", "url": "https://allenarmstactical.com/shop/cat/silencers/rifle-silencers/mobster-inconel-hub/", "mode": "ld"},
    {"name": f"{MOB} Inconel QD @ Allen Arms", "url": "https://allenarmstactical.com/shop/cat/silencers/rifle-silencers/mobster-inconel-qd/", "mode": "ld"},
    {"name": f"{MOB} Inconel QD @ Beaverdick Defense", "url": "https://beaverdickdefense.com/product/c-a-t-mobster-inconel-qd/", "out": ["email me when available"]},
    {"name": f"{MOB} Ti HUB @ Monadnock", "url": "https://monadnockfirearms.com/product/cat-mob-titanium-cat-mob-ti-hub/", "mode": "ld"},
    {"name": f"{MOB} Ti HUB @ Bauer Precision", "url": "https://www.bauer-precision.com/specters-cat-mobster-ti-9mm-suppressor-1-375x24-hub/", "mode": "ld"},
    {"name": f"{MOB} Ti QD @ Bauer Precision", "url": "https://www.bauer-precision.com/specters-cat-mobster-ti-9mm-suppressor-spooky-1-16lh-qd/", "mode": "ld"},
    {"name": f"{MOB} Ti HUB @ Winter Timber", "url": "https://wintertimberoutdoors.com/cat-mob-ti-9mm-supressor-black-w-1-2x28-hub-mount-mob-ti-hub/", "mode": "og"},
    {"name": f"{MOB} @ White Rhino Arms", "url": "https://whiterhinoarms.com/product/cat-mobster-suppressor/", "mode": "ld"},
    {"name": f"{MOB} Ti HUB @ Ventura Munitions", "url": "https://www.venturamunitions.com/specter-cat-mob-titanium-9mm-blk-suppressor/", "mode": "ld"},
    {"name": f"{MOB} Inconel HUB @ Kombat Solutions", "url": "https://www.kombatsolutions.com/product/cat-mob-hub-718-inconel-9mm-36-cal-suppressor-black", "out": ["out of stock"]},
    {"name": f"{MOB} Ti HUB @ Gas & Brass Armory", "url": "https://www.gbaguns.com/product/cat-mob-hub-ti-9mm-black/", "mode": "ld"},
    {"name": f"{MOB} Ti QD @ Beaverdick Defense", "url": "https://beaverdickdefense.com/product/c-a-t-mobster-ti-qd/", "out": ["email me when available"]},
    {"name": f"{MOB} Ti HUB @ Beaverdick Defense", "url": "https://beaverdickdefense.com/product/c-a-t-mobster-ti-hub/", "out": ["email me when available"]},
    {"name": f"{MOB} Inconel HUB @ Beaverdick Defense", "url": "https://beaverdickdefense.com/product/c-a-t-mobster-inconel-hub/", "out": ["email me when available"]},
    {"name": f"{MOB} Ti HUB @ Primary Arms", "url": "https://www.primaryarms.com/cat-mob-9mm-titanium-hub-suppressor", "out": ["email me when in stock", "out of stock"]},
    {"name": f"{MOB} Ti HUB @ Blackstone Shooting", "url": "https://blackstoneshooting.com/cat-mob-hub-ti-9mm-direct-thread-black-850059086155/", "mode": "ld"},
]

# Price-drop alerts: gun.deals compares prices across many stores (searched by UPC barcode).
# You get an alert when the cheapest IN-STOCK price is below your target.
DEALS = [
    {"name": "BOE IncoLite 9M", "upc": "766897411014", "target": 650},
    {"name": "CAT SC-B1", "upc": "850059086346", "target": 1190},
    {"name": "CAT MOB Ti HUB", "upc": "850059086155", "target": 980},
    {"name": "CAT MOB Ti QD", "upc": "850059086162", "target": 980},
    # Price-gated: only alerts when an in-stock offer is UNDER the target
    {"name": "Geissele Super Duty MOD1 11.5 Black", "upc": "810081134514", "target": 2000, "only_below": True},
]

# Posted deals on gun.deals: catches every version (Ti / Inconel 718, HUB / QD) when a deal goes up.
# A title must contain ALL words in "must" to count.
DEAL_SEARCHES = [
    {"name": "CAT MOB (any version)", "query": "cat mob", "must": ["mob"], "target": 980},
    {"name": "BOE IncoLite 9M", "query": "incolite 9m", "must": ["incolite", "9m"], "target": 650},
    {"name": "CAT SC-B1", "query": "street crack", "must": ["street crack"], "target": 1190},
    {"name": "Geissele Super Duty MOD1 11.5 Black", "query": "geissele super duty mod1 pistol", "must": ["super duty", "11.5"], "target": 2000, "only_below": True},
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}


def page_price(raw):
    """Best guess at the main product price on a store page, or None."""
    import re
    for pat in (r'itemprop="price"\s+content="\$?([\d,]+(?:\.\d+)?)"',
                r'(?:product:price:amount|og:price:amount)"\s+content="([\d,.]+)"',
                r'"price"\s*:\s*"?([\d]+(?:\.\d+)?)'):
        m = re.search(pat, raw)
        if m:
            try:
                return float(m.group(1).replace(",", ""))
            except ValueError:
                pass
    return None


def check(p):
    """Return (status, detail). status is in / preorder / out / error."""
    import re
    try:
        r = requests.get(p["url"], headers=HEADERS, timeout=30)
    except Exception as e:
        return "error", str(e)[:80]
    if r.status_code != 200:
        return "error", f"HTTP {r.status_code}"
    raw = r.text
    p["_price"] = page_price(raw)
    html = raw.lower()
    if len(html) < 2000 or "just a moment" in html or "cf-challenge" in html:
        return "error", f"blocked (len {len(html)})"
    mode = p.get("mode", "out")
    if mode == "ld":
        found = set(re.findall(r"schema\.org/(InStock|OutOfStock|PreOrder|BackOrder|SoldOut|LimitedAvailability|Discontinued)", raw))
        if not found:
            return "error", "no product data"
        if found & {"OutOfStock", "SoldOut", "Discontinued"}:
            return "out", ""
        if found & {"InStock", "LimitedAvailability"}:
            return "in", ""
        return "preorder", "/".join(sorted(found))
    if mode == "og":
        m = re.search(r'(?:product:availability|og:availability)"\s+content="([^"]+)"', raw)
        if not m:
            return "error", "no availability tag"
        v = m.group(1).lower().replace(" ", "")
        if v in ("oos", "outofstock", "soldout"):
            return "out", ""
        if v in ("instock", "available"):
            return "in", ""
        return "preorder", v
    if mode == "stock":
        if re.search(r"stock available:\s*([1-9]\d*)", html):
            return "in", ""
        return ("out", "") if "stock available" in html else ("error", "no stock count")
    if any(phrase in html for phrase in p["out"]):
        return "out", ""
    return "in", ""


def gun_deals_offers(upc):
    """Return list of (store, price, link) for IN-STOCK offers on gun.deals, or None if unreadable."""
    import html as h
    import re
    try:
        r = requests.get(f"https://gun.deals/search/apachesolr_search/{upc}", headers=HEADERS, timeout=30)
    except Exception:
        return None
    if r.status_code != 200 or "price-compare" not in r.text:
        return None
    offers = []
    for row in re.findall(r"<tr\s[^>]*data-price=.*?</tr>", r.text, flags=re.S):
        tag = row[: row.find(">")]
        if "is-oos" in tag:
            continue
        price = re.search(r'data-price="([\d.]+)"', tag)
        store = re.search(r'data-ga-event-label="([^"]+)"', row)
        link = re.search(r'href="(https://gun\.deals/merchant-deals/[^"]+)"', row)
        if price and float(price.group(1)) > 0:
            offers.append((h.unescape(store.group(1)) if store else "a store", float(price.group(1)),
                           link.group(1) if link else f"https://gun.deals/search/apachesolr_search/{upc}"))
    return sorted(offers, key=lambda o: o[1])


def posted_deals(query, must):
    """Return list of (title, link, live, price) for deal posts on gun.deals matching all words in `must`."""
    import html as h
    import re
    try:
        r = requests.get("https://gun.deals/search/apachesolr_search/" + requests.utils.quote(query),
                         headers=HEADERS, timeout=30)
    except Exception:
        return None
    if r.status_code != 200:
        return None
    out = []
    for tile in r.text.split('<div class="tile tile--product"')[1:]:
        tile = tile[:8000]
        name = re.search(r'itemprop="name">(.*?)<', tile, flags=re.S)
        href = re.search(r'href="(/product/[^"#]+)"', tile)
        if not name or not href:
            continue
        title = re.sub(r"\s+", " ", h.unescape(name.group(1))).strip()
        if not all(w in title.lower() for w in must):
            continue
        price = re.search(r'itemprop="price" content="([\d.]+)"', tile)
        live = "is-exp" not in tile and "is-oos" not in tile and "schema.org/OutOfStock" not in tile
        out.append((title, "https://gun.deals" + href.group(1), live, float(price.group(1)) if price else None))
    return out


def notify(title, message, url=None, priority="high"):
    if "--dry" in sys.argv:
        print("WOULD ALERT:", title)
        return
    headers = {"Title": title, "Priority": priority, "Tags": "rotating_light"}
    if url:
        headers["Click"] = url
    requests.post(f"https://ntfy.sh/{NTFY_TOPIC}", data=message.encode(), headers=headers, timeout=30)


def main():
    try:
        state = json.load(open(STATE_FILE))
    except Exception:
        state = {}

    test = "--test" in sys.argv
    for p in PRODUCTS:
        status, detail = check(p)
        print(f"{p['name']}: {status} {detail}")
        prev = state.get(p["name"])
        if "max_price" in p:
            price = p.get("_price")
            print(f"   price: {price}")
            ok = status == "in" and price is not None and price < p["max_price"]
            key = "under_" + p["name"]
            if ok and not state.get(key):
                notify(f"UNDER ${p['max_price']:,}: {p['name']}", f"In stock at ${price:,.2f}. Tap to open.", url=p["url"])
            state[key] = ok
            if status in ("in", "out", "preorder"):
                state[p["name"]] = status
            continue
        # Alert only when it changes, and at most once every 3 hours per item,
        # so a store page that flickers in/out can't spam you.
        cool_key = "alerted_at_" + p["name"]
        cooled = time.time() - state.get(cool_key, 0) > 3 * 3600
        if status == "in" and prev != "in" and cooled:
            notify("IN STOCK: " + p["name"], f"Tap to open: {p['url']}", url=p["url"])
            state[cool_key] = time.time()
        elif status == "preorder" and prev not in ("in", "preorder") and cooled:
            notify("CAN ORDER (pre-order/backorder): " + p["name"],
                   f"Not in stock yet, but you can order now to get in line. Tap to open: {p['url']}", url=p["url"])
            state[cool_key] = time.time()
        if status in ("in", "out", "preorder"):
            state[p["name"]] = status

    # gun.deals: any store showing it in stock, plus price-drop alerts
    for d in DEALS:
        offers = gun_deals_offers(d["upc"])
        if offers is None:
            print(f"gun.deals {d['name']}: couldn't read")
            continue
        print(f"gun.deals {d['name']}: {len(offers)} in stock " + ", ".join(f"{o[0]} ${o[1]:.0f}" for o in offers[:5]))
        seen = set(state.get("gd_instock_" + d["name"], []))
        now = set(o[0] for o in offers)
        for store, price, link in offers:
            if store not in seen and not d.get("only_below"):  # newly in stock -> tell him, whatever the price
                deal = " (below your target!)" if price < d["target"] else ""
                notify(f"IN STOCK: {d['name']} @ {store}", f"${price:,.2f}{deal}. Tap to open.", url=link)
        state["gd_instock_" + d["name"]] = sorted(now)
        if offers:
            store, price, link = offers[0]
            last = state.get("gd_alerted_price_" + d["name"])
            if price < d["target"] and (last is None or price < last):
                notify(f"PRICE DROP: {d['name']} ${price:,.2f}", f"Cheapest in stock: {store}. Your target: under ${d['target']:,}. Tap to open.", url=link)
                state["gd_alerted_price_" + d["name"]] = price
            elif price >= d["target"]:
                state.pop("gd_alerted_price_" + d["name"], None)

    # gun.deals posted deals (covers every version)
    for d in DEAL_SEARCHES:
        deals = posted_deals(d["query"], d["must"])
        if deals is None:
            print(f"deal posts {d['name']}: couldn't read")
            continue
        key = "posted_" + d["name"]
        seen = set(state.get(key, []))
        live = [x for x in deals if x[2]]
        print(f"deal posts {d['name']}: {len(deals)} found, {len(live)} in stock")
        for title, link, _, price in live:
            if d.get("only_below") and not (price and price < d["target"]):
                continue
            if link not in seen:
                deal = " (below your target!)" if price and price < d["target"] else ""
                notify(f"NEW DEAL: {d['name']}", title[:200] + deal + ". Tap to open.", url=link)
                seen.add(link)
        state[key] = sorted(seen)[-200:]

    if test:
        notify("Restock bot is working", "Test alert. You'll get one like this when something restocks.", priority="default")

    json.dump(state, open(STATE_FILE, "w"), indent=2)


if __name__ == "__main__":
    main()
