import httpx
from bs4 import BeautifulSoup

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

url = "https://www.transfermarkt.com/wettbewerbe/national/wettbewerbe"
resp = httpx.get(url, headers=headers, follow_redirects=True, timeout=15)
print(f"Status: {resp.status_code}")

soup = BeautifulSoup(resp.text, "lxml")

# Find league table
table = soup.find("table", {"class": "items"})
if table:
    rows = table.find_all("tr")
    print(f"Total rows: {len(rows)}")
    leagues = []
    for row in rows[1:]:
        cols = row.find_all("td")
        if len(cols) >= 4:
            league_name = cols[1].get_text(strip=True) if cols[1] else ""
            country = cols[0].get_text(strip=True) if cols[0] else ""
            # Try to find league ID from link
            link = cols[1].find("a") if cols[1] else None
            href = link.get("href", "") if link else ""
            # Extract league code from href like /super-lig/startseite/wettbewerb/TR1
            code = ""
            if "/wettbewerb/" in href:
                code = href.split("/wettbewerb/")[-1].split("/")[0]
            leagues.append({"name": league_name, "country": country, "code": code})
            print(f"{country:30s} {league_name:40s} {code}")
else:
    print("No table found")
    # Try alternate selectors
    links = soup.find_all("a", href=lambda h: h and "/wettbewerb/" in h)
    print(f"\nFound {len(links)} league links")
    for link in links[:20]:
        href = link.get("href", "")
        code = href.split("/wettbewerb/")[-1].split("/")[0]
        print(f"{link.get_text(strip=True):40s} {code}")
