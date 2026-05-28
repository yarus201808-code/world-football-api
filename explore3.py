import httpx
from bs4 import BeautifulSoup

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}

url = "https://www.transfermarkt.com/wettbewerbe/national/wettbewerbe"
resp = httpx.get(url, headers=headers, follow_redirects=True, timeout=15)
soup = BeautifulSoup(resp.text, "lxml")

links = soup.find_all("a", href=lambda h: h and "/wettbewerb/" in h)
leagues = []
for link in links:
    href = link.get("href", "")
    code = href.split("/wettbewerb/")[-1].split("/")[0]
    name = link.get_text(strip=True)
    if code and name and len(code) <= 6 and not any(c.isdigit() for c in code[:2]):
        leagues.append({"code": code, "name": name})

# Remove duplicates
seen = set()
unique = []
for l in leagues:
    if l["code"] not in seen:
        seen.add(l["code"])
        unique.append(l)

print(f"Total unique leagues: {len(unique)}")
for l in unique:
    print(f"{l['code']:6s} {l['name']}")
