import httpx
import time
import os
from datetime import date, datetime
from database import SessionLocal
from models import League, Team, Standing, Match, PlayerStat

SPORTSDB_BASE = "https://www.thesportsdb.com/api/v1/json/3"
API_KEY = os.getenv("SPORTSDB_API_KEY", "3")  # "3" = free test key
POPULAR_LEAGUES = {
    "4328": "English Premier League",
    "4335": "Spanish La Liga",
    "4334": "Italian Serie A",
    "4331": "German Bundesliga",
    "4337": "French Ligue 1",
    "4344": "Turkish Super Lig",
    "4346": "Dutch Eredivisie",
    "4330": "Portuguese Liga",
    "4332": "Scottish Premiership",
    "4340": "Belgian Pro League",
    "4347": "Greek Super League",
    "4336": "Swiss Super League",
    "4349": "Austrian Bundesliga",
    "4351": "Danish Superliga",
    "4355": "Swedish Allsvenskan",
    "4356": "Norwegian Eliteserien",
    "4354": "Polish Ekstraklasa",
    "4362": "Russian Premier League",
    "4366": "American MLS",
    "4363": "Mexican Liga MX",
    "4339": "Argentinian Primera",
    "4348": "Brazilian Serie A",
    "4361": "Chilean Primera",
    "4384": "Saudi Professional League",
    "4387": "Japanese J-League",
    "4389": "Australian A-League",
    "4372": "South African PSL",
    "4385": "Chinese Super League",
    "4386": "Indian Super League",
    "4388": "South Korean K-League",
}

LEAGUE_COUNTRIES = {
    "4328": "England", "4335": "Spain", "4334": "Italy", "4331": "Germany",
    "4337": "France", "4344": "Turkey", "4346": "Netherlands", "4330": "Portugal",
    "4332": "Scotland", "4340": "Belgium", "4347": "Greece", "4336": "Switzerland",
    "4349": "Austria", "4351": "Denmark", "4355": "Sweden", "4356": "Norway",
    "4354": "Poland", "4362": "Russia", "4366": "USA", "4363": "Mexico",
    "4339": "Argentina", "4348": "Brazil", "4361": "Chile", "4384": "Saudi Arabia",
    "4387": "Japan", "4389": "Australia", "4372": "South Africa",
    "4385": "China", "4386": "India", "4388": "South Korea",
}

LEAGUE_CONTINENTS = {
    "4328": "Europe", "4335": "Europe", "4334": "Europe", "4331": "Europe",
    "4337": "Europe", "4344": "Europe", "4346": "Europe", "4330": "Europe",
    "4332": "Europe", "4340": "Europe", "4347": "Europe", "4336": "Europe",
    "4349": "Europe", "4351": "Europe", "4355": "Europe", "4356": "Europe",
    "4354": "Europe", "4362": "Europe", "4366": "North America", "4363": "North America",
    "4339": "South America", "4348": "South America", "4361": "South America",
    "4384": "Asia", "4387": "Asia", "4389": "Oceania", "4372": "Africa",
    "4385": "Asia", "4386": "Asia", "4388": "Asia",
}

LEAGUE_TYPES = {
    "4328": "league", "4335": "league", "4334": "league", "4331": "league",
    "4337": "league", "4344": "league", "4346": "league", "4330": "league",
    "4332": "league", "4340": "league", "4347": "league", "4336": "league",
    "4349": "league", "4351": "league", "4355": "league", "4356": "league",
    "4354": "league", "4362": "league", "4366": "league", "4363": "league",
    "4339": "league", "4348": "league", "4361": "league", "4384": "league",
    "4387": "league", "4389": "league", "4372": "league",
    "4385": "league", "4386": "league", "4388": "league",
}


def _get(endpoint: str) -> dict | None:
    url = f"{SPORTSDB_BASE}/{endpoint}"
    try:
        resp = httpx.get(url, timeout=15)
        if resp.status_code == 200:
            return resp.json()
    except Exception as e:
        print(f"  SportsDB error: {e}")
    return None


def fetch_standings(league_id: str, season: str = "2024-2025"):
    """Fetch standings for a league."""
    data = _get(f"lookuptable.php?l={league_id}&s={season}")
    if not data:
        # Try without season
        data = _get(f"lookuptable.php?l={league_id}")

    table = data.get("table", []) if data else []
    standings = []
    for row in table:
        standings.append({
            "position": int(row.get("rank", 0)),
            "team_name": row.get("strTeam", ""),
            "team_badge": row.get("strBadge", ""),
            "played": int(row.get("intPlayed", 0)),
            "won": int(row.get("intWin", 0)),
            "drawn": int(row.get("intDraw", 0)),
            "lost": int(row.get("intLoss", 0)),
            "goals_for": int(row.get("intGoalsFor", 0)),
            "goals_against": int(row.get("intGoalsAgainst", 0)),
            "points": int(row.get("intPoints", 0)),
        })
    return standings


