"""Turn raw/ and reference/ into the tidy tables in data/ (CSV plus one SQLite file)."""
import pathlib, re, sqlite3
import pandas as pd, pyreadr

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW, REF, OUT = ROOT / "raw", ROOT / "reference", ROOT / "data"
NU = "Newcastle United"

# Every spelling used by the sources -> one canonical opponent name.
ALIASES = {
    "AFC Bournemouth": "Bournemouth", "Birmingham": "Birmingham City", "Small Heath": "Birmingham City",
    "Blackburn": "Blackburn Rovers", "Bolton": "Bolton Wanderers", "Bradford": "Bradford City",
    "Bradford PA": "Bradford Park Avenue", "Brighton": "Brighton & Hove Albion", "Bromley FC": "Bromley",
    "Cambridge Utd": "Cambridge United", "Cardiff": "Cardiff City", "Charlton": "Charlton Athletic",
    "Charlton Ath": "Charlton Athletic", "Cheltenham": "Cheltenham Town", "Coventry": "Coventry City",
    "Derby": "Derby County", "Glossop NE": "Glossop North End", "Glossop": "Glossop North End", "Chester": "Chester City", "Huddersfield": "Huddersfield Town",
    "Hull": "Hull City", "Hull City AFC": "Hull City", "Ipswich": "Ipswich Town", "Leeds": "Leeds United",
    "Leicester": "Leicester City", "Luton": "Luton Town", "Man City": "Manchester City",
    "Man United": "Manchester United", "Manchester Utd": "Manchester United", "Northampton": "Northampton Town",
    "Norwich": "Norwich City", "Nott'ham Forest": "Nottingham Forest", "Nott'm Forest": "Nottingham Forest",
    "Oldham": "Oldham Athletic", "Preston": "Preston North End", "QPR": "Queens Park Rangers",
    "Rotherham Utd": "Rotherham United", "Sheffield Utd": "Sheffield United",
    "Sheffield Weds": "Sheffield Wednesday", "The Wednesday": "Sheffield Wednesday", "Stoke": "Stoke City",
    "Sunderland AFC": "Sunderland", "Swansea": "Swansea City", "Swindon": "Swindon Town",
    "Tottenham": "Tottenham Hotspur", "West Brom": "West Bromwich Albion", "West Ham": "West Ham United",
    "Wigan": "Wigan Athletic", "Wolves": "Wolverhampton Wanderers",
    # Europe
    "Dinamo Kiev": "Dynamo Kyiv", "Zeljeznicar Sarajevo": "Željezničar", "Internazionale": "Inter Milan",
    "Inter": "Inter Milan", "Leverkusen": "Bayer Leverkusen", "Bayer 04 Leverkusen": "Bayer Leverkusen",
    "PSV": "PSV Eindhoven", "Paris S-G": "Paris Saint-Germain", "Dortmund": "Borussia Dortmund",
    "Milan": "AC Milan", "Roma": "AS Roma", "Athletic Club": "Athletic Bilbao", "Zürich": "FC Zürich",
    "Eint Frankfurt": "Eintracht Frankfurt", "Bnei Sakhnin FC": "Bnei Sakhnin", "Anzhi": "Anzhi Makhachkala",
    "Sport Lisboa e Benfica": "Benfica", "Olympique de Marseille": "Marseille",
    "Royale Union Saint-Gilloise": "Union Saint-Gilloise", "Qarabağ Ağdam FK": "Qarabağ",
}


def canon(name):
    name = name.strip()
    if name in ALIASES:
        return ALIASES[name]
    short = re.sub(r"^(FC|AFC) | (FC|AFC)$", "", name)
    # "AFC Wimbledon" is a different club from "Wimbledon"
    return name if name == "AFC Wimbledon" else ALIASES.get(short, short)


def season(start):
    return f"{int(start)}-{(int(start) + 1) % 100:02d}"


