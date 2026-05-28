import httpx
from bs4 import BeautifulSoup

headers = {"User-Agent": "Mozilla/5.0"}
url = "https://www.tff.org/Default.aspx?pageId=198"
resp = httpx.get(url, headers=headers, follow_redirects=True, timeout=15)
soup = BeautifulSoup(resp.text, "lxml")

all_tables = soup.find_all("table")
print(f"Toplam tablo: {len(all_tables)}")
for i, table in enumerate(all_tables):
    rows = table.find_all("tr")
    if rows:
        cols = rows[0].find_all(["th", "td"])
        headers_text = [c.get_text(strip=True)[:30] for c in cols[:5]]
        print(f"Tablo {i}: {len(rows)} satir, baslik: {headers_text}")

with open("tff_page.html", "w", encoding="utf-8") as f:
    f.write(resp.text)
print("Sayfa kaydedildi: tff_page.html")
