from pydantic import BaseModel
from typing import Optional
from datetime import date, time


class LeagueResponse(BaseModel):
    id: int
    tm_code: str
    name: str
    country: str
    continent: str
    type: str = "league"


class TeamResponse(BaseModel):
    id: int
    name: str
    short_name: str
    logo_url: Optional[str] = None
    country: Optional[str] = None
    stadium: Optional[str] = None
    capacity: Optional[int] = None
    founded_year: Optional[int] = None
    coach: Optional[str] = None


class StandingResponse(BaseModel):
    position: int
    team_name: str
    team_id: int
    played: int
    won: int
    drawn: int
    lost: int
    goals_for: int
    goals_against: int
    points: int


class MatchResponse(BaseModel):
    id: int
    league_id: int
    home_team: str
    away_team: str
    home_score: Optional[int] = None
    away_score: Optional[int] = None
    status: str
    match_date: Optional[date] = None
    match_time: Optional[time] = None
    week: Optional[int] = None
    round: Optional[str] = None
    season: Optional[str] = None


class PlayerStatResponse(BaseModel):
    player_name: str
    team_name: str
    position: Optional[str] = None
    nationality: Optional[str] = None
    goals: int
    assists: int
    appearances: int
    yellow_cards: int
    red_cards: int
    season: Optional[str] = None


class FormResponse(BaseModel):
    team_name: str
    form: list[str]
    total_played: int
    won: int
    drawn: int
    lost: int
    goals_for: int
    goals_against: int


class HeadToHeadResponse(BaseModel):
    team1: str
    team2: str
    total_matches: int
    team1_wins: int
    team2_wins: int
    draws: int
    recent_matches: list[MatchResponse]


class SearchResult(BaseModel):
    type: str
    id: int
    name: str
    detail: Optional[str] = None