def num(x):
    x = pd.to_numeric(str(x).replace(",", ""), errors="coerce")
    return None if pd.isna(x) else int(x)


def rds(path):
    return next(iter(pyreadr.read_r(str(path)).values()))


def row(**k):
    home = k.pop("home")
    hg, ag = k.pop("hg"), k.pop("ag")
    k["venue"] = "H" if home else "A"
    k["goals_for"], k["goals_against"] = (hg, ag) if home else (ag, hg)
    k["opponent"] = canon(k["opponent"])
    return k


def of_sides(d, h="home", a="visitor", name=NU):
    d = d[(d[h] == name) | (d[a] == name)]
    for r in d.to_dict("records"):
        home = r[h] == name
        yield r, home, r[a] if home else r[h]


# ---------------------------------------------------------------- matches
def league_rows():
    e = pd.read_csv(RAW / "eng/england.csv", low_memory=False)
    for r, home, opp in of_sides(e):
        yield row(date=r["Date"], season=season(r["Season"]), competition="League", tier=int(r["tier"]),
                  opponent=opp, home=home, hg=r["hgoal"], ag=r["vgoal"], source="engsoccerdata")
    for r, home, opp in of_sides(rds(RAW / "eng/england1939.rda")):
        yield row(date=str(r["Date"])[:10], season="1939-40", competition="League", tier=2, opponent=opp,
                  home=home, hg=r["hgoal"], ag=r["vgoal"], source="engsoccerdata", void=1,
                  note="Season abandoned at the outbreak of war; results expunged")
    have = set(e["Season"])
    for p in sorted((RAW / "fd").glob("*.csv")):  # seasons engsoccerdata lacks
        y = int(p.stem[:2]); y += 1900 if y > 50 else 2000
        if y in have:
            continue
        for r, home, opp in of_sides(pd.read_csv(p), "HomeTeam", "AwayTeam", "Newcastle"):
            yield row(date=r["Date"], season=season(y), competition="League", tier=1, opponent=opp, home=home,
                      hg=r["FTHG"], ag=r["FTAG"], source="football-data")
    for m in openfootball(RAW / "of/2026-27.txt"):
        yield row(**m, season="2026-27", competition="League", tier=1, source="openfootball")
    for r, home, opp in of_sides(pd.read_csv(RAW / "eng/englandplayoffs.csv")):
        old = r["division"] == "test match"
        yield row(date=r["Date"], season=season(r["Season"]),
                  competition="Test match" if old else "Play-off", tier=2,
                  round="Test match" if old else "Semi-final", leg=int(str(r["tie"])[-1]) if not old else None,
                  opponent=opp, home=home, hg=r["hgoal"], ag=r["vgoal"], attendance=num(r["attendance"]),
                  source="engsoccerdata")


ROUNDS = {"s": "Semi-final", "f": "Final", "semi": "Semi-final", "final": "Final", "Semi-finals": "Semi-final", "Quarter-finals": "Quarter-final",
          "First round": "Round 1", "Second round": "Round 2", "Third round": "Round 3",
          "Fourth round": "Round 4", "Fifth round": "Round 5"}


def rnd(x, qf):
    x = str(x).replace(" proper", "")
    if x == qf:
        return "Quarter-final"
    return ROUNDS.get(x, f"Round {x}" if x.isdigit() else x)


