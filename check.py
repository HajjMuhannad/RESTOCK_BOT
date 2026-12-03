"""Restock checker: no AI, runs free on GitHub Actions, alerts your phone via ntfy."""
import json
import os
import sys

import requests

NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "moe-restock-dbb0b5d05f")
STATE_FILE = "state.json"

# Each product: if ANY of the "out" phrases is on the page, it's out of stock.
# If the page loads fine and none of them are there, it's treated as IN STOCK.
PRODUCTS = [
    {
        "name": "BOE IncoLite 9M @ KYGUNCO",
        "url": "https://www.kygunco.com/product/323045",
        "out": ["get notified", "out of stock"],
    },
    {
        "name": "BOE IncoLite 9M @ AR15Discounts",
        "url": "https://ar15discounts.com/products/boe-suppression-incolite-9m-9mm-inconel-suppressor-black/",
        "out": ['content="out of stock"', "join waitlist"],
    },
    {
        "name": "CAT SC-B1 @ Capitol Armory",
        "url": "https://www.capitolarmory.com/cat-sc-b1-modular-9mm-titanium-suppressor.html",
        "out": ["out of stock", "notification when this product is back in stock"],
    },
    {
        "name": "CAT MOB @ Capitol Armory",
        "url": "https://www.capitolarmory.com/cat-mob-mobster-9mm-pcc-suppressor.html",
        "out": ["out of stock", "notification when this product is back in stock"],
    },
    {
        "name": "CAT SC-B1 @ Down Range",
        "url": "https://downrangemn.com/product/cat-sc-b1-street-crack/",
        "out": ["out of stock"],
    },
]

# Price-drop alerts: gun.deals compares prices across many stores (searched by UPC barcode).
# You get an alert when the cheapest IN-STOCK price is below your target.
DEALS = [
    {"name": "BOE IncoLite 9M", "upc": "766897411014", "target": 650},
    {"name": "CAT SC-B1", "upc": "850059086346", "target": 1190},
    {"name": "CAT MOB Ti HUB", "upc": "850059086155", "target": 980},
    {"name": "CAT MOB Ti QD", "upc": "850059086162", "target": 980},
]

# Posted deals on gun.deals: catches every version (Ti / Inconel 718, HUB / QD) when a deal goes up.
# A title must contain ALL words in "must" to count.
DEAL_SEARCHES = [
    {"name": "CAT MOB (any version)", "query": "cat mob", "must": ["mob"], "target": 980},
    {"name": "BOE IncoLite 9M", "query": "incolite 9m", "must": ["incolite", "9m"], "target": 650},
    {"name": "CAT SC-B1", "query": "street crack", "must": ["street crack"], "target": 1190},
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}


def check(p):
    try:
        r = requests.get(p["url"], headers=HEADERS, timeout=30)
    except Exception as e:
        return "error", str(e)[:80]
    if r.status_code != 200:
        return "error", f"HTTP {r.status_code}"
    html = r.text.lower()
    if any(phrase in html for phrase in p["out"]):
        return "out", ""
    if len(html) < 2000 or "just a moment" in html or "cf-challenge" in html:
        return "error", f"blocked (len {len(html)})"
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
        # Alert only when it changes to in-stock, so you don't get spammed every 15 minutes.
        if status == "in" and prev != "in":
            notify("IN STOCK: " + p["name"], f"Tap to open: {p['url']}", url=p["url"])
        if status in ("in", "out"):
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
            if store not in seen:  # newly in stock at this store -> always tell him, whatever the price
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
