# Newcastle United data

Results, seasons, attendances, players, transfers, shots, managers and honours, from 1892-93 to the 2026-27 season, as CSV files and one SQLite database. [SOURCES.md](SOURCES.md) lists where everything came from and what else is out there.

## Tables

All in `data/`. `data/nufc.sqlite` holds the same tables.

| File | Rows | What a row is |
|---|---|---|
| `matches.csv` | 5,589 | A competitive match. Goals and stats read `_for` (Newcastle) and `_against` |
| `seasons.csv` | 122 | A league season: record, points, final position, home crowds, cup progress |
| `head_to_head.csv` | 178 | All-time record against one opponent |
| `players.csv` | 276 | A player in the Transfermarkt data |
| `player_seasons.csv` | 1,934 | A player's season in one competition |
| `player_coverage.csv` | 42 | How complete the player figures are, by season |
| `transfers.csv` | 872 | A move in or out, including loans; fees in euros |
| `shots.csv` | 9,778 | A shot in a Newcastle league game since 2014, by either side |
| `managers.csv` | 47 | A spell in charge |
| `honours.csv` | 41 | A trophy or runners-up finish |
| `club_records.csv` | 14 | A club record |

`player_id` links players, player seasons and transfers. `date` links shots to matches. `season` links everything else.

```sql
-- Record against Sunderland, home and away
select venue, count(*) played, sum(result = 'W') won, sum(result = 'D') drawn, sum(result = 'L') lost
from matches where opponent = 'Sunderland' and void = 0 group by venue;
```

## Reading the matches table

- `venue` is H, A or N (neutral). FA Cup semi-finals and finals and League Cup finals are N.
- `result` is the score on the day. A tie settled on penalties is a D, with `shootout` W or L.
- `void = 1` marks three 1939-40 games expunged by the war and the 1974 FA Cup tie with Nottingham Forest that was replayed. Leave these out of totals.
- `source` supplied the score. `enriched_from` lists sources that added crowd, referee or stats.
- An empty cell means unknown, never zero.

## Known gaps

- **Attendances before 1993** are almost all missing. 2007-08, 2009-10 and 2025-26 are missing too, along with half of 2008-09. Games in 2019-20 and 2020-21 without a crowd figure were mostly played behind closed doors.
- **2025-26 FA Cup and League Cup** ties are not in yet. **2026-27** stops at 12 October 2026 and has league games only.
- **Players are incomplete.** Season figures are close to full only from 2015-16 to 2024-25 (`complete = 1` in `player_coverage.csv`). Before that, players are missing, Alan Shearer among them, so do not use these for all-time lists. 25 player ids have no name in the source.
- **46 European matches** (1968 to 2012) have scores but no dates.
- Not covered: the 1892-93 Northern League, wartime football, Charity Shields, Texaco and Anglo-Italian Cups, friendlies.
- Managers' records are Wikipedia's and were not recalculated from the matches here.

## Rebuilding

```
pip install -r requirements.txt
python scripts/fetch.py      # about 350 MB into raw/, not committed
python scripts/build.py
python scripts/validate.py
```

`validate.py` checks the tables against published facts, including all 122 final league positions. `reference/` holds the small hand-entered tables, download checksums, and `source_disagreements.csv`, the five matches where two sources give different dates.
