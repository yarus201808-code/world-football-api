import httpx

r = httpx.get("http://127.0.0.1:8000/standings/1")
data = r.json()
print(f"{len(data)} takim")
for d in data[:5]:
    print(f"{d['position']}. {d['team_name']} - {d['points']} puan")
