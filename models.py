from sqlalchemy import Column, Integer, String, Date, Time, ForeignKey
from database import Base


class League(Base):
    __tablename__ = "leagues"

    id = Column(Integer, primary_key=True, index=True)
    tm_code = Column(String, unique=True, index=True)
    name = Column(String, index=True)
    country = Column(String)
    continent = Column(String, default="Europe")
    type = Column(String, default="league")  # league, cup, tournament


class Team(Base):
    __tablename__ = "teams"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    short_name = Column(String)
    logo_url = Column(String, nullable=True)
    country = Column(String, nullable=True)
    stadium = Column(String, nullable=True)
    capacity = Column(Integer, nullable=True)
    founded_year = Column(Integer, nullable=True)
    coach = Column(String, nullable=True)


class Match(Base):
    __tablename__ = "matches"

    id = Column(Integer, primary_key=True, index=True)
    league_id = Column(Integer, ForeignKey("leagues.id"))
    home_team_id = Column(Integer, ForeignKey("teams.id"))
    away_team_id = Column(Integer, ForeignKey("teams.id"))
    home_score = Column(Integer, nullable=True)
    away_score = Column(Integer, nullable=True)
    status = Column(String, default="scheduled")
    match_date = Column(Date, nullable=True)
    match_time = Column(Time, nullable=True)
    week = Column(Integer, nullable=True)
    round = Column(String, nullable=True)
    season = Column(String, nullable=True)


class Standing(Base):
    __tablename__ = "standings"

    id = Column(Integer, primary_key=True, index=True)
    league_id = Column(Integer, ForeignKey("leagues.id"))
    team_id = Column(Integer, ForeignKey("teams.id"))
    position = Column(Integer)
    played = Column(Integer)
    won = Column(Integer)
    drawn = Column(Integer)
    lost = Column(Integer)
    goals_for = Column(Integer)
    goals_against = Column(Integer)
    points = Column(Integer)


class PlayerStat(Base):
    __tablename__ = "player_stats"

    id = Column(Integer, primary_key=True, index=True)
    league_id = Column(Integer, ForeignKey("leagues.id"))
    team_id = Column(Integer, ForeignKey("teams.id"))
    player_name = Column(String, index=True)
    position = Column(String, nullable=True)
    nationality = Column(String, nullable=True)
    goals = Column(Integer, default=0)
    assists = Column(Integer, default=0)
    appearances = Column(Integer, default=0)
    yellow_cards = Column(Integer, default=0)
    red_cards = Column(Integer, default=0)
    season = Column(String, nullable=True)
