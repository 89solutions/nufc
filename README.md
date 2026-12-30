# Newcastle United data

Results, seasons, attendances, players, transfers, shots, managers and honours, from 1892-93 to the 2026-27 season, as CSV files and one SQLite database. [SOURCES.md](SOURCES.md) lists where everything came from and what else is out there.

## Tables

All in `data/`. `data/nufc.sqlite` holds the same tables.

| File | Rows | What a row is |
|---|---|---|
| `matches.csv` | 5,626 | A competitive match. Goals and stats read `_for` (Newcastle) and `_against` |
| `seasons.csv` | 122 | A league season: record, points, final position, home crowds, cup progress, top scorer |
| `head_to_head.csv` | 187 | All-time record against one opponent |
| `players.csv` | 1,018 | A player, with career totals where known |
| `player_seasons.csv` | 2,007 | A player's season in one competition |
| `player_coverage.csv` | 42 | How complete the player-season figures are |
| `appearances.csv` | 8,066 | One player in one match, 2012-13 to 2025-26 |
| `goals.csv` | 1,584 | A goal for or against, with scorer and minute, 2012-13 to 2025-26 |
| `transfers.csv` | 872 | A move in or out, including loans; fees in euros |
| `shots.csv` | 9,778 | A shot in a Newcastle league game, 2014 to September 2025, by either side |
| `managers.csv` | 48 | A spell in charge |
| `honours.csv` | 41 | A trophy or runners-up finish |
| `club_records.csv` | 14 | A club record |

`player_id` links the player tables, and `match_id` links appearances and goals to matches. `date` links shots to matches, and `season` links everything else. Player ids are Wikidata ids where there is one.

```sql
-- Record against Sunderland, home and away
select venue, count(*) played, sum(result = 'W') won, sum(result = 'D') drawn, sum(result = 'L') lost
from matches where opponent = 'Sunderland' and void = 0 group by venue;
```

## Reading the matches table

- `venue` is H, A or N (neutral). FA Cup semi-finals and finals and League Cup finals are N.
- `result` is the score on the day. A tie settled on penalties is a D, with `shootout` W or L.
- `void = 1` marks three 1939-40 games expunged by the war and the 1974 FA Cup tie with Nottingham Forest that was replayed. Leave these out of totals.
- Cup scores include extra time.
- `source` supplied the score. `enriched_from` lists sources that added crowd, referee or stats.
- An empty cell means unknown, never zero.

## Known gaps

- **Match crowds before 1993** exist for only 481 games, mostly from the 1890s and 1983 to 1993. `seasons.csv` has the average home crowd for every season except 2020-21, which was played almost entirely behind closed doors.
- **Average crowds** come from published figures up to 1992-93 and mostly from the matches here after that; `home_attendance_source` says which.
- **Player career totals** come from two places. `league_appearances` and `league_goals` are Wikidata's and vary in quality. `total_appearances` and `total_goals` cover all competitions, for the 200 or so players on Wikipedia's list. About 150 players have neither, and Wikidata's list includes some who never played for the first team.
- **Player seasons** are close to full only from 2015-16 to 2025-26 (`complete = 1` in `player_coverage.csv`). Do not add them up for all-time lists; use the career totals.
- **`appearances.csv` and `goals.csv`** have nothing for 2016-17, miss some cup ties, and stop in May 2026.
- **League Cup ties before 1992** that went to extra time and were won there may show the 90-minute score. The ones that could be spotted are fixed in `reference/corrections.csv`.
- **Wikipedia's early season pages** give round-number crowds, which are estimates.
- Not covered: the 1892-93 Northern League, wartime football, Charity Shields other than 1996, most minor cups, friendlies.
- Managers' records are Wikipedia's and were not recalculated from the matches here.

## Rebuilding

```
pip install -r requirements.txt
python scripts/fetch.py      # about 600 MB into raw/, not committed
python scripts/build.py
python scripts/validate.py
```

`validate.py` checks the tables against published facts, including all 122 final league positions. `reference/` holds the small hand-entered tables, download checksums, and `source_disagreements.csv`, where two sources give different scores, dates or crowds.
