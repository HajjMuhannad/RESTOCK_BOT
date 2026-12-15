import json, re, requests
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
     "Accept-Language": "en-US,en;q=0.9", "Accept": "text/html,application/xhtml+xml"}
out = []
for line in open("probe/urls.txt"):
    if not line.strip(): continue
    prod, store, url = line.strip().split("|", 2)
    r = {"prod": prod, "store": store, "url": url}
    try:
        resp = requests.get(url, headers=H, timeout=30)
        t = resp.text; low = t.lower()
        r["status"] = resp.status_code; r["len"] = len(t); r["final"] = resp.url
        r["title"] = (re.search(r"<title[^>]*>(.*?)</title>", t, re.S | re.I) or [None, ""])[1].strip()[:90]
        r["avail"] = sorted(set(re.findall(r'schema\.org/(InStock|OutOfStock|PreOrder|BackOrder|SoldOut|LimitedAvailability|Discontinued)', t)))
        r["og"] = re.findall(r'(?:product:availability|og:availability)"\s+content="([^"]+)"', t)[:2]
        r["phrases"] = [p for p in ["out of stock", "in stock", "add to cart", "backorder", "pre-order", "sold out", "notify me", "waitlist", "email me when", "stock available", "call to order", "special order"] if p in low]
        if "product-listings" in url or "search-results" in url:
            for m in re.finditer(r"mob", low):
                r.setdefault("snips", []).append(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t[max(0, m.start()-300):m.start()+400]))[:300])
                if len(r["snips"]) > 4: break
    except Exception as e:
        r["error"] = str(e)[:100]
    out.append(r)
json.dump(out, open("probe/results.json", "w"), indent=1)
