"""Download the raw source files into raw/ (not committed) and record checksums.

Usage: python scripts/fetch.py [--force]
"""
import concurrent.futures as cf, datetime as dt, hashlib, json, pathlib, sys, time, urllib.request

from slow_sources import JOBS

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
GH = "https://raw.githubusercontent.com"
ENG = f"{GH}/jalapic/engsoccerdata/master"
FB = "https://github.com/JaseZiv/worldfootballR_data/releases/download"
TM = "https://media.githubusercontent.com/media/salimt/football-datasets/main/datalake/transfermarkt"
RG = f"{GH}/RezaGooner/english-premier-league-match-dataset/HEAD/RawData"
OF = f"{GH}/openfootball"

FILES = {
    **{f"eng/{f}.csv": f"{ENG}/data-raw/{f}.csv" for f in
       ("england", "facup", "leaguecup", "champs", "englandplayoffs")},
    "eng/england1939.rda": f"{ENG}/data/england1939.rda",
    "fbref/league.rds": f"{FB}/match_results/ENG_match_results.rds",
    **{f"fbref/{c}.rds": f"{FB}/match_results_cups/{c}_match_results.rds" for c in
       ("fa_cup", "efl_cup", "uefa_champions_league", "uefa_europa_league")},
    "understat/shots.rds": f"{FB}/understat_shots/EPL_shot_data.rds",
    **{f"tm/{f}.csv": f"{TM}/{f}/{f}.csv" for f in
       ("player_performances", "transfer_history")},
    # Unlike the other two, this one is an ordinary git file, not LFS.
    "tm/player_profiles.csv": f"{GH}/salimt/football-datasets/main/datalake/transfermarkt/player_profiles/player_profiles.csv",
    **{f"fd/{y % 100:02d}{(y + 1) % 100:02d}.csv": f"{RG}/season-{y % 100:02d}{(y + 1) % 100:02d}.csv"
       for y in range(1993, 2026)},
    "fd/2627.csv": "https://www.football-data.co.uk/mmz4281/2627/E0.csv",
    "tm/transfermarkt-datasets.zip":
        "https://pub-e682421888d945d684bcae8890b0ec20.r2.dev/data/transfermarkt-datasets.zip",
    "of/2024-25-eflcup.txt": f"{OF}/england/HEAD/2024-25/eflcup.txt",
    "of/2024-25-facup.txt": f"{OF}/england/HEAD/2024-25/facup.txt",
    "of/2025-26-cl.txt": f"{OF}/champions-league/HEAD/2025-26/cl.txt",
}


def get(item):
    name, url = item
    path = RAW / name
    if not path.exists() or "--force" in sys.argv:
        path.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "python-urllib"})
        with urllib.request.urlopen(req, timeout=300) as r:
            body = r.read()
        if body.startswith(b"version https://git-lfs"):
            raise RuntimeError(f"{name}: got an LFS pointer, not data")
        path.write_bytes(body)
    body = path.read_bytes()
    return name, {"url": url, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}


def one_at_a_time():
    for name, (url, fetch) in JOBS.items():
        path = RAW / name
        if not path.exists() or "--force" in sys.argv:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(fetch())
            time.sleep(0.5)
        body = path.read_bytes()
        yield name, {"url": url, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}


if __name__ == "__main__":
    with cf.ThreadPoolExecutor(8) as ex:
        got = dict(ex.map(get, FILES.items()))
    got.update(one_at_a_time())
    out = {"fetched": dt.date.today().isoformat(), "files": dict(sorted(got.items()))}
    (ROOT / "reference" / "raw_manifest.json").write_text(json.dumps(out, indent=1) + "\n")
    print(f"{len(got)} files, {sum(f['bytes'] for f in got.values()) / 1e6:.0f} MB")
