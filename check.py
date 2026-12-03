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
        "name": "CAT SC-B1 @ Down Range",
        "url": "https://downrangemn.com/product/cat-sc-b1-street-crack/",
        "out": ["out of stock"],
    },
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

    if test:
        notify("Restock bot is working", "Test alert. You'll get one like this when something restocks.", priority="default")

    json.dump(state, open(STATE_FILE, "w"), indent=2)


if __name__ == "__main__":
    main()
