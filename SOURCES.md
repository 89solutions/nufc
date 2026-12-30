# Where Newcastle United data lives

Status: **Used** = already in `data/`. **Next** = worth adding, not loaded yet. **Reference** = good for looking things up or checking, not for bulk loading. Notes on sources marked † come from general knowledge or a search listing; the site was not opened.

## Results and attendances

| Source | What it has | Status |
|---|---|---|
| [engsoccerdata](https://github.com/jalapic/engsoccerdata) | Every league result 1893 to 2025 (except 2022-23), FA Cup, League Cup, European Cup, play-offs and test matches | **Used**, the backbone. Its README says free for non-commercial use, with credit to James Curley |
| [worldfootballR_data](https://github.com/JaseZiv/worldfootballR_data) (FBref archive) | Attendance, ground, referee and xG for most games since 1993; cups since 2014 | **Used**. Archived, stops in September 2025 |
| [football-data.co.uk](https://www.football-data.co.uk/), 1993 to 2026 through [this mirror](https://github.com/RezaGooner/english-premier-league-match-dataset) | Half-time scores, referees, shots, corners, cards since 1993; this season with xG | **Used** |
| [openfootball](https://github.com/openfootball/england) | Recent cups and Champions League | **Used**. Public domain |
| [11v11](https://www.11v11.com/teams/newcastle-united/tab/matches/season/1902/) | A page of matches for each season | **Used** for 1968 to 2012 European dates and penalty shoot-outs. Its match pages are **Next** for more detail |
| [English Football League Tables](https://www.englishfootballleaguetables.co.uk/stats/Report/gate/a1926-27.html) | Average crowds for every season from 1898-99 | **Used** |
| [worldfootball.net](https://www.worldfootball.net/attendance/eng-premier-league-1927-1928/3/) | Attendance tables by season and competition | Reference. It refuses automated access |
| [Football Web Pages](https://www.footballwebpages.co.uk/newcastle-united/attendances) † | Attendances by season, has an API | Reference |
| [Wikipedia season articles](https://en.wikipedia.org/wiki/2025%E2%80%9326_Newcastle_United_F.C._season) | Match crowds, grounds and referees for the 1890s and 1983 onwards; recent cup ties | **Used** |
| [Premier League](https://www.premierleague.com/clubs/23/Newcastle/stats) † | Official club stats since 1992 | Reference |
| [Statista](https://www.statista.com/statistics/1318387/newcastle-united-attendance-by-season) † | Average attendance 2017 to 2023 | Reference, paywalled |

## Players and transfers

| Source | What it has | Status |
|---|---|---|
| [salimt/football-datasets](https://github.com/salimt/football-datasets) (Transfermarkt) | Profiles, season stats, transfers with fees | **Used**. Very thin before the mid-1990s and misses some big names |
| [Understat](https://understat.com/) via worldfootballR_data | Every league shot since 2014 with location and xG | **Used** |
| [Wikidata](https://www.wikidata.org/wiki/Q18716) | About 975 people listed as Newcastle players, with birth dates, years and league totals | **Used**. CC0 |
| [Wikipedia: players](https://en.wikipedia.org/wiki/List_of_Newcastle_United_F.C._players) | Notable players since 1895 with appearances and goals | **Used** |
| [transfermarkt-datasets](https://github.com/dcaribou/transfermarkt-datasets) | Appearances and goals match by match since 2012, line-ups, valuations; current to July 2026 | **Used**. Line-ups and valuations are **Next**. CC0 |
| [ewenme/transfers](https://github.com/ewenme/transfers) | Premier League transfers 1992 to 2022 | Checked, overlaps what is loaded |
| [Fantasy Premier League archive](https://github.com/vaastav/Fantasy-Premier-League) | Player points and prices by gameweek since 2016 | **Next** |
| [pl-catalogue](https://github.com/oladeeayo/pl-catalogue) | 2026-27 players and shots, weekly | **Next**, non-commercial only |
| [StatsBomb open data](https://github.com/hudl/open-data) | Detailed event data for selected matches | **Next**; which Newcastle games it covers is not checked |

## History

| Source | What it has | Status |
|---|---|---|
| [Club honours and records](https://www.newcastleunited.com/club/history/honours-and-records/) | Trophies, record scores, crowds and appearances | **Used** |
| [Wikipedia: managers](https://en.wikipedia.org/wiki/List_of_Newcastle_United_F.C._managers) | Every manager with record | **Used** |
| [Wikipedia: European football](https://en.wikipedia.org/wiki/Newcastle_United_F.C._in_European_football) | Every European tie | **Used** for ties other sources lack |
| [Wikipedia: seasons](https://en.wikipedia.org/wiki/List_of_Newcastle_United_F.C._seasons) | Final positions, cup runs, top scorers | **Used** |
| [Wikipedia: records](https://en.wikipedia.org/wiki/List_of_Newcastle_United_F.C._records_and_statistics) | Record appearances, scorers, fees | **Used** in part |
| [toon1892](https://www.toon1892.com/) | The fullest Newcastle archive: every match, player and manager | Reference. It blocks automated access, so ask its owner before using it in bulk |
| Paul Joannou, *Newcastle United: The Ultimate Record 1881–2011* † | The standard printed record, cited by Wikipedia | Reference |

## Money

| Source | What it has | Status |
|---|---|---|
| [Companies House](https://find-and-update.company-information.service.gov.uk/company/02529667/filing-history) † | Filed accounts | **Next** |
| Club accounts: [2022](https://www.newcastleunited.com/media/75472/nul-2022-signed-financial-statements.pdf), [2023](https://www.newcastleunited.com/media/83718/nul-2023-signed-financial-statements.pdf) † | Signed statements | **Next** |
| [Swiss Ramble](https://swissramble.substack.com/p/newcastle-united-finances-202324) † | Analysis of each year's accounts | Reference |
| [Capology](https://capology.com/club/newcastle/finances/) † | Estimated wages | Reference |

## Live feeds

[football-data.org](https://www.football-data.org/), [API-Football](https://api-football.com), [TheSportsDB](https://www.thesportsdb.com/documentation) and [Sportmonks](https://www.sportmonks.com/football-api/) † offer APIs; most need a key, and none has been set up.

## Reuse

This repository is public, and several sources limit reuse. engsoccerdata asks for non-commercial use with credit. The Transfermarkt, FBref and Understat figures reached here through other people's public copies, and those sites' own terms may not allow republishing. Text and tables from Wikipedia are CC BY-SA and need credit. Check before using this commercially, or make the repository private.