def fbref_cup(name, comp, first_end_year, nufc="Newcastle Utd"):
    d = rds(RAW / f"fbref/{name}.rds")
    d = d[d["Season_End_Year"] >= first_end_year].copy()
    # European files append country codes: "Newcastle Utd eng" / "eng Newcastle Utd"
    d["Home"] = d["Home"].fillna("").str.replace(r" [a-z]{2,3}$", "", regex=True)
    d["Away"] = d["Away"].fillna("").str.replace(r"^[a-z]{2,3} ", "", regex=True)
    for r, home, opp in of_sides(d, "Home", "Away", nufc):
        if pd.isna(r["HomeGoals"]):
            continue  # not yet played when FBref was last scraped
        note = r["Notes"] or ""
        yield row(date=str(r["Date"])[:10], season=season(r["Season_End_Year"] - 1), competition=comp,
                  round=rnd(r["Round"], None), opponent=opp, home=home, hg=r["HomeGoals"], ag=r["AwayGoals"],
                  attendance=num(r["Attendance"]), ground=r["Venue"], referee=r["Referee"] or None,
                  leg=int(note[4]) if note.startswith("Leg ") else None,
                  extra_time=int("extra time" in note.lower()),
                  shootout=None if "penalty" not in note else "W" if note.startswith(nufc) else "L",
                  source="fbref")


def cup_rows():
    fa = pd.read_csv(RAW / "eng/facup.csv", low_memory=False)
    for r, home, opp in of_sides(fa):
        final_neutral = r["round"] in ("s", "f")
        if r["Season"] >= 2019:
            continue
        void = r["nonmatch"] == "Match void"
        ties = {"initial": 0, "replay": 1, "replay2": 2, "replay3": 3}
        shoot = None if pd.isna(r["pens"]) else "W" if NU in r["pens"] else "L"
        m = row(date=r["Date"], season=season(r["Season"]), competition="FA Cup", round=rnd(r["round"], "6"),
                opponent=opp, home=home, hg=r["hgoal"], ag=r["vgoal"], attendance=num(r["attendance"]),
                ground=None if pd.isna(r["Venue"]) else r["Venue"], replay=ties.get(r["tie"], 0),
                leg=int(r["tie"][-1]) if r["tie"].startswith("leg") else None,
                extra_time=1 if r["aet"] == "yes" else None, shootout=shoot, source="engsoccerdata",
                void=int(void), note="Declared void and replayed" if void else None)
        if final_neutral:
            m["venue"] = "N"
        yield m
    yield from fbref_cup("fa_cup", "FA Cup", 2020)

    lc = pd.read_csv(RAW / "eng/leaguecup.csv", low_memory=False)
    two_legs = {(s, r) for s, r, l in zip(lc["Season"], lc["round"], lc["leg"]) if l == 2}
    for r, home, opp in of_sides(lc):
        if r["Season"] >= 2018:
            continue
        m = row(date=r["Date"], season=season(r["Season"]), competition="League Cup", round=rnd(r["round"], "5"),
                opponent=opp, home=home, hg=r["hgoal"], ag=r["vgoal"], attendance=num(r["attendance"]),
                replay=int(re.sub(r"\D", "", r["tie"]) or 0),
                leg=int(r["leg"]) if r["leg"] and (r["Season"], r["round"]) in two_legs else None,
                source="engsoccerdata")
        yield m
    yield from fbref_cup("efl_cup", "League Cup", 2019)
    # FBref's archive stops in January 2025
    for name, comp in (("of/2024-25-eflcup.txt", "League Cup"), ("of/2024-25-facup.txt", "FA Cup")):
        for m in openfootball(RAW / name):
            yield row(**m, season="2024-25", competition=comp, source="openfootball")


