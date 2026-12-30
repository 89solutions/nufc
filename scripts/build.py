"""Turn raw/ and reference/ into the tidy tables in data/ (CSV plus one SQLite file)."""
import pathlib, re, sqlite3
import pandas as pd, pyreadr

import players, wiki
from wiki import num, season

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
    # Clubs' old names
    "Woolwich Arsenal": "Arsenal", "Ardwick": "Manchester City", "Newton Heath": "Manchester United",
    "Leicester Fosse": "Leicester City", "Burslem Port Vale": "Port Vale", "Walsall Town Swifts": "Walsall",
    # Europe
    "FK Dubnica": "Dubnica", "Croatia Zagreb": "Dinamo Zagreb", "AS Monaco": "Monaco", "Royal Antwerp": "Antwerp",
    "Stevenage": "Stevenage Borough", "Scunthorpe": "Scunthorpe United",
    "Brighton and Hove Albion": "Brighton & Hove Albion", "Deportivo de La Coruña": "Deportivo La Coruña",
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
def fd(path):
    """A football-data.co.uk season. The mirror uses ISO dates, the site itself dd/mm/yyyy."""
    d = pd.read_csv(path, encoding="utf-8-sig")
    if d["Date"].str.contains("/").any():
        d["Date"] = pd.to_datetime(d["Date"], format="%d/%m/%Y").dt.strftime("%Y-%m-%d")
    return d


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
        for r, home, opp in of_sides(fd(p), "HomeTeam", "AwayTeam", "Newcastle"):
            yield row(date=r["Date"], season=season(y), competition="League", tier=1, opponent=opp, home=home,
                      hg=r["FTHG"], ag=r["FTAG"], source="football-data")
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
    # Smaller cups and early FA Cup qualifying ties, which only Wikipedia's season articles have
    for m in wiki.matches():
        comp, date = m["head"], m["date"] or ""
        qualifying = comp == "FA Cup" and ("1895-10" < date < "1895-12-31" or "1897-10" < date < "1897-12-31")
        if comp in ("Anglo-Italian Cup", "Charity Shield", "Zenith Data Systems Cup") or qualifying:
            m.update(competition=comp, source="wikipedia", round="Qualifying" if qualifying else None)
            yield row(**m)
    for m in wiki.matches():
        if m["season"] < "2025-26" or m["head"] not in ("FA Cup", "EFL Cup"):
            continue
        r = m["round"]
        m.update(competition="FA Cup" if m.pop("head") == "FA Cup" else "League Cup", source="wikipedia",
                 leg=1 if "first leg" in r else 2 if "second leg" in r else None,
                 round=rnd(re.sub(r" (first|second) leg", "", r), None))
        yield row(**m)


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
    dates = wiki.eleven_dates()
    for t in pd.read_csv(REF / "european_ties.csv").fillna("").to_dict("records"):
        comp = t["competition"].replace("UEFA ", "") if t["competition"] != "UEFA Cup" else "UEFA Cup"
        for leg, home in (("home_leg", True), ("away_leg", False)):
            f, a = (int(x) for x in t[leg].split("-"))
            hits = [d for d, h, o, score in dates.get(t["season"], []) if h == home and score == (f, a)
                    and wiki.words(t["opponent"]) & wiki.words(o)]
            yield row(date=hits[0] if len(hits) == 1 else None, season=t["season"], competition=comp, round=t["round"], opponent=t["opponent"],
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

    for c in pd.read_csv(REF / "corrections.csv").to_dict("records"):
        i = m.index[(m["date"] == c["date"]) & (m["opponent"] == c["opponent"])]
        assert len(i) == 1, c
        for k in ("goals_for", "goals_against", "extra_time", "shootout"):
            m.at[i[0], k] = None if pd.isna(c[k]) else c[k]
        m.at[i[0], "note"] = "Corrected: " + c["why"]
        if isinstance(c["new_date"], str):
            m.at[i[0], "date"] = c["new_date"]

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
        for r, home, opp in of_sides(fd(p), "HomeTeam", "AwayTeam", "Newcastle"):
            h, a = ("H", "A") if home else ("A", "H")
            v = {"ht_for": r[f"HT{h}G"], "ht_against": r[f"HT{a}G"], "referee": r["Referee"]}
            if "HxG" in r:
                v["xg_for"], v["xg_against"] = r[h + "xG"], r[a + "xG"]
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

    # Crowds still blank: Transfermarkt (since 2012), then Wikipedia's season articles. A match is found by date, or
    # by opponent, venue and score within the season, and is only filled in if the score agrees.
    by_tie = {}
    for i, s, o in zip(m.index, m["season"], m["opponent"]):
        by_tie.setdefault((s, o), []).append(i)
    for r in players.tm_games().to_dict("records"):
        i, home = by_date.get(r["date"]), r["home_club_id"] == 762
        if i is None:
            problems.append(("transfermarkt", r["date"], r["away_club_name" if home else "home_club_name"],
                             "no such match", None, None))
        elif pd.isna(m.at[i, "attendance"]) and pd.isna(m.at[i, "shootout"]):  # it adds shoot-out goals to scores
            s = (r["home_club_goals"], r["away_club_goals"])
            enrich(i, "transfermarkt", s if home else s[::-1],
                   {"attendance": num(r["attendance"]), "ground": r["stadium"], "referee": r["referee"]})
    for w in wiki.matches():
        s = (w["hg"], w["ag"]) if w["home"] else (w["ag"], w["hg"])
        i = by_date.get(w["date"])
        if i is None or m.at[i, "opponent"] != canon(w["opponent"]):
            c = [j for j in by_tie.get((w["season"], canon(w["opponent"])), [])
                 if m.at[j, "venue"] in ("N", "H" if w["home"] else "A")
                 and (m.at[j, "goals_for"], m.at[j, "goals_against"]) == s]
            i = c[0] if len(c) == 1 else None
        if i is None:
            problems.append(("wikipedia", w["date"], w["opponent"], "no such match: " + w["head"], None, s))
            continue
        old = m.at[i, "attendance"]
        if w["attendance"] and not pd.isna(old) and abs(old - w["attendance"]) > 0.05 * old:
            problems.append(("wikipedia", m.at[i, "date"], m.at[i, "opponent"], "attendance", old, w["attendance"]))
        if any(pd.isna(m.at[i, k]) and w[k] for k in ("attendance", "ground", "referee")):
            enrich(i, "wikipedia", s, {k: w[k] for k in ("attendance", "ground", "referee")})

    # League Cup finals and similar single-game neutral ties
    m.loc[(m["round"] == "Final") & m["competition"].isin(["League Cup", "FA Cup"]), "venue"] = "N"
    m.loc[(m["round"] == "Semi-final") & (m["competition"] == "FA Cup"), "venue"] = "N"
    m.loc[m["competition"] == "Charity Shield", "venue"] = "N"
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
    rows, gate, scorer = [], wiki.gates(), wiki.top_scorers()
    good = m[m["void"] == 0]
    for y, tier, g in full_tables():
        t = table(y, g); n = t.loc[NU]; s = season(y)
        home = good[(good.season == s) & (good.competition == "League") & (good.venue == "H")]["attendance"].dropna()
        # Early crowds are round estimates, so averages before 1993 are the published ones wherever they exist
        full = len(home) >= 0.9 * (len(t) - 1) and (y >= 1993 or s not in gate)
        rows.append(dict(season=s, tier=tier, played=n.w + n.d + n.l, won=n.w, drawn=n.d, lost=n.l, goals_for=n.f,
                         goals_against=n.a, points=n.pts, position=n.pos, teams=len(t),
                         home_attendance_avg=round(home.mean()) if full else gate.get(s, (None,))[0],
                         home_attendance_source="matches" if full else "published" if s in gate else None,
                         published_home_avg=gate.get(s, (None, None))[0],
                         published_away_avg=gate.get(s, (None, None))[1],
                         home_attendance_max=home.max() if full else None,
                         home_attendance_min=home.min() if full else None, home_games_with_attendance=len(home),
                         top_scorer=scorer.get(s, (None, None))[0],
                         top_scorer_goals=scorer.get(s, (None, None))[1]))
    d = pd.DataFrame(rows).sort_values("season").reset_index(drop=True)
    rank = {f"Round {i}": i for i in range(1, 6)} | {"Quarter-final": 6, "Semi-final": 7, "Final": 8}
    for comp, col in (("FA Cup", "fa_cup_reached"), ("League Cup", "league_cup_reached")):
        c = good[(good.competition == comp)]
        best = {s: max(g["round"], key=lambda r: rank.get(r, 0)) for s, g in c.groupby("season")}
        d[col] = d["season"].map(best)
    ints = [c for c in d if (c.startswith("home_") and c != "home_attendance_source") or
            c.startswith("published_") or c in ("top_scorer_goals", "tier", "played", "won", "drawn", "lost", "goals_for",
            "goals_against", "points", "position", "teams")]
    d[ints] = d[ints].astype("Int64")
    return d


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
    tables = {"matches": matches, "seasons": build_seasons(matches), "head_to_head": head_to_head(matches),
              **players.build(matches),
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
        con.execute("create index ix_app on appearances(player_id, match_id)")
        con.execute("create index ix_goal on goals(match_id)")
    con.close()
    issues.to_csv(REF / "source_disagreements.csv", index=False)
    for name, d in tables.items():
        print(f"{name:16} {len(d):6}")
    print("source disagreements:", len(issues))


if __name__ == "__main__":
    main()
