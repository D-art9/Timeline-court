"""Rebuild data/nba_player_dataset.csv from the official NBA stats API (stats.nba.com).

Dev-only tool: `pip install nba_api`, then from nba_project/:  python scripts/build_dataset.py
Covers every season from 1996-97 (the first season with advanced stats on stats.nba.com)
to LAST_SEASON. A player is included if, in any season with 40+ games, he averaged
20+ points, 10+ rebounds, 7+ assists or 2.3+ blocks, or if he was in the previous dataset.
All of that player's seasons with 20+ games are kept.
After running it, also run: python scripts/build_embeddings.py
"""
import csv
import pathlib
import time

from nba_api.stats.endpoints import leaguedashplayerstats, playerindex

FIRST_START, LAST_START = 1996, 2024  # 1996-97 .. 2024-25
HERE = pathlib.Path(__file__).resolve().parent.parent
OUT = HERE / "data" / "nba_player_dataset.csv"

# (season, champion, runner-up). Team codes as stats.nba.com reports them for that season.
FINALS = {
    "1996-97": ("CHI", "UTA"), "1997-98": ("CHI", "UTA"), "1998-99": ("SAS", "NYK"), "1999-00": ("LAL", "IND"),
    "2000-01": ("LAL", "PHI"), "2001-02": ("LAL", "NJN"), "2002-03": ("SAS", "NJN"), "2003-04": ("DET", "LAL"),
    "2004-05": ("SAS", "DET"), "2005-06": ("MIA", "DAL"), "2006-07": ("SAS", "CLE"), "2007-08": ("BOS", "LAL"),
    "2008-09": ("LAL", "ORL"), "2009-10": ("LAL", "BOS"), "2010-11": ("DAL", "MIA"), "2011-12": ("MIA", "OKC"),
    "2012-13": ("MIA", "SAS"), "2013-14": ("SAS", "MIA"), "2014-15": ("GSW", "CLE"), "2015-16": ("CLE", "GSW"),
    "2016-17": ("GSW", "CLE"), "2017-18": ("GSW", "CLE"), "2018-19": ("TOR", "GSW"), "2019-20": ("LAL", "MIA"),
    "2020-21": ("MIL", "PHX"), "2021-22": ("GSW", "BOS"), "2022-23": ("DEN", "MIA"), "2023-24": ("BOS", "DAL"),
    "2024-25": ("OKC", "IND"),
}
POSITIONS = {"G": "Guard", "F": "Forward", "C": "Center", "G-F": "Guard-Forward", "F-G": "Forward-Guard",
             "F-C": "Forward-Center", "C-F": "Center-Forward"}


def era_for(start_year: int) -> str:
    # Early Modern: hand-checking still allowed (banned from 2004-05). Pace Transition: up to the
    # three-point boom. Three Point Era: 2012-13 onward.
    if start_year <= 2003:
        return "Early Modern Era"
    if start_year <= 2011:
        return "Pace Transition Era"
    return "Three Point Era"


def fetch(season: str, measure: str):
    for attempt in range(4):
        try:
            return leaguedashplayerstats.LeagueDashPlayerStats(
                season=season, per_mode_detailed="PerGame", measure_type_detailed_defense=measure, timeout=60,
            ).get_data_frames()[0]
        except Exception as e:  # stats.nba.com is flaky; back off and retry
            print(f"  retry {season} {measure}: {e}")
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"could not fetch {season} {measure}")


def main() -> None:
    previous_ids, previous_birth = set(), {}
    if OUT.exists():
        with open(OUT, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                previous_ids.add(int(r["player_id"]))
                previous_birth[int(r["player_id"])] = r["birth_date"]

    rows = []
    for y in range(FIRST_START, LAST_START + 1):
        season = f"{y}-{str(y + 1)[-2:]}"
        base = fetch(season, "Base")
        adv = fetch(season, "Advanced").set_index("PLAYER_ID")
        for _, b in base.iterrows():
            pid = int(b.PLAYER_ID)
            if pid not in adv.index:
                continue
            a = adv.loc[pid]
            rows.append({"season": season, "start": y, "b": b, "a": a, "pid": pid})
        print(season, len(base), "players")
        time.sleep(0.8)

    keep = set(previous_ids)
    for r in rows:
        b = r["b"]
        if b.GP >= 40 and (b.PTS >= 20 or b.REB >= 10 or b.AST >= 7 or b.BLK >= 2.3):
            keep.add(r["pid"])

    index = playerindex.PlayerIndex(historical_nullable="1", season=f"{LAST_START}-{str(LAST_START + 1)[-2:]}",
                                    timeout=60).get_data_frames()[0].set_index("PERSON_ID")

    fields = ["player_id", "player_name", "season", "team_name", "position", "height", "weight", "birth_date",
              "jersey_number", "age", "games", "minutes_per_game", "points_per_game", "rebounds_per_game",
              "assists_per_game", "steals_per_game", "blocks_per_game", "turnovers_per_game", "fg_pct", "three_pct",
              "ft_pct", "offensive_rating", "defensive_rating", "net_rating", "true_shooting_pct", "usage_rate",
              "plus_minus", "finals_appearances", "championships", "era"]
    out = []
    for r in rows:
        b, a, pid = r["b"], r["a"], r["pid"]
        if pid not in keep or b.GP < 20:
            continue
        info = index.loc[pid] if pid in index.index else None
        champ, runner = FINALS[r["season"]]
        team = b.TEAM_ABBREVIATION
        out.append({
            "player_id": pid, "player_name": b.PLAYER_NAME, "season": r["season"], "team_name": team,
            "position": POSITIONS.get(str(info.POSITION) if info is not None else "", "Guard"),
            "height": info.HEIGHT if info is not None else "",
            "weight": info.WEIGHT if info is not None else "",
            "birth_date": previous_birth.get(pid, ""),
            "jersey_number": (str(info.JERSEY_NUMBER).strip() if info is not None and str(info.JERSEY_NUMBER) not in ("None", "nan") else ""),
            "age": int(b.AGE), "games": int(b.GP), "minutes_per_game": round(b.MIN, 1),
            "points_per_game": round(b.PTS, 1), "rebounds_per_game": round(b.REB, 1),
            "assists_per_game": round(b.AST, 1), "steals_per_game": round(b.STL, 1),
            "blocks_per_game": round(b.BLK, 1), "turnovers_per_game": round(b.TOV, 1),
            "fg_pct": round(b.FG_PCT or 0, 3), "three_pct": round(b.FG3_PCT or 0, 3), "ft_pct": round(b.FT_PCT or 0, 3),
            "offensive_rating": round(a.OFF_RATING, 1), "defensive_rating": round(a.DEF_RATING, 1),
            "net_rating": round(a.NET_RATING, 1), "true_shooting_pct": round(a.TS_PCT, 3),
            "usage_rate": round(a.USG_PCT, 3), "plus_minus": round(b.PLUS_MINUS, 1),
            "finals_appearances": int(team in (champ, runner)), "championships": int(team == champ),
            "era": era_for(r["start"]),
        })
    out.sort(key=lambda x: (x["player_name"], x["season"]))
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(out)
    print(f"wrote {len(out)} season rows for {len({o['player_id'] for o in out})} players to {OUT}")


if __name__ == "__main__":
    main()