def europe_rows():
    cl = pd.read_csv(RAW / "eng/champs.csv")
    for r, home, opp in of_sides(cl):
        if not r["round"].startswith("Q"):
            continue  # FBref has the rest, with more detail
        # FT excludes extra time in this source; aet carries the score after it
        hg, ag = (int(x) for x in (r["aet"] if isinstance(r["aet"], str) else r["FT"]).split("-"))
        yield row(date=r["Date"], season=season(r["Season"]), competition="Champions League",
                  round="Qualifying round " + r["round"][-1], leg=int(r["leg"]), opponent=opp, home=home,
                  hg=hg, ag=ag, extra_time=int(isinstance(r["aet"], str)),
                  shootout="L" if isinstance(r["pens"], str) else None, source="engsoccerdata")
    yield from fbref_cup("uefa_champions_league", "Champions League", 1990)
    for m in fbref_cup("uefa_europa_league", "UEFA Cup", 1990):
        if m["season"] >= "2009-10":
            m["competition"] = "Europa League"
        yield m
    for m in openfootball(RAW / "of/2025-26-cl.txt"):
        yield row(**m, season="2025-26", competition="Champions League", source="openfootball")
    for t in pd.read_csv(REF / "european_ties_undated.csv").fillna("").to_dict("records"):
        comp = t["competition"].replace("UEFA ", "") if t["competition"] != "UEFA Cup" else "UEFA Cup"
        for leg, home in (("home_leg", True), ("away_leg", False)):
            f, a = (int(x) for x in t[leg].split("-"))
            yield row(date=None, season=t["season"], competition=comp, round=t["round"], opponent=t["opponent"],
                      home=home, hg=f if home else a, ag=a if home else f, source="wikipedia",
                      note=t["note"] or None)


def openfootball(path):
    """Newcastle's played matches from a Football.TXT file."""
    day, year, stage, last = None, None, None, 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("▪"):
            stage = line.strip("▪ ").strip()
        m = re.match(r"\s+(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) (\w{3}) (\d+)(?: (\d{4}))?\s*$", line)
        if m:
            month = pd.to_datetime(m[1], format="%b").month
            if m[3]:
                year = int(m[3])
            elif month < last:
                year += 1
            last = month
            day = f"{year}-{month:02d}-{int(m[2]):02d}"
            continue
        if "Newcastle United" not in line or " v " not in line:
            continue
        body = re.sub(r"^\s*(\d\d:\d\d)?\s+", "", line)
        m = re.match(r"(.+?)\s+v\s+(.+?)\s{2,}(\S.*)$", body) or re.match(r"(.+?)\s+v\s+(.+?)\s(\d+-\d+.*)$", body)
        if not m:
            continue  # fixture without a score
        h, a = (re.sub(r" \([A-Z]{3}\)$", "", x.strip()) for x in (m[1], m[2]))
        home = "Newcastle" in h
        s, pens, aet = m[3], None, "a.e.t." in m[3]
        if "pen." in s:  # "3-4 pen. (1-1, 0-1)": shoot-out first, then full time, half time
            ph, pa = (int(x) for x in s.split()[0].split("-"))
            pens = "W" if (ph > pa) == home else "L"
            ft, ht = re.search(r"\((\d+-\d+), (\d+-\d+)\)", s).groups()
        else:
            ft = re.match(r"\d+-\d+", s)[0]
            b = re.search(r"\((?:\d+-\d+, )?(\d+-\d+)\)", s)
            ht = b[1] if b else None
        hg, ag = map(int, ft.split("-"))
        out = dict(date=day, home=home, opponent=a if home else h, hg=hg, ag=ag, extra_time=int(aet), shootout=pens)
        if ht:
            x, y = map(int, ht.split("-"))
            out["ht_for"], out["ht_against"] = (x, y) if home else (y, x)
        names = {"Round of 16": "Round 5", "Semifinals": "Semi-final", "Quarterfinals": "Quarter-final"}
        if "Matchday" in (stage or "") and "League," not in stage and "Playoffs" not in stage:
            pass  # league matchday, not a round
        else:
            out["round"] = names.get(stage, (stage or "").split(", Matchday")[0].replace("Finals, ", "")) or None
        yield out


COLS = ["match_id", "date", "season", "competition", "tier", "round", "leg", "replay", "venue", "opponent",
        "goals_for", "goals_against", "result", "ht_for", "ht_against", "extra_time", "shootout", "attendance",
        "ground", "referee", "shots_for", "shots_against", "sot_for", "sot_against", "corners_for",
        "corners_against", "fouls_for", "fouls_against", "yellows_for", "yellows_against", "reds_for",
        "reds_against", "xg_for", "xg_against", "void", "note", "source", "enriched_from"]


