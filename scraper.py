import httpx
import time
import re
from datetime import datetime
from bs4 import BeautifulSoup
from database import SessionLocal, engine
from models import Base, League, Team, Standing, Match, PlayerStat
from leagues import LEAGUES

TM_BASE = "https://www.transfermarkt.com"


def init_db():
    Base.metadata.create_all(bind=engine)


def get_headers():
    return {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9,tr;q=0.8",
    }


def discover_slug(league_code: str) -> str:
    """Discover the URL slug for a league by following a redirect."""
    url = f"{TM_BASE}/super-lig/tabelle/wettbewerb/{league_code}"
    try:
        resp = httpx.get(url, headers=get_headers(), follow_redirects=True, timeout=15)
        if resp.status_code == 200:
            parts = str(resp.url).split("/")
            if len(parts) >= 4:
                return parts[3]
    except Exception:
        pass
    return "super-lig"


def fetch_soup(url: str) -> BeautifulSoup | None:
    try:
        resp = httpx.get(url, headers=get_headers(), follow_redirects=True, timeout=20)
        if resp.status_code == 200:
            return BeautifulSoup(resp.text, "lxml")
    except Exception as e:
        print(f"    Error fetching {url}: {e}")
    return None


def scrape_team_details(team_name: str, team_url: str = None):
    if not team_url:
        return {}

    url = f"{TM_BASE}{team_url}" if team_url.startswith("/") else team_url
    try:
        soup = fetch_soup(url)
        if not soup:
            return {}

        details = {}

        flag_img = soup.find("img", {"class": "flaggenrahmen"})
        if flag_img:
            details["country"] = flag_img.get("alt", "")

        stadium_el = soup.find("th", string=re.compile(r"Stadium", re.I))
        if stadium_el:
            stadium_td = stadium_el.find_next("td")
            if stadium_td:
                cap_text = stadium_td.get_text(separator=" ").strip()
                # Stadium name is before last number
                parts = cap_text.rsplit(None, 1)
                if parts:
                    details["stadium"] = parts[0]
                    if parts[-1].replace(".", "").isdigit():
                        details["capacity"] = int(parts[-1].replace(".", ""))

        founded_el = soup.find("th", string=re.compile(r"Founded", re.I))
        if founded_el:
            founded_td = founded_el.find_next("td")
            if founded_td:
                yr_match = re.search(r"(\d{4})", founded_td.get_text(strip=True))
                if yr_match:
                    details["founded_year"] = int(yr_match.group(1))

        coach_el = soup.find("th", string=re.compile(r"Coach", re.I))
        if coach_el:
            coach_td = coach_el.find_next("td")
            if coach_td:
                coach_link = coach_td.find("a")
                if coach_link:
                    details["coach"] = coach_link.get_text(strip=True)

        logo_img = soup.find("img", {"class": "verein-wappen"})
        if logo_img:
            details["logo_url"] = logo_img.get("src", "")

        return details
    except Exception as e:
        print(f"    Error scraping team {team_name}: {e}")
        return {}


def scrape_standings(league_code: str):
    slug = discover_slug(league_code)
    url = f"{TM_BASE}/{slug}/tabelle/wettbewerb/{league_code}"
    soup = fetch_soup(url)
    if not soup:
        print(f"  Failed to fetch standings for {league_code}")
        return []

    table = soup.find("table", {"class": "items"})
    if not table:
        print(f"  Table not found for {league_code}")
        return []

    rows = table.find_all("tr")
    standings = []
    for row in rows[1:]:
        cols = row.find_all("td")
        if len(cols) < 10:
            continue
        pos = cols[0].get_text(strip=True)
        team_name = cols[2].get_text(strip=True)
        played = cols[3].get_text(strip=True)
        won = cols[4].get_text(strip=True)
        drawn = cols[5].get_text(strip=True)
        lost = cols[6].get_text(strip=True)
        goals_text = cols[7].get_text(strip=True)
        pts = cols[9].get_text(strip=True)

        team_link = ""
        name_link = cols[2].find("a")
        if name_link:
            team_link = name_link.get("href", "")

        if ":" in goals_text:
            gf, ga = goals_text.split(":")
        else:
            gf, ga = "0", "0"

        if pos.isdigit():
            standings.append({
                "position": int(pos),
                "team_name": team_name.strip(),
                "team_url": team_link,
                "played": int(played),
                "won": int(won),
                "drawn": int(drawn),
                "lost": int(lost),
                "goals_for": int(gf.strip()),
                "goals_against": int(ga.strip()),
                "points": int(pts),
            })

    return standings


