import json, re, requests, html as h
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
     "Accept-Language": "en-US,en;q=0.9", "Accept": "text/html,application/xhtml+xml"}
out = {"pages": [], "gundeals": {}}
for line in open("probe/urls.txt"):
    if not line.strip(): continue
    prod, store, url = line.strip().split("|", 2)
    r = {"store": store, "url": url}
    try:
        resp = requests.get(url, headers=H, timeout=30)
        t = resp.text; low = t.lower()
        r.update(status=resp.status_code, len=len(t), final=resp.url,
                 title=(re.search(r"<title[^>]*>(.*?)</title>", t, re.S | re.I) or [None, ""])[1].strip()[:80],
                 avail=sorted(set(re.findall(r'schema\.org/(InStock|OutOfStock|PreOrder|BackOrder|SoldOut|LimitedAvailability|Discontinued)', t))),
                 og=re.findall(r'(?:product:availability|og:availability)"\s+content="([^"]+)"', t)[:2],
                 phrases=[p for p in ["out of stock", "in stock", "add to cart", "backorder", "sold out", "notify me", "waitlist", "email me when"] if p in low])
        if "wikiarms" in url:
            r["links"] = sorted(set(re.findall(r'href="(/[^"]*(?:search|suppress|product|item)[^"]*)"', t)))[:25]
    except Exception as e:
        r["error"] = str(e)[:100]
    out["pages"].append(r)
for name, upc in [("BOE", "766897411014"), ("SC-B1", "850059086346"), ("MOB Ti HUB", "850059086155"), ("MOB Ti QD", "850059086162"), ("Geissele", "810081134514")]:
    try:
        t = requests.get(f"https://gun.deals/search/apachesolr_search/{upc}", headers=H, timeout=30).text
        rows = []
        for row in re.findall(r"<tr\s[^>]*data-price=.*?</tr>", t, flags=re.S):
            tag = row[:row.find(">")]
            st = re.search(r'data-ga-event-label="([^"]+)"', row)
            pr = re.search(r'data-price="([\d.]+)"', tag)
            rows.append([h.unescape(st.group(1)) if st else "?", pr.group(1) if pr else "?", "OOS" if "is-oos" in tag else "IN"])
        out["gundeals"][name] = rows
    except Exception as e:
        out["gundeals"][name] = str(e)
json.dump(out, open("probe/results.json", "w"), indent=1)