def build_matches():
    m = pd.DataFrame([*league_rows(), *cup_rows(), *europe_rows()])
    # Same match from two sources (openfootball repeats some FBref cup ties): keep the first.
    dated = m["date"].notna()
    dup = dated & m.duplicated(["date", "opponent"], keep="first")
    m = m[~dup].reset_index(drop=True)
    for c in COLS:
        if c not in m:
            m[c] = None
    m["void"] = m["void"].fillna(0).astype(int)
    m["enriched_from"] = ""
    m = m.astype({c: "object" for c in COLS if c not in ("void",)})

    index = {(s, v, o): i for i, s, v, o, c in
             zip(m.index, m["season"], m["venue"], m["opponent"], m["competition"]) if c == "League"}
    by_date = {d: i for i, d in m["date"].items() if d}
    problems = []

    def enrich(i, tag, score, values, when=None):
        if (m.at[i, "goals_for"], m.at[i, "goals_against"]) != score:
            problems.append((tag, m.at[i, "date"], m.at[i, "opponent"], "score",
                             (m.at[i, "goals_for"], m.at[i, "goals_against"]), score))
            return
        if when and when != m.at[i, "date"]:
            problems.append((tag, m.at[i, "date"], m.at[i, "opponent"], "date", m.at[i, "date"], when))
        for k, v in values.items():
            if v is not None and not pd.isna(v) and v != "" and pd.isna(m.at[i, k]):
                m.at[i, k] = v
        if tag not in m.at[i, "source"]:
            m.at[i, "enriched_from"] = " ".join(filter(None, [m.at[i, "enriched_from"], tag]))

    # Half-time scores and match stats, Premier League seasons
    pairs = {"shots": "S", "sot": "ST", "corners": "C", "fouls": "F", "yellows": "Y", "reds": "R"}
    for p in sorted((RAW / "fd").glob("*.csv")):
        y = int(p.stem[:2]); y += 1900 if y > 50 else 2000
        for r, home, opp in of_sides(pd.read_csv(p), "HomeTeam", "AwayTeam", "Newcastle"):
            h, a = ("H", "A") if home else ("A", "H")
            v = {"ht_for": r[f"HT{h}G"], "ht_against": r[f"HT{a}G"], "referee": r["Referee"]}
            for k, s in pairs.items():
                v[f"{k}_for"], v[f"{k}_against"] = r[h + s], r[a + s]
            enrich(index[(season(y), "H" if home else "A", canon(opp))], "football-data",
                   (r[f"FT{h}G"], r[f"FT{a}G"]), v, r["Date"])

    # Attendance, ground, referee and xG
    f = rds(RAW / "fbref/league.rds")
    f = f[(f["Gender"] == "M") & (f["Tier"] != "Youth") & f["HomeGoals"].notna()]
    for r, home, opp in of_sides(f, "Home", "Away", "Newcastle Utd"):
        s = (r["HomeGoals"], r["AwayGoals"]); x = (r["Home_xG"], r["Away_xG"])
        if not home:
            s, x = s[::-1], x[::-1]
        key = (season(r["Season_End_Year"] - 1), "H" if home else "A", canon(opp))
        if key not in index:
            problems.append(("fbref", str(r["Date"])[:10], opp, "no such match", key, s)); continue
        enrich(index[key], "fbref", s, {"attendance": num(r["Attendance"]), "ground": r["Venue"],
               "referee": r["Referee"], "xg_for": x[0], "xg_against": x[1]}, str(r["Date"])[:10])
    for name in ("fa_cup", "efl_cup"):
        for c in fbref_cup(name, "", 2015):
            if c["date"] in by_date:
                enrich(by_date[c["date"]], "fbref", (c["goals_for"], c["goals_against"]),
                       {k: c.get(k) for k in ("attendance", "ground", "referee", "extra_time", "shootout")})
            else:
                problems.append(("fbref", c["date"], c["opponent"], "no such match", None, None))

    # League Cup finals and similar single-game neutral ties
    m.loc[(m["round"] == "Final") & m["competition"].isin(["League Cup", "FA Cup"]), "venue"] = "N"
    m.loc[(m["round"] == "Semi-final") & (m["competition"] == "FA Cup"), "venue"] = "N"
    m["result"] = ["W" if f > a else "L" if f < a else "D" for f, a in zip(m["goals_for"], m["goals_against"])]
    m["_o"] = m["date"].fillna(m["season"].str[:4] + "-09-99")
    m = m.sort_values(["_o"], kind="stable").reset_index(drop=True)
    n = m.groupby("season").cumcount() + 1
    m["match_id"] = m["season"] + "-" + n.map("{:02d}".format)
    ints = [c for c in COLS if re.search(r"_for$|_against$", c) and not c.startswith("xg")] + \
           ["tier", "leg", "replay", "extra_time", "attendance"]
    for c in ints:
        m[c] = pd.to_numeric(m[c]).astype("Int64")
    for c in ("xg_for", "xg_against"):
        m[c] = pd.to_numeric(m[c]).round(2)
    m["enriched_from"] = m["enriched_from"].replace("", None)
    return m[COLS], pd.DataFrame(problems, columns=["source", "date", "opponent", "issue", "ours", "theirs"])


