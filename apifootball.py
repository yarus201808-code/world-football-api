import os
import time
import httpx
from datetime import date, datetime
from database import SessionLocal
from models import League, Team, Standing, Match, PlayerStat

API_KEY = os.getenv("RAPIDAPI_KEY", "")
BASE_URL = "https://api-football-v1.p.rapidapi.com/v3"

HEADERS = {
    "x-rapidapi-key": API_KEY,
    "x-rapidapi-host": "api-football-v1.p.rapidapi.com",
}

SESSION = 2024  # current season


def _get(resource: str, params: dict = None):
    if not API_KEY:
        print("RAPIDAPI_KEY not set, skipping API-Football")
        return None
    try:
        resp = httpx.get(
            f"{BASE_URL}/{resource}",
            headers=HEADERS,
            params=params,
            timeout=20,
        )
        if resp.status_code == 200:
            return resp.json()
        print(f"  API-Football {resp.status_code}: {resp.text[:100]}")
    except Exception as e:
        print(f"  API-Football error: {e}")
    return None


def fetch_leagues():
    """Fetch all major leagues from API-Football."""
    data = _get("leagues", {"current": "true"})
    if not data:
        return []

    leagues = []
    for item in data.get("response", []):
        league = item.get("league", {})
        country = item.get("country", {})
        leagues.append({
            "id": league.get("id"),
            "name": league.get("name"),
            "country": country.get("name", ""),
            "continent": _map_continent(country.get("code", "")),
            "logo": league.get("logo"),
            "type": "league" if league.get("type") == "League" else "cup",
        })
    return leagues


def _map_continent(code: str) -> str:
    europe = ["GB", "ES", "IT", "DE", "FR", "PT", "NL", "BE", "TR", "GR", "CH", "AT",
              "RU", "UA", "PL", "CZ", "DK", "SE", "NO", "FI", "HR", "RS", "RO", "BG",
              "HU", "SK", "SI", "IE", "SC", "IS", "LT", "LV", "EE"]
    asia = ["SA", "AE", "QA", "IR", "JP", "KR", "CN", "IN", "MY", "TH", "VN", "UZ"]
    africa = ["EG", "MA", "TN", "ZA", "NG", "GH", "SN", "CI", "CM", "DZ"]
    south_america = ["BR", "AR", "CL", "CO", "PE", "UY", "EC", "PY", "BO", "VE"]
    north_america = ["US", "MX", "CA", "CR"]

    if code in europe:
        return "Europe"
    if code in asia:
        return "Asia"
    if code in africa:
        return "Africa"
    if code in south_america:
        return "South America"
    if code in north_america:
        return "North America"
    if code == "AU":
        return "Oceania"
    return "Europe"


def fetch_standings(league_api_id: int, season: int = SESSION):
    data = _get("standings", {"league": league_api_id, "season": season})
    if not data:
        return []

    standings = []
    for item in data.get("response", []):
        league_standings = item.get("league", {}).get("standings", [])
        for group in league_standings:
            for row in group:
                team = row.get("team", {})
                stats = row
                standings.append({
                    "position": stats.get("rank", 0),
                    "team_name": team.get("name", ""),
                    "team_logo": team.get("logo", ""),
                    "played": stats.get("all", {}).get("played", 0),
                    "won": stats.get("all", {}).get("win", 0),
                    "drawn": stats.get("all", {}).get("draw", 0),
                    "lost": stats.get("all", {}).get("lose", 0),
                    "goals_for": stats.get("all", {}).get("goals", {}).get("for", 0),
                    "goals_against": stats.get("all", {}).get("goals", {}).get("against", 0),
                    "points": stats.get("points", 0),
                })
    return standings


def fetch_team_details(team_api_id: int):
    data = _get("teams", {"id": team_api_id})
    if not data:
        return {}
    team_info = data.get("response", [{}])[0].get("team", {})
    venue = data.get("response", [{}])[0].get("venue", {})
    return {
        "name": team_info.get("name", ""),
        "short_name": team_info.get("code", ""),
        "logo_url": team_info.get("logo", ""),
        "country": team_info.get("country", ""),
        "founded_year": team_info.get("founded"),
        "stadium": venue.get("name"),
        "capacity": venue.get("capacity"),
    }


def fetch_matches(league_api_id: int, season: int = SESSION, status: str = None):
    params = {"league": league_api_id, "season": season}
    if status:
        params["status"] = status
    data = _get("fixtures", params)
    if not data:
        return []

    matches = []
    for item in data.get("response", []):
        fixture = item.get("fixture", {})
        teams = item.get("teams", {})
        goals = item.get("goals", {})
        status_data = fixture.get("status", {})

        match_date = None
        match_time = None
        date_str = fixture.get("date", "")
        if date_str:
            try:
                dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
                match_date = dt.date()
                match_time = dt.time()
            except ValueError:
                match_date = date.today()

        status_map = {
            "NS": "scheduled",
            "LIVE": "live",
            "HT": "live",
            "FT": "finished",
            "AET": "finished",
            "PEN": "finished",
            "CANC": "cancelled",
            "PST": "postponed",
        }

        matches.append({
            "home_team": teams.get("home", {}).get("name", ""),
            "away_team": teams.get("away", {}).get("name", ""),
            "home_score": goals.get("home"),
            "away_score": goals.get("away"),
            "status": status_map.get(status_data.get("short", ""), "scheduled"),
            "match_date": match_date,
            "match_time": match_time,
            "week": fixture.get("round"),
            "round": fixture.get("round"),
            "season": str(season),
        })
    return matches


