import asyncio
import logging
import os
from fastapi import FastAPI, Depends, HTTPException, Query, Security
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security.api_key import APIKeyHeader
from sqlalchemy.orm import Session
from database import get_db
from models import Base, League, Team, Standing, Match, PlayerStat
from schemas import LeagueResponse, TeamResponse, StandingResponse, MatchResponse, PlayerStatResponse, FormResponse, HeadToHeadResponse, SearchResult
from scraper import init_db, update_all_leagues
from sportsdb import enrich_teams
from apifootball import update_all_from_apifootball
from contextlib import asynccontextmanager
from typing import Optional
from datetime import date, timedelta
from fastapi import BackgroundTasks

API_KEY = os.getenv("API_KEY", "")
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def verify_api_key(api_key: str = Security(api_key_header)):
    if API_KEY and api_key != API_KEY:
        raise HTTPException(status_code=403, detail="Invalid API Key")
    return api_key

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BACKGROUND_UPDATE_INTERVAL = 6


async def background_updater():
    if os.getenv("DISABLE_BACKGROUND_UPDATES", "").lower() == "true":
        logger.info("Background updates disabled")
        return

    # Wait for DB check on first run
    await asyncio.sleep(5)
    from database import SessionLocal
    db = SessionLocal()
    try:
        has_data = db.query(League).count() > 0
    finally:
        db.close()

    if has_data:
        logger.info("DB has data, scheduling background updates every %sh", BACKGROUND_UPDATE_INTERVAL)
    else:
        logger.info("DB empty, running initial data sync...")
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, update_all_leagues)

    while True:
        await asyncio.sleep(BACKGROUND_UPDATE_INTERVAL * 3600)
        try:
            logger.info("Starting background data refresh...")
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, update_all_leagues)
            logger.info("Background refresh completed")
        except Exception as e:
            logger.error(f"Background refresh failed: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    task = asyncio.create_task(background_updater())
    yield
    task.cancel()


app = FastAPI(title="World Football API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _build_match_response(m: Match, db: Session) -> MatchResponse:
    home = db.query(Team).filter(Team.id == m.home_team_id).first()
    away = db.query(Team).filter(Team.id == m.away_team_id).first()
    return MatchResponse(
        id=m.id,
        league_id=m.league_id,
        home_team=home.name if home else "Unknown",
        away_team=away.name if away else "Unknown",
        home_score=m.home_score,
        away_score=m.away_score,
        status=m.status,
        match_date=m.match_date,
        match_time=m.match_time,
        week=m.week,
        round=m.round,
        season=m.season,
    )


@app.get("/")
def root():
    return {
        "name": "World Football API",
        "version": "1.0.0",
        "endpoints": {
            "GET /leagues": "List all leagues",
            "GET /leagues?continent=Europe": "Filter by continent",
            "GET /leagues/{league_id}": "Get league details",
            "GET /standings/{league_id}": "Get league standings",
            "GET /teams": "List all teams",
            "GET /teams/{team_id}": "Get team details",
            "GET /teams/{team_id}/form": "Team form (last N matches)",
            "GET /matches": "List matches (filter: league_id, team_id, status, season, date_from, date_to)",
            "GET /matches/upcoming": "Upcoming matches",
            "GET /matches/live": "Live matches",
            "GET /matches/{match_id}": "Match details",
            "GET /top-scorers/{league_id}": "Top scorers for a league",
            "GET /head-to-head/{team1_id}/{team2_id}": "Head-to-head history",
            "GET /search?q=": "Search teams, leagues, matches",
            "GET /teams/{team_id}/form": "Team form (last N matches)",
            "GET /top-scorers/{league_id}": "Top scorers for a league",
            "GET /head-to-head/{team1_id}/{team2_id}": "Head-to-head history",
            "GET /search?q=": "Search teams, leagues, matches",
            "POST /refresh": "Refresh all data from Transfermarkt",
            "POST /enrich-teams": "Enrich team details from TheSportsDB",
            "POST /sync-sportsdb": "Sync from TheSportsDB (free & legal)",
            "POST /sync-apifootball": "Sync from API-Football (paid licensed)",
            "\nDocs": "http://localhost:8000/docs (Swagger UI)",
            "\nPostman": "postman_collection.json in project root",
        },
    }


@app.get("/leagues", response_model=list[LeagueResponse])
def get_leagues(continent: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(League)
    if continent:
        query = query.filter(League.continent == continent)
    return query.all()


@app.get("/leagues/{league_id}", response_model=LeagueResponse)
def get_league(league_id: int, db: Session = Depends(get_db)):
    league = db.query(League).filter(League.id == league_id).first()
    if not league:
        raise HTTPException(status_code=404, detail="League not found")
    return league


@app.get("/standings/{league_id}", response_model=list[StandingResponse])
def get_standings(league_id: int, db: Session = Depends(get_db)):
    league = db.query(League).filter(League.id == league_id).first()
    if not league:
        raise HTTPException(status_code=404, detail="League not found")

    standings = (
        db.query(Standing, Team.name, Team.id)
        .join(Team, Standing.team_id == Team.id)
        .filter(Standing.league_id == league_id)
        .order_by(Standing.position)
        .all()
    )
    return [
        StandingResponse(
            position=s.position,
            team_name=t_name,
            team_id=t_id,
            played=s.played,
            won=s.won,
            drawn=s.drawn,
            lost=s.lost,
            goals_for=s.goals_for,
            goals_against=s.goals_against,
            points=s.points,
        )
        for s, t_name, t_id in standings
    ]


@app.get("/teams", response_model=list[TeamResponse])
def get_teams(db: Session = Depends(get_db)):
    return db.query(Team).all()


@app.get("/teams/{team_id}", response_model=TeamResponse)
def get_team(team_id: int, db: Session = Depends(get_db)):
    team = db.query(Team).filter(Team.id == team_id).first()
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")
    return team


@app.get("/teams/{team_id}/form", response_model=FormResponse)
def get_team_form(team_id: int, limit: int = 10, db: Session = Depends(get_db)):
    team = db.query(Team).filter(Team.id == team_id).first()
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")

    matches = (
        db.query(Match)
        .filter(
            (Match.home_team_id == team_id) | (Match.away_team_id == team_id),
            Match.status == "finished",
        )
        .order_by(Match.match_date.desc())
        .limit(limit)
        .all()
    )
    matches.reverse()

    form = []
    won = drawn = lost = 0
    gf = ga = 0

    for m in matches:
        if m.home_team_id == team_id:
            gf += m.home_score or 0
            ga += m.away_score or 0
            if m.home_score is not None and m.away_score is not None:
                if m.home_score > m.away_score:
                    form.append("W")
                    won += 1
                elif m.home_score == m.away_score:
                    form.append("D")
                    drawn += 1
                else:
                    form.append("L")
                    lost += 1
        else:
            gf += m.away_score or 0
            ga += m.home_score or 0
            if m.home_score is not None and m.away_score is not None:
                if m.away_score > m.home_score:
                    form.append("W")
                    won += 1
                elif m.away_score == m.home_score:
                    form.append("D")
                    drawn += 1
                else:
                    form.append("L")
                    lost += 1

    return FormResponse(
        team_name=team.name,
        form=form,
        total_played=len(matches),
        won=won,
        drawn=drawn,
        lost=lost,
        goals_for=gf,
        goals_against=ga,
    )


@app.get("/matches", response_model=list[MatchResponse])
def get_matches(
    league_id: Optional[int] = None,
    team_id: Optional[int] = None,
    status: Optional[str] = None,
    season: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    query = db.query(Match)

    if league_id:
        query = query.filter(Match.league_id == league_id)
    if team_id:
        query = query.filter(
            (Match.home_team_id == team_id) | (Match.away_team_id == team_id)
        )
    if status:
        query = query.filter(Match.status == status)
    if season:
        query = query.filter(Match.season == season)
    if date_from:
        query = query.filter(Match.match_date >= date_from)
    if date_to:
        query = query.filter(Match.match_date <= date_to)

    matches = query.order_by(Match.match_date.desc()).limit(limit).all()
    return [_build_match_response(m, db) for m in matches]


@app.get("/matches/upcoming", response_model=list[MatchResponse])
def get_upcoming_matches(league_id: Optional[int] = None, limit: int = 20, db: Session = Depends(get_db)):
    today = date.today()
    query = db.query(Match).filter(
        Match.status == "scheduled",
        Match.match_date >= today,
    )
    if league_id:
        query = query.filter(Match.league_id == league_id)

    matches = query.order_by(Match.match_date, Match.match_time).limit(limit).all()
    return [_build_match_response(m, db) for m in matches]


@app.get("/matches/live", response_model=list[MatchResponse])
def get_live_matches(db: Session = Depends(get_db)):
    matches = db.query(Match).filter(Match.status == "live").all()
    return [_build_match_response(m, db) for m in matches]


@app.get("/matches/{match_id}", response_model=MatchResponse)
def get_match(match_id: int, db: Session = Depends(get_db)):
    m = db.query(Match).filter(Match.id == match_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Match not found")
    return _build_match_response(m, db)


@app.get("/top-scorers/{league_id}", response_model=list[PlayerStatResponse])
def get_top_scorers(
    league_id: int,
    season: Optional[str] = None,
    limit: int = 20,
    db: Session = Depends(get_db),
):
    league = db.query(League).filter(League.id == league_id).first()
    if not league:
        raise HTTPException(status_code=404, detail="League not found")

    query = (
        db.query(PlayerStat, Team.name)
        .join(Team, PlayerStat.team_id == Team.id)
        .filter(PlayerStat.league_id == league_id)
    )
    if season:
        query = query.filter(PlayerStat.season == season)

    stats = query.order_by(PlayerStat.goals.desc()).limit(limit).all()

    return [
        PlayerStatResponse(
            player_name=s.player_name,
            team_name=t_name,
            position=s.position,
            nationality=s.nationality,
            goals=s.goals,
            assists=s.assists,
            appearances=s.appearances,
            yellow_cards=s.yellow_cards,
            red_cards=s.red_cards,
            season=s.season,
        )
        for s, t_name in stats
    ]


@app.get("/head-to-head/{team1_id}/{team2_id}", response_model=HeadToHeadResponse)
def get_head_to_head(team1_id: int, team2_id: int, limit: int = 10, db: Session = Depends(get_db)):
    team1 = db.query(Team).filter(Team.id == team1_id).first()
    team2 = db.query(Team).filter(Team.id == team2_id).first()
    if not team1 or not team2:
        raise HTTPException(status_code=404, detail="Team not found")

    matches = (
        db.query(Match)
        .filter(
            ((Match.home_team_id == team1_id) & (Match.away_team_id == team2_id)) |
            ((Match.home_team_id == team2_id) & (Match.away_team_id == team1_id)),
            Match.status == "finished",
        )
        .order_by(Match.match_date.desc())
        .all()
    )

    t1_wins = t2_wins = draws = 0
    for m in matches:
        if m.home_score is not None and m.away_score is not None:
            if m.home_team_id == team1_id:
                if m.home_score > m.away_score:
                    t1_wins += 1
                elif m.home_score < m.away_score:
                    t2_wins += 1
                else:
                    draws += 1
            else:
                if m.away_score > m.home_score:
                    t1_wins += 1
                elif m.away_score < m.home_score:
                    t2_wins += 1
                else:
                    draws += 1

    recent = [_build_match_response(m, db) for m in matches[:limit]]

    return HeadToHeadResponse(
        team1=team1.name,
        team2=team2.name,
        total_matches=len(matches),
        team1_wins=t1_wins,
        team2_wins=t2_wins,
        draws=draws,
        recent_matches=recent,
    )


@app.get("/search", response_model=list[SearchResult])
def search(q: str = Query(min_length=1), db: Session = Depends(get_db)):
    results = []

    teams = db.query(Team).filter(Team.name.ilike(f"%{q}%")).limit(10).all()
    for t in teams:
        results.append(SearchResult(type="team", id=t.id, name=t.name, detail=t.country))

    leagues = db.query(League).filter(League.name.ilike(f"%{q}%")).limit(10).all()
    for l in leagues:
        results.append(SearchResult(type="league", id=l.id, name=l.name, detail=l.country))

    return results


@app.post("/refresh")
def refresh_data(background_tasks: BackgroundTasks):
    background_tasks.add_task(update_all_leagues)
    return {"message": "Data refresh started in background, check back in a few minutes"}


@app.post("/enrich-teams")
def enrich_teams_endpoint(background_tasks: BackgroundTasks):
    background_tasks.add_task(enrich_teams)
    return {"message": "Team enrichment started in background"}


@app.post("/sync-sportsdb")
def sync_sportsdb(background_tasks: BackgroundTasks):
    from sportsdb import update_all
    background_tasks.add_task(update_all)
    return {"message": "Data sync from TheSportsDB started in background"}


@app.post("/sync-apifootball")
def sync_apifootball(background_tasks: BackgroundTasks):
    background_tasks.add_task(update_all_from_apifootball)
    return {"message": "Data sync from API-Football started in background"}