# ---------------------------------------------------------------- seasons
def full_tables():
    """(season start, tier) -> list of every result in Newcastle's division."""
    e = pd.read_csv(RAW / "eng/england.csv", low_memory=False)
    for (y, t), g in e.groupby(["Season", "tier"]):
        if NU in set(g["home"]):
            yield y, t, g[["home", "visitor", "hgoal", "vgoal"]]
    for y in (2022, 2025):
        d = pd.read_csv(RAW / f"fd/{y % 100}{y % 100 + 1}.csv")
        yield y, 1, d[["HomeTeam", "AwayTeam", "FTHG", "FTAG"]].set_axis(
            ["home", "visitor", "hgoal", "vgoal"], axis=1).replace("Newcastle", NU)


def table(y, g):
    h = g.set_axis(["team", "opp", "f", "a"], axis=1)
    a = g[["visitor", "home", "vgoal", "hgoal"]].set_axis(["team", "opp", "f", "a"], axis=1)
    x = pd.concat([h, a])
    x["w"], x["d"], x["l"] = (x.f > x.a) * 1, (x.f == x.a) * 1, (x.f < x.a) * 1
    t = x.groupby("team")[["w", "d", "l", "f", "a"]].sum()
    t["pts"] = t.w * (3 if y >= 1981 else 2) + t.d
    t["tie"] = t.f / t.a if y < 1976 else (t.f - t.a)  # goal average, then goal difference
    t = t.sort_values(["pts", "tie", "f"], ascending=False)
    t["pos"] = range(1, len(t) + 1)
    return t


def build_seasons(m):
    rows = []
    good = m[m["void"] == 0]
    for y, tier, g in full_tables():
        t = table(y, g); n = t.loc[NU]; s = season(y)
        home = good[(good.season == s) & (good.competition == "League") & (good.venue == "H")]["attendance"].dropna()
        full = len(home) >= 0.9 * (len(t) - 1)  # an average over a handful of games would mislead
        rows.append(dict(season=s, tier=tier, played=n.w + n.d + n.l, won=n.w, drawn=n.d, lost=n.l, goals_for=n.f,
                         goals_against=n.a, points=n.pts, position=n.pos, teams=len(t),
                         home_attendance_avg=round(home.mean()) if full else None,
                         home_attendance_max=home.max() if full else None,
                         home_attendance_min=home.min() if full else None, home_games_with_attendance=len(home)))
    d = pd.DataFrame(rows).sort_values("season").reset_index(drop=True)
    rank = {f"Round {i}": i for i in range(1, 6)} | {"Quarter-final": 6, "Semi-final": 7, "Final": 8}
    for comp, col in (("FA Cup", "fa_cup_reached"), ("League Cup", "league_cup_reached")):
        c = good[(good.competition == comp)]
        best = {s: max(g["round"], key=lambda r: rank.get(r, 0)) for s, g in c.groupby("season")}
        d[col] = d["season"].map(best)
    ints = [c for c in d if c.startswith("home_") or c in ("tier", "played", "won", "drawn", "lost", "goals_for",
            "goals_against", "points", "position", "teams")]
    d[ints] = d[ints].astype("Int64")
    return d


