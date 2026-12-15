import json, re, requests
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
     "Accept-Language": "en-US,en;q=0.9", "Accept": "text/html,application/xhtml+xml"}
out = []
for line in open("probe/urls.txt"):
    if not line.strip(): continue
    prod, store, url = line.strip().split("|", 2)
    r = {"store": store, "url": url}
    try:
        resp = requests.get(url, headers=H, timeout=30)
        t = resp.text; low = t.lower()
        r["status"] = resp.status_code; r["len"] = len(t); r["final"] = resp.url
        r["title"] = (re.search(r"<title[^>]*>(.*?)</title>", t, re.S | re.I) or [None, ""])[1].strip()[:80]
        r["avail"] = sorted(set(re.findall(r'schema\.org/(InStock|OutOfStock|PreOrder|BackOrder|SoldOut|LimitedAvailability|Discontinued)', t)))
        r["og"] = re.findall(r'(?:product:availability|og:availability)"\s+content="([^"]+)"', t)[:2]
        r["ldprice"] = re.findall(r'"price"\s*:\s*"?([\d.,]+)', t)[:5]
        r["ogprice"] = re.findall(r'(?:product:price:amount|og:price:amount)"\s+content="([^"]+)"', t)[:3]
        r["itemprop"] = re.findall(r'itemprop="price"\s+content="([^"]+)"', t)[:3]
        r["dollar"] = re.findall(r'\$\s?([12],\d{3}\.\d{2})', t)[:6]
        r["phrases"] = [p for p in ["out of stock", "in stock", "add to cart", "sold out", "notify me", "see price in cart", "get notified"] if p in low]
        r["gd_rows"] = len(re.findall(r'data-price=', t))
    except Exception as e:
        r["error"] = str(e)[:100]
    out.append(r)
json.dump(out, open("probe/results.json", "w"), indent=1)