def fetch_top_scorers(league_api_id: int, season: int = SESSION):
    data = _get("players/topscorers", {"league": league_api_id, "season": season})
    if not data:
        return []

    players = []
    for item in data.get("response", []):
        player = item.get("player", {})
        statistics = item.get("statistics", [{}])[0]
        team = statistics.get("team", {})
        goals = statistics.get("goals", {})
        cards = statistics.get("cards", {})

        players.append({
            "player_name": player.get("name", ""),
            "team_name": team.get("name", ""),
            "position": statistics.get("games", {}).get("position", ""),
            "nationality": player.get("nationality", ""),
            "goals": goals.get("total", 0),
            "assists": goals.get("assists", 0),
            "appearances": statistics.get("games", {}).get("appearences", 0),
            "yellow_cards": cards.get("yellow", 0),
            "red_cards": cards.get("red", 0),
            "season": str(season),
        })
    return players


def save_league(db, league_data: dict) -> League | None:
    """Save league from API-Football data."""
    existing = db.query(League).filter(League.tm_code == str(league_data["id"])).first()
    if existing:
        return existing

    league = League(
        tm_code=str(league_data["id"]),
        name=league_data["name"],
        country=league_data.get("country", ""),
        continent=league_data.get("continent", "Europe"),
        type=league_data.get("type", "league"),
    )
    db.add(league)
    db.commit()
    db.refresh(league)
    return league


def save_standings(db, league_id: int, standings_data: list):
    db.query(Standing).filter(Standing.league_id == league_id).delete()
    for item in standings_data:
        team = db.query(Team).filter(Team.name == item["team_name"]).first()
        if not team:
            team = Team(
                name=item["team_name"],
                short_name=item["team_name"][:30],
                logo_url=item.get("team_logo"),
            )
            db.add(team)
            db.flush()

        standing = Standing(
            league_id=league_id,
            team_id=team.id,
            position=item["position"],
            played=item["played"],
            won=item["won"],
            drawn=item["drawn"],
            lost=item["lost"],
            goals_for=item["goals_for"],
            goals_against=item["goals_against"],
            points=item["points"],
        )
        db.add(standing)
    db.commit()


def save_matches(db, league_id: int, matches_data: list):
    for item in matches_data:
        home = db.query(Team).filter(Team.name == item["home_team"]).first()
        away = db.query(Team).filter(Team.name == item["away_team"]).first()
        if not home or not away:
            continue

        existing = (
            db.query(Match)
            .filter(
                Match.league_id == league_id,
                Match.home_team_id == home.id,
                Match.away_team_id == away.id,
                Match.match_date == item["match_date"],
                Match.season == item["season"],
            )
            .first()
        )

        if existing:
            if item["home_score"] is not None:
                existing.home_score = item["home_score"]
                existing.away_score = item["away_score"]
                existing.status = item["status"]
        else:
            match = Match(
                league_id=league_id,
                home_team_id=home.id,
                away_team_id=away.id,
                home_score=item["home_score"],
                away_score=item["away_score"],
                status=item["status"],
                match_date=item["match_date"],
                match_time=item["match_time"],
                week=item.get("week") if isinstance(item.get("week"), int) else None,
                round=str(item.get("round", "")) if item.get("round") else None,
                season=item["season"],
            )
            db.add(match)
    db.commit()


def save_top_scorers(db, league_id: int, players_data: list):
    db.query(PlayerStat).filter(PlayerStat.league_id == league_id).delete()
    for item in players_data:
        team = db.query(Team).filter(Team.name == item["team_name"]).first()
        if not team:
            continue
        stat = PlayerStat(
            league_id=league_id,
            team_id=team.id,
            player_name=item["player_name"],
            position=item.get("position"),
            nationality=item.get("nationality"),
            goals=item["goals"],
            assists=item.get("assists", 0),
            appearances=item.get("appearances", 0),
            yellow_cards=item.get("yellow_cards", 0),
            red_cards=item.get("red_cards", 0),
            season=item["season"],
        )
        db.add(stat)
    db.commit()


def update_all_from_apifootball():
    """Main entry point: fetch all data from API-Football."""
    if not API_KEY:
        print("RAPIDAPI_KEY not set. Set it in .env file.")
        return

    db = SessionLocal()
    try:
        print("Fetching leagues from API-Football...")
        leagues_data = fetch_leagues()
        print(f"  Found {len(leagues_data)} leagues")

        # Save top 50 popular leagues
        for league_data in leagues_data[:50]:
            league = save_league(db, league_data)
            if not league:
                continue

            api_id = int(league.tm_code)
            print(f"  {league.name} (API ID: {api_id})...")

            standings = fetch_standings(api_id)
            if standings:
                save_standings(db, league.id, standings)
                print(f"    Standings: {len(standings)} teams")

            matches = fetch_matches(api_id)
            if matches:
                save_matches(db, league.id, matches)
                print(f"    Matches: {len(matches)}")

            scorers = fetch_top_scorers(api_id)
            if scorers:
                save_top_scorers(db, league.id, scorers)
                print(f"    Top scorers: {len(scorers)}")

            time.sleep(0.5)

        print("API-Football sync complete!")
    finally:
        db.close()