# ---------------------------------------------------------------- players, transfers, shots
def build_players(m):
    p = pd.read_csv(RAW / "tm/player_profiles.csv", low_memory=False)
    s = pd.read_csv(RAW / "tm/player_performances.csv", low_memory=False)
    s = s[s["team_id"] == 762].copy()
    t = pd.read_csv(RAW / "tm/transfer_history.csv", low_memory=False)
    t = t[(t["from_team_id"] == 762) | (t["to_team_id"] == 762)].copy()

    def yr(x):
        a = int(x[:2]); return season(a + (1900 if a > 50 else 2000))
    s["season"] = s["season_name"].map(yr)
    s = s.rename(columns={"competition_name": "competition", "nb_in_group": "squad", "nb_on_pitch": "appearances",
                          "subed_in": "sub_on", "subed_out": "sub_off", "direct_red_cards": "red_cards"})
    # The source's minutes_played is really minutes per goal for outfield players, so it is dropped.
    s = s[["player_id", "season", "competition", "squad", "appearances", "goals", "assists", "own_goals", "sub_on",
           "sub_off", "yellow_cards", "second_yellow_cards", "red_cards", "penalty_goals", "goals_conceded",
           "clean_sheets"]].sort_values(["season", "competition", "player_id"])
    s = s.astype({c: "Int64" for c in s.columns[3:]})

    t["season"] = t["season_name"].map(yr)
    t["direction"] = ["in" if x == 762 else "out" for x in t["to_team_id"]]
    t["other_club"] = [f if d == "in" else o for d, f, o in zip(t["direction"], t["from_team_name"], t["to_team_name"])]
    t = t.rename(columns={"transfer_date": "date", "transfer_type": "type", "value_at_transfer": "market_value_eur",
                          "transfer_fee": "fee_eur"})
    t = t[["player_id", "date", "season", "direction", "other_club", "type", "fee_eur", "market_value_eur"]]
    t = t.sort_values(["date", "player_id"]).drop_duplicates()

    ids = set(s["player_id"]) | set(t["player_id"])
    p = p[p["player_id"].isin(ids)].copy()
    # A few ids in the transfer history have no profile. Keep them, unnamed, so every link resolves.
    p = pd.concat([p, pd.DataFrame({"player_id": sorted(ids - set(p["player_id"]))})], ignore_index=True)
    p["name"] = p["player_name"].str.replace(r" \(\d+\)$", "", regex=True)
    tot = s.groupby("player_id").agg(recorded_appearances=("appearances", "sum"), recorded_goals=("goals", "sum"),
                                     first_season=("season", "min"), last_season=("season", "max"))
    p = p.merge(tot, how="left", left_on="player_id", right_index=True)
    p["height_cm"] = p["height"].where(p["height"] > 0)
    p = p.rename(columns={"country_of_birth": "birth_country", "place_of_birth": "birth_place"})
    p = p[["player_id", "name", "date_of_birth", "birth_place", "birth_country", "citizenship", "position", "foot",
           "height_cm", "first_season", "last_season", "recorded_appearances", "recorded_goals"]]
    p["foot"] = p["foot"].replace("N/A", None)
    for c in ("height_cm", "recorded_appearances", "recorded_goals"):
        p[c] = p[c].astype("Int64")
    names = p.set_index("player_id")["name"]
    s.insert(1, "player", s["player_id"].map(names))
    t.insert(1, "player", t["player_id"].map(names))

    # How complete is each season? 11 starters + substitutes used, against appearances recorded.
    lg = {"Premier League", "Championship", "First Division", "Second Division", "First Division (- 91/92)"}
    got = s[s["competition"].isin(lg)].groupby("season")["appearances"].sum()
    games = m[(m.competition == "League") & (m.void == 0)].groupby("season").size()
    c = pd.DataFrame({"league_matches": games, "appearances_recorded": got}).loc["1985-86":].reset_index()
    c["appearances_recorded"] = c["appearances_recorded"].fillna(0).astype(int)
    c["per_match"] = (c["appearances_recorded"] / c["league_matches"]).round(1)
    c["complete"] = (c["per_match"] >= 11).astype(int)
    return p.sort_values("name"), s, t, c