def save_standings(db, league_id: int, standings_data: list):
    db.query(Standing).filter(Standing.league_id == league_id).delete()
    for item in standings_data:
        team = db.query(Team).filter(Team.name == item["team_name"]).first()
        if not team:
            team = Team(name=item["team_name"], short_name=item["team_name"][:30])
            if item.get("team_url"):
                team.logo_url = f"{TM_BASE}{item['team_url']}".replace("/startseite/", "/verein-wappen/")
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


def scrape_matches(league_code: str, season: str = "2025"):
    """Scrape match fixtures/results from Transfermarkt."""
    slug = discover_slug(league_code)
    # Try results page first, fall back to spieltag
    url = f"{TM_BASE}/{slug}/ergebnisse/wettbewerb/{league_code}/saison_id/{season}"
    soup = fetch_soup(url)
    if not soup:
        url = f"{TM_BASE}/{slug}/spieltag/wettbewerb/{league_code}/plus/?saison_id={season}"
        soup = fetch_soup(url)

    if not soup:
        print(f"  Failed to fetch matches for {league_code}")
        return []

    matches = []

    table = soup.find("table", {"class": "items"})
    if not table:
        return matches

    rows = table.find_all("tr", class_=re.compile(r"^(begegnung|row-)"))
    if not rows:
        rows = table.find_all("tr")

    current_week = None
    for row in rows:
        classes = row.get("class", [])
        if "spieltag-header" in str(classes) or "table-header" in str(classes):
            continue

        # Week header
        th = row.find("th", class_="spieltag-header")
        if th:
            txt = th.get_text(strip=True)
            m = re.search(r"(\d+)", txt)
            if m:
                current_week = int(m.group(1))
            continue

        cols = row.find_all("td")
        if len(cols) < 8:
            continue

        # Parse team names
        home_cell = cols[2] if len(cols) > 2 else None
        away_cell = cols[6] if len(cols) > 6 else None

        if not home_cell or not away_cell:
            continue

        home_name = home_cell.get_text(strip=True)
        away_name = away_cell.get_text(strip=True)

        # Parse score
        score_cell = cols[4] if len(cols) > 4 else None
        home_score = None
        away_score = None
        status = "scheduled"

        if score_cell:
            score_text = score_cell.get_text(strip=True)
            if ":" in score_text:
                parts = score_text.split(":")
                if parts[0].isdigit() and parts[1].isdigit():
                    home_score = int(parts[0])
                    away_score = int(parts[1])
                    status = "finished"
            elif "postp" in score_text.lower():
                status = "postponed"
            elif "canc" in score_text.lower():
                status = "cancelled"

        # Parse date/time
        date_cell = cols[0] if len(cols) > 0 else None
        match_date = None
        match_time = None

        if date_cell:
            date_text = date_cell.get_text(strip=True)
            # Try DD.MM.YYYY HH:MM format
            for fmt in ["%d.%m.%Y %H:%M", "%d.%m.%Y"]:
                try:
                    dt = datetime.strptime(date_text, fmt)
                    match_date = dt.date()
                    if ":" in date_text:
                        match_time = dt.time()
                    break
                except ValueError:
                    continue

        matches.append({
            "home_team": home_name,
            "away_team": away_name,
            "home_score": home_score,
            "away_score": away_score,
            "status": status,
            "match_date": match_date,
            "match_time": match_time,
            "week": current_week,
            "season": season,
        })

    return matches


def save_matches(db, league_id: int, matches_data: list):
    """Save matches to database, avoiding duplicates."""
    for item in matches_data:
        home_team = db.query(Team).filter(Team.name == item["home_team"]).first()
        away_team = db.query(Team).filter(Team.name == item["away_team"]).first()

        if not home_team or not away_team:
            continue

        # Check if match already exists (same teams, date, and league)
        existing = (
            db.query(Match)
            .filter(
                Match.league_id == league_id,
                Match.home_team_id == home_team.id,
                Match.away_team_id == away_team.id,
                Match.match_date == item["match_date"],
                Match.season == item["season"],
            )
            .first()
        )

        if existing:
            # Update score if match finished
            if item["home_score"] is not None:
                existing.home_score = item["home_score"]
                existing.away_score = item["away_score"]
                existing.status = item["status"]
        else:
            match = Match(
                league_id=league_id,
                home_team_id=home_team.id,
                away_team_id=away_team.id,
                home_score=item["home_score"],
                away_score=item["away_score"],
                status=item["status"],
                match_date=item["match_date"],
                match_time=item["match_time"],
                week=item["week"],
                season=item["season"],
            )
            db.add(match)

    db.commit()


