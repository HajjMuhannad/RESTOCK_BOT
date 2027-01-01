import requests, os
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
     "Accept-Language": "en-US,en;q=0.9", "Accept": "text/html,application/xhtml+xml"}
os.makedirs("probe/wa", exist_ok=True)
for name, q in [("boe", "incolite 9m"), ("sc", "street crack"), ("mob", "cat mob"), ("gei", "super duty mod1")]:
    t = requests.get("https://www.wikiarms.com/search", params={"q": q}, headers=H, timeout=30).text
    open(f"probe/wa/{name}.html", "w").write(t)
t = requests.get("https://www.wikiarms.com/group/suppressors", headers=H, timeout=30).text
open("probe/wa/group.html", "w").write(t)