def build_shots():
    s = rds(RAW / "understat/shots.rds")
    s = s[(s["home_team"] == NU) | (s["away_team"] == NU)].copy()
    home = s["home_team"] == NU
    s["by"] = ["newcastle" if (h == (x == "h")) else "opponent" for h, x in zip(home, s["h_a"])]
    s["opponent"] = s["away_team"].where(home, s["home_team"]).map(canon)
    s["date"] = s["date"].astype(str).str[:10]
    s["season"] = s["season"].astype(int).map(season)
    s = s.rename(columns={"id": "shot_id", "X": "x", "Y": "y", "shotType": "shot_type",
                          "player_assisted": "assisted_by", "lastAction": "last_action", "xG": "xg"})
    s[["shot_id", "minute"]] = s[["shot_id", "minute"]].astype(int)
    s[["x", "y", "xg"]] = s[["x", "y", "xg"]].round(4)
    return s[["shot_id", "date", "season", "opponent", "by", "player", "minute", "result", "x", "y", "xg",
              "situation", "shot_type", "assisted_by", "last_action"]].sort_values(["date", "minute", "shot_id"])


def head_to_head(m):
    g = m[m["void"] == 0].copy()
    for r in "WDL":
        g[r] = (g["result"] == r).astype(int)
    h = g.groupby("opponent").agg(played=("W", "size"), won=("W", "sum"), drawn=("D", "sum"), lost=("L", "sum"),
                                  goals_for=("goals_for", "sum"), goals_against=("goals_against", "sum"),
                                  first_season=("season", "min"), last_season=("season", "max"))
    return h.sort_values(["played", "won"], ascending=False).reset_index()


def main():
    OUT.mkdir(exist_ok=True)
    matches, issues = build_matches()
    players, ps, transfers, cov = build_players(matches)
    tables = {"matches": matches, "seasons": build_seasons(matches), "head_to_head": head_to_head(matches),
              "players": players, "player_seasons": ps, "player_coverage": cov, "transfers": transfers,
              "shots": build_shots()}
    for name in ("managers", "honours", "club_records"):
        tables[name] = pd.read_csv(REF / f"{name}.csv", dtype=str if name != "managers" else None)
    db = OUT / "nufc.sqlite"
    db.unlink(missing_ok=True)
    with sqlite3.connect(db) as con:
        for name, d in tables.items():
            d.to_csv(OUT / f"{name}.csv", index=False)
            d.to_sql(name, con, index=False)
        con.execute("create unique index ix_match on matches(match_id)")
        con.execute("create index ix_match_date on matches(date)")
        con.execute("create unique index ix_player on players(player_id)")
        con.execute("create index ix_ps on player_seasons(player_id)")
    con.close()
    issues.to_csv(REF / "source_disagreements.csv", index=False)
    for name, d in tables.items():
        print(f"{name:16} {len(d):6}")
    print("source disagreements:", len(issues))


if __name__ == "__main__":
    main()
