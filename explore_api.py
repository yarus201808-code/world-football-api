import httpx, json

url = "https://www.thesportsdb.com/api/v1/json/3/all_leagues.php"
resp = httpx.get(url, timeout=15)
data = resp.json()
leagues = data.get("leagues", [])

tr_leagues = [l for l in leagues if l.get("strCountry") == "Turkey"]
print(f"Total leagues: {len(leagues)}")
print(f"Turkey leagues: {len(tr_leagues)}")
for l in tr_leagues[:10]:
    print(f'  [{l["idLeague"]}] {l["strLeague"]} ({l.get("strSport", "")})')

popular = ["English Premier League", "La Liga", "Serie A", "Bundesliga", "Ligue 1", "Super Lig"]
for l in leagues:
    if l.get("strLeague") in popular:
        print(f'  [{l["idLeague"]}] {l["strLeague"]} ({l.get("strCountry", "")})')
