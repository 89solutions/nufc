"""Check data/ against facts taken from other places. Exits 1 if anything fails."""
import pathlib, sqlite3, sys
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
D = {p.stem: pd.read_csv(p, low_memory=False) for p in (ROOT / "data").glob("*.csv")}
m, s = D["matches"], D["seasons"].set_index("season")
live = m[m["void"] == 0]
bad = []


def check(name, got, want):
    ok = got == want
    print("ok  " if ok else "FAIL", name, "" if ok else f"got {got!r}, want {want!r}")
    bad.extend([] if ok else [name])


# Final positions listed by Wikipedia's "List of Newcastle United F.C. seasons"
POS = {1893: "4 10 5 5 2 13 5 6 3 14 4 1 4 1 4 1 4 8 3 14 11 15",
       1919: "8 5 7 4 9 6 10 1 9 10 19 17 11 5 21 6 8 4 19 9",
       1946: "5 2 4 5 4 8 16 15 8 11 17 19 11 8 21 11 7 8 1 15 20 10 9 7 12 11 9 15 15 15 5 21 8 9 11 9 5 3 14 11 "
             "17 8 20 3 11 20 1 3 6 2 2 13 13 11 11 4 3 5 14 7 13 12 18 1 12 5 16 10 15 18 1 10 13 13 12 11 4 7 5 12"}
want = {f"{y + i}-{(y + i + 1) % 100:02d}": int(p) for y, t in POS.items() for i, p in enumerate(t.split())}
check("league positions match Wikipedia, every season",
      {k: (int(s.position[k]), v) for k, v in want.items() if s.position[k] != v}, {})
check("no season missing", sorted(set(want) ^ set(s.index)), [])

# Each season's match rows must add up to a full home-and-away programme
lg = live[(live.competition == "League") & (live.season < "2026-27")]
g = lg.groupby("season").size()
check("league matches per season", {k: (int(g[k]), 2 * (n - 1)) for k, n in s.teams.items()
                                    if g[k] != 2 * (n - 1) and k not in ("1987-88",)}, {})
for col, f in (("won", lambda x: (x.result == "W").sum()), ("goals_for", lambda x: x.goals_for.sum()),
               ("goals_against", lambda x: x.goals_against.sum())):
    t = lg.groupby("season")[["result", "goals_for", "goals_against"]].apply(f)
    check(f"matches add up to seasons.{col}", {k: int(t[k]) for k in s.index if t[k] != s[col][k]}, {})

# Records and finals the club publishes
row = lambda **k: live.loc[(live[list(k)] == pd.Series(k)).all(axis=1), "goals_for goals_against".split()].values.tolist()
check("record win 13-0 v Newport County", row(date="1946-10-05"), [[13, 0]])
check("record defeat 0-9 v Burton Wanderers", row(date="1895-04-15"), [[0, 9]])
check("8-0 at Sheffield United", row(date="2023-09-24"), [[8, 0]])
fin = live[live["round"] == "Final"]
for comp in ("FA Cup", "League Cup"):
    last = fin[fin.competition == comp].groupby("season").tail(1).set_index("season").result
    h = D["honours"]; h = h[h.competition == comp].set_index("season").result
    check(f"{comp} finals agree with honours", {k: v for k, v in last.items()},
          {k: "W" if v == "winners" else "L" for k, v in h.sort_index().items()})
t = s[(s.position == 1)].groupby("tier").apply(lambda x: list(x.index), include_groups=False).to_dict()
check("titles", t, {1: ["1904-05", "1906-07", "1908-09", "1926-27"], 2: ["1964-65", "1992-93", "2009-10", "2016-17"]})
sh = live[(live.season == "1996-97") & (live.opponent == "Manchester United") & (live.venue == "H")]
check("5-0 v Manchester United, 1996", sh[["goals_for", "goals_against"]].values.tolist(), [[5, 0]])

# Structure
check("match ids unique", bool(m.match_id.is_unique), True)
check("no date twice", m.date.dropna()[m.date.dropna().duplicated()].tolist(), [])
check("dates fall inside their season", m[m.date.notna() & ~((m.date >= m.season.str[:4] + "-07-01") & (
    m.date <= (m.season.str[:4].astype(int) + 1).astype(str) + "-07-31"))][["match_id", "date"]].values.tolist(), [])
check("attendance plausible", m[(m.attendance < 500) | (m.attendance > 130000)][["match_id", "attendance"]].values.tolist(), [])
check("half-time never exceeds full-time", int(((m.ht_for > m.goals_for) | (m.ht_against > m.goals_against)).sum()), 0)
ids = set(D["players"].player_id)
for x in ("player_seasons", "transfers"):
    check(f"{x} all link to players", sorted(set(D[x].player_id) - ids), [])
with sqlite3.connect(ROOT / "data/nufc.sqlite") as con:
    check("SQLite matches the CSV files", {n: con.execute(f"select count(*) from {n}").fetchone()[0] for n in sorted(D)},
          {n: len(D[n]) for n in sorted(D)})

print("\nCoverage (non-void matches):")
c = live.assign(era=pd.cut(live.season.str[:4].astype(int), [0, 1914, 1945, 1992, 2030],
                           labels=["to 1915", "1919-46", "1946-93", "1993 on"]))
print(c.groupby("era", observed=True).agg(matches=("season", "size"), attendance=("attendance", "count"),
      referee=("referee", "count"), shots=("shots_for", "count")).to_string())
print(f"\n{len(bad)} failed")
sys.exit(bool(bad))
