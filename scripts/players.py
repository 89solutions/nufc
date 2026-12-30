"""Players, player seasons, transfers, match-by-match appearances and goals."""
import gzip, io, json, re, unicodedata, zipfile
from urllib.parse import unquote
import pandas as pd
import wiki
from wiki import RAW, season

COMPS = {"GB1": "Premier League", "FAC": "FA Cup", "CGB": "EFL Cup", "CL": "Champions League",
         "EL": "Europa League", "ELQ": "Europa League Qualifying"}


def tm(name, usecols=None):
    with zipfile.ZipFile(RAW / "tm/transfermarkt-datasets.zip") as z:
        return pd.read_csv(io.BytesIO(gzip.decompress(z.read(f"{name}.csv.gz"))), low_memory=False, usecols=usecols)


def tm_games():
    g = tm("games")
    return g[(g["home_club_id"] == 762) | (g["away_club_id"] == 762)]


def wikidata():
    """Everyone Wikidata lists as having been at the club. League figures are summed over spells."""
    rows = json.loads((RAW / "wikidata/players.json").read_text())["results"]["bindings"]
    d = pd.DataFrame([{k: v["value"] for k, v in x.items()} for x in rows])
    d["wikidata_id"] = d["p"].str.rsplit("/", n=1).str[-1]
    for c in ("apps", "goals", "tm"):
        d[c] = pd.to_numeric(d[c])
    for c in ("start", "end"):
        d[c] = pd.to_numeric(d[c].str[:4], errors="coerce")
    g = d.drop_duplicates(["wikidata_id", "start", "end", "apps", "goals"]).groupby("wikidata_id")
    o = d.drop_duplicates("wikidata_id").set_index("wikidata_id")
    out = pd.DataFrame({
        "name": o["pLabel"], "transfermarkt_id": o["tm"], "date_of_birth": o["dob"].str[:10],
        "date_of_death": o["dod"].str[:10], "birth_place": o["pobLabel"], "national_team": o["natLabel"],
        "wikipedia_url": o["art"], "from_year": g["start"].min(), "to_year": g["end"].max(),
        "league_appearances": g["apps"].sum(min_count=1),
        "league_goals": g["goals"].sum(min_count=1)}).reset_index()
    for c in ("date_of_birth", "date_of_death"):  # unknown dates come through as a URL
        out[c] = out[c].where(out[c].str.match(r"\d{4}-\d\d-\d\d$", na=False))
    return out