def fetch_matches(league_id: str, season: str = "2024-2025"):
    """Fetch matches for a league by round."""
    all_matches = []
    for round_num in range(1, 39):
        data = _get(f"eventsround.php?id={league_id}&r={round_num}&s={season}")
        if not data:
            break
        events = data.get("events", [])
        if not events:
            break
        for event in events:
            match_date = None
            match_time = None
            date_str = event.get("dateEvent", "")
            time_str = event.get("strTime", "")
            if date_str:
                try:
                    dt = datetime.strptime(date_str, "%Y-%m-%d")
                    match_date = dt.date()
                except ValueError:
                    pass
            if time_str:
                try:
                    t = datetime.strptime(time_str[:5], "%H:%M")
                    match_time = t.time()
                except ValueError:
                    pass

            home_score = event.get("intHomeScore")
            away_score = event.get("intAwayScore")
            status = "scheduled"
            if home_score and away_score:
                if home_score.isdigit() and away_score.isdigit():
                    status = "finished"
                else:
                    home_score = None
                    away_score = None

            all_matches.append({
                "home_team": event.get("strHomeTeam", ""),
                "away_team": event.get("strAwayTeam", ""),
                "home_score": int(home_score) if home_score and str(home_score).isdigit() else None,
                "away_score": int(away_score) if away_score and str(away_score).isdigit() else None,
                "status": status,
                "match_date": match_date,
                "match_time": match_time,
                "week": round_num,
                "round": f"Round {round_num}",
                "season": season,
            })
        time.sleep(0.3)
    return all_matches


def fetch_team_details(team_name: str):
    """Fetch detailed team info from TheSportsDB."""
    data = _get(f"searchteams.php?t={team_name}")
    if not data:
        return None
    teams = data.get("teams", [])
    return teams[0] if teams else None


def save_league(db, api_id: str) -> League | None:
    existing = db.query(League).filter(League.tm_code == api_id).first()
    if existing:
        return existing

    league = League(
        tm_code=api_id,
        name=POPULAR_LEAGUES.get(api_id, api_id),
        country=LEAGUE_COUNTRIES.get(api_id, ""),
        continent=LEAGUE_CONTINENTS.get(api_id, "Europe"),
        type=LEAGUE_TYPES.get(api_id, "league"),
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
                logo_url=item.get("team_badge"),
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
                week=item["week"],
                round=item.get("round"),
                season=item["season"],
            )
            db.add(match)
    db.commit()


def enrich_teams():
    """Enrich team details from TheSportsDB."""
    db = SessionLocal()
    try:
        teams = db.query(Team).filter(Team.logo_url.is_(None)).all()
        print(f"Enriching {len(teams)} teams...")

        for team in teams:
            details = fetch_team_details(team.name)
            if details:
                if not team.logo_url:
                    team.logo_url = details.get("strBadge") or details.get("strLogo")
                if not team.country:
                    team.country = details.get("strCountry")
                if not team.stadium:
                    team.stadium = details.get("strStadium")
                if not team.coach:
                    team.coach = details.get("strManager")
                cap = details.get("intStadiumCapacity")
                if cap and str(cap).isdigit():
                    team.capacity = int(cap)
                founded = details.get("intFormedYear")
                if founded and str(founded).isdigit():
                    team.founded_year = int(founded)
                db.flush()
            time.sleep(0.2)

        db.commit()
        print("Team enrichment complete")
    finally:
        db.close()


def update_all():
    """Main entry: sync all data from TheSportsDB."""
    db = SessionLocal()
    try:
        for api_id, name in POPULAR_LEAGUES.items():
            league = save_league(db, api_id)
            print(f"Syncing {name}...")

            standings = fetch_standings(api_id)
            if standings:
                save_standings(db, league.id, standings)
                print(f"  Standings: {len(standings)} teams")

            matches = fetch_matches(api_id)
            if matches:
                save_matches(db, league.id, matches)
                print(f"  Matches: {len(matches)}")

            time.sleep(0.5)

        print("SportsDB sync complete!")
    finally:
        db.close()