def scrape_top_scorers(league_code: str, season: str = "2025"):
    """Scrape top scorers from Transfermarkt."""
    slug = discover_slug(league_code)
    url = f"{TM_BASE}/{slug}/torjaeger/wettbewerb/{league_code}/plus/?saison_id={season}"
    soup = fetch_soup(url)
    if not soup:
        # Try without season
        url = f"{TM_BASE}/{slug}/torjaeger/wettbewerb/{league_code}"
        soup = fetch_soup(url)

    if not soup:
        print(f"  Failed to fetch top scorers for {league_code}")
        return []

    table = soup.find("table", {"class": "items"})
    if not table:
        return []

    rows = table.find_all("tr")
    players = []
    for row in rows[1:]:
        cols = row.find_all("td")
        if len(cols) < 8:
            continue

        player_name = cols[0].get_text(strip=True) if cols[0] else ""
        player_link = cols[0].find("a") if cols[0] else None

        # Skip header-like rows
        if not player_name or player_name.isdigit():
            continue

        # Extract team name
        team_el = cols[1] if len(cols) > 1 else None
        team_name = ""
        if team_el:
            team_link_el = team_el.find("a")
            if team_link_el:
                team_name = team_link_el.get_text(strip=True)

        pos_el = cols[2] if len(cols) > 2 else None
        position = pos_el.get_text(strip=True) if pos_el else ""

        nationality = ""
        nat_el = cols[3] if len(cols) > 3 else None
        if nat_el:
            flag = nat_el.find("img", {"class": "flaggenrahmen"})
            if flag:
                nationality = flag.get("alt", "")

        goals = 0
        assists = 0
        appearances = 0

        goals_el = cols[5] if len(cols) > 5 else None
        if goals_el:
            g = goals_el.get_text(strip=True)
            if g.isdigit():
                goals = int(g)

        assists_el = cols[6] if len(cols) > 6 else None
        if assists_el:
            a = assists_el.get_text(strip=True)
            if a.isdigit():
                assists = int(a)

        apps_el = cols[4] if len(cols) > 4 else None
        if apps_el:
            ap = apps_el.get_text(strip=True)
            if ap.isdigit():
                appearances = int(ap)

        players.append({
            "player_name": player_name,
            "team_name": team_name,
            "position": position,
            "nationality": nationality,
            "goals": goals,
            "assists": assists,
            "appearances": appearances,
            "season": season,
        })

    return players


def save_top_scorers(db, league_id: int, players_data: list):
    """Save top scorers to database."""
    db.query(PlayerStat).filter(PlayerStat.league_id == league_id).delete()
    for item in players_data:
        team = db.query(Team).filter(Team.name == item["team_name"]).first()
        if not team:
            continue

        stat = PlayerStat(
            league_id=league_id,
            team_id=team.id,
            player_name=item["player_name"],
            position=item["position"],
            nationality=item["nationality"],
            goals=item["goals"],
            assists=item["assists"],
            appearances=item["appearances"],
            season=item["season"],
        )
        db.add(stat)
    db.commit()


def scrape_and_save_matches(db, league_id: int, league_code: str, season: str = "2025"):
    """Scrape and save match fixtures for a league."""
    print(f"  Fetching matches for {league_code} ({season})...")
    data = scrape_matches(league_code, season)
    if data:
        save_matches(db, league_id, data)
        print(f"    Saved {len(data)} matches")
    else:
        print(f"    No match data")
    time.sleep(1.5)


def update_all_leagues():
    init_db()
    db = SessionLocal()
    try:
        for code, info in LEAGUES.items():
            league = (
                db.query(League)
                .filter(League.tm_code == code)
                .first()
            )
            if not league:
                league = League(
                    tm_code=code,
                    name=info["name"],
                    country=info["country"],
                    continent=info["continent"],
                    type=info.get("type", "league"),
                )
                db.add(league)
                db.commit()
                db.refresh(league)

            print(f"Fetching {info['name']} ({code})...")

            # Only scrape standings for league-type competitions
            if info.get("type", "league") == "league":
                data = scrape_standings(code)
                if data:
                    save_standings(db, league.id, data)
                    print(f"  Saved {len(data)} teams")
                else:
                    print(f"  No standings data")
            else:
                print(f"  Skipping standings (cup/tournament)")

            scrape_and_save_matches(db, league.id, code)

            # Top scorers
            print(f"  Fetching top scorers for {code}...")
            scorers = scrape_top_scorers(code)
            if scorers:
                save_top_scorers(db, league.id, scorers)
                print(f"    Saved {len(scorers)} players")
            else:
                print(f"    No top scorers data")
            time.sleep(1.5)
    finally:
        db.close()


if __name__ == "__main__":
    update_all_leagues()