def build(m):
    prof = pd.read_csv(RAW / "tm/player_profiles.csv", low_memory=False)
    s = pd.read_csv(RAW / "tm/player_performances.csv", low_memory=False)
    s = s[s["team_id"] == 762].copy()
    t = pd.read_csv(RAW / "tm/transfer_history.csv", low_memory=False)
    t = t[(t["from_team_id"] == 762) | (t["to_team_id"] == 762)].copy()

    def yr(x):
        a = int(x[:2])
        return season(a + (1900 if a > 50 else 2000))
    s["season"] = s["season_name"].map(yr)
    s = s.rename(columns={"competition_name": "competition", "nb_in_group": "squad", "nb_on_pitch": "appearances",
                          "subed_in": "sub_on", "subed_out": "sub_off", "direct_red_cards": "red_cards"})
    s = s[s["season"] < "2025-26"]  # that season had only just begun; the match data below replaces it

    # Match by match since 2012
    games = tm_games()
    ids_by_date = dict(zip(m["date"], m["match_id"]))
    game = {g: (ids_by_date.get(d), season(y)) for g, d, y in zip(games["game_id"], games["date"], games["season"])}
    a = tm("appearances")
    a = a[(a["player_club_id"] == 762) & a["game_id"].isin(game)].copy()
    a = a[a.groupby("game_id")["player_id"].transform("size") >= 11]  # three 2016-17 cup ties list one player each
    a["match_id"] = a["game_id"].map(lambda g: game[g][0])
    a["season"] = a["game_id"].map(lambda g: game[g][1])
    a["competition"] = a["competition_id"].map(COMPS)
    new = a[a["season"] == "2025-26"].groupby(["player_id", "season", "competition"], as_index=False).agg(
        appearances=("game_id", "size"), goals=("goals", "sum"), assists=("assists", "sum"),
        yellow_cards=("yellow_cards", "sum"), red_cards=("red_cards", "sum"))
    s = pd.concat([s, new], ignore_index=True)
    # The source's minutes_played is really minutes per goal for outfield players, so it is dropped.
    s = s[["player_id", "season", "competition", "squad", "appearances", "goals", "assists", "own_goals", "sub_on",
           "sub_off", "yellow_cards", "second_yellow_cards", "red_cards", "penalty_goals", "goals_conceded",
           "clean_sheets"]].sort_values(["season", "competition", "player_id"])
    s = s.astype({c: "Int64" for c in s.columns[3:]})

    tm_names = tm("players", ["player_id", "name"]).set_index("player_id")["name"]
    e = tm("game_events")
    e = e[e["game_id"].isin(game) & (e["type"] == "Goals")].copy()
    e["match_id"] = e["game_id"].map(lambda g: game[g][0])
    e["team"] = ["newcastle" if c == 762 else "opponent" for c in e["club_id"]]
    e["scorer"], e["assist"] = e["player_id"].map(tm_names), e["player_assist_id"].map(tm_names)

    t["season"] = t["season_name"].map(yr)
    t["direction"] = ["in" if x == 762 else "out" for x in t["to_team_id"]]
    t["other_club"] = [f if d == "in" else o for d, f, o in zip(t["direction"], t["from_team_name"], t["to_team_name"])]
    t = t.rename(columns={"transfer_date": "date", "transfer_type": "type", "value_at_transfer": "market_value_eur",
                          "transfer_fee": "fee_eur"})
    t = t[["player_id", "date", "season", "direction", "other_club", "type", "fee_eur", "market_value_eur"]]
    t = t.sort_values(["date", "player_id"]).drop_duplicates()

    # One row per person: Wikidata's list, plus anyone only Transfermarkt has
    p = wikidata()
    ids = set(s["player_id"]) | set(t["player_id"]) | set(a["player_id"])
    x = prof[prof["player_id"].isin(ids | set(p["transfermarkt_id"].dropna()))].set_index("player_id")
    x["name"] = x["player_name"].str.replace(r" \(\d+\)$", "", regex=True)
    extra = pd.DataFrame({"transfermarkt_id": sorted(ids - set(p["transfermarkt_id"].dropna()))})
    extra["name"] = extra["transfermarkt_id"].map(x["name"]).fillna(extra["transfermarkt_id"].map(tm_names))
    # No Transfermarkt id on Wikidata, but the same name and birthday: the same person
    free = p[p["transfermarkt_id"].isna()]
    same = {(n, b): i for i, n, b in zip(free.index, free["name"], free["date_of_birth"]) if isinstance(b, str)}
    for i, n in zip(extra["transfermarkt_id"], extra["name"]):
        w = same.get((n, x["date_of_birth"].get(i)))
        if w is not None:
            p.at[w, "transfermarkt_id"] = i
    p = pd.concat([p, extra[~extra["transfermarkt_id"].isin(p["transfermarkt_id"])]], ignore_index=True)
    tid = p["transfermarkt_id"]
    p["player_id"] = p["wikidata_id"].fillna("tm" + tid.astype("Int64").astype(str))
    p["date_of_birth"] = p["date_of_birth"].fillna(tid.map(x["date_of_birth"]))
    p["birth_place"] = p["birth_place"].fillna(tid.map(x["place_of_birth"]))
    p["birth_country"], p["position"] = tid.map(x["country_of_birth"]), tid.map(x["position"])
    p["foot"] = tid.map(x["foot"]).replace("N/A", None)
    p["height_cm"] = tid.map(x["height"]).where(lambda h: h > 0)
    # All-competition totals for the notable players Wikipedia lists
    w = wiki.players()
    p["title"] = [unquote(u.rsplit("/", 1)[-1]).replace("_", " ") if isinstance(u, str) else None
                  for u in p["wikipedia_url"]]
    # Links that go through a redirect: fall back to an unambiguous name, else keep the player as a row of their own
    def norm(n):
        n = unicodedata.normalize("NFKD", re.sub(r" \(.*", "", str(n))).encode("ascii", "ignore").decode()
        return n.lower()
    known, names = set(p["title"].dropna()), p["name"].map(norm)
    for i, title in w["title"].items():
        if title in known:
            continue
        hit = p.index[(names == norm(title)) & ~p["title"].isin(w["title"])]
        if len(hit) == 1:
            p.at[hit[0], "title"] = title
        else:
            print("Added from Wikipedia's list only:", title)
            p.loc[len(p)] = {"player_id": "wp" + re.sub(r"\W+", "-", norm(title)), "name": re.sub(r" \(.*", "", title),
                             "title": title, "from_year": w.at[i, "first"], "to_year": w.at[i, "last"]}
    p = p.merge(w.drop(columns=["first", "last"]), how="left", on="title")
    p["position"] = p["position"].fillna(p["role"])
    p = p[["player_id", "name", "date_of_birth", "date_of_death", "birth_place", "birth_country", "national_team",
           "position", "foot", "height_cm", "from_year", "to_year", "league_appearances", "league_goals",
           "total_appearances", "total_goals", "transfermarkt_id", "wikipedia_url"]]
    for c in ("height_cm", "from_year", "to_year", "league_appearances", "league_goals", "total_appearances",
              "total_goals", "transfermarkt_id"):
        p[c] = pd.to_numeric(p[c]).astype("Int64")

    key = p.dropna(subset=["transfermarkt_id"]).drop_duplicates("transfermarkt_id").set_index("transfermarkt_id")
    for d in (s, t, a):
        d.insert(1, "player", d["player_id"].map(key["name"]))
        d["player_id"] = d["player_id"].map(key["player_id"])
    e["scorer_id"] = [key["player_id"].get(i) if c == "newcastle" else None for i, c in zip(e["player_id"], e["team"])]
    a = a.rename(columns={"minutes_played": "minutes"})[
        ["match_id", "date", "season", "competition", "player_id", "player", "minutes", "goals", "assists",
         "yellow_cards", "red_cards"]].sort_values(["date", "player"])
    e = e.rename(columns={"description": "detail"})[
        ["match_id", "date", "minute", "team", "scorer", "scorer_id", "assist", "detail"]].sort_values(["date", "minute"])

    # How complete is each season? 11 starters plus substitutes used, against appearances recorded.
    league = {"Premier League", "Championship", "First Division", "Second Division", "First Division (- 91/92)"}
    c = pd.DataFrame({
        "league_matches": m[(m.competition == "League") & (m.void == 0)].groupby("season").size(),
        "appearances_recorded": s[s["competition"].isin(league)].groupby("season")["appearances"].sum(),
    }).loc["1985-86":].rename_axis("season").reset_index()
    c["appearances_recorded"] = c["appearances_recorded"].fillna(0).astype(int)
    c["per_match"] = (c["appearances_recorded"] / c["league_matches"]).round(1)
    c["complete"] = (c["per_match"] >= 11).astype(int)
    return {"players": p.sort_values("name"), "player_seasons": s, "player_coverage": c, "transfers": t,
            "appearances": a, "goals": e}
