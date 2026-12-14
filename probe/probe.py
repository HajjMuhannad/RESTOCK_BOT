import json, re, sys, requests, html as h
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
        r["status"] = resp.status_code; r["len"] = len(t)
        r["avail"] = sorted(set(re.findall(r'schema\.org/(InStock|OutOfStock|PreOrder|BackOrder|SoldOut|LimitedAvailability|Discontinued|InStoreOnly)', t)))
        r["og"] = re.findall(r'(?:product:availability|og:availability)"\s+content="([^"]+)"', t)[:2]
        r["blocked"] = any(k in low for k in ["just a moment", "cf-challenge", "captcha", "access denied", "are you a human"])
        r["phrases"] = [p for p in ["out of stock", "in stock", "add to cart", "backorder", "pre-order", "preorder", "sold out", "notify me", "waitlist", "unavailable"] if p in low]
    except Exception as e:
        r["error"] = str(e)[:100]
    print(json.dumps(r)); out.append(r)
json.dump(out, open("probe/results.json", "w"), indent=1)
