import httpx, json

r = httpx.get("https://www.thesportsdb.com/api/v1/json/3/all_leagues.php", timeout=15)
data = r.json()
leagues = data.get("leagues", [])
print(f"Total leagues: {len(leagues)}")

turkey = [l for l in leagues if l.get("strCountry", "").lower() == "turkey"]
print(f"Turkey leagues: {len(turkey)}")
if turkey:
    for l in turkey[:5]:
        print(f'  {l["strLeague"]} (ID: {l["idLeague"]})')
else:
    tr = [l for l in leagues if l.get("strCountry", "").upper() == "TR"]
    print(f"TR leagues: {len(tr)}")
    tr_league = [l for l in leagues if "turkey" in l.get("strLeague", "").lower()]
    print(f"Turkey in name: {len(tr_league)}")

print("\nFirst 5 leagues:")
for l in leagues[:5]:
    print(json.dumps(l, indent=2))
