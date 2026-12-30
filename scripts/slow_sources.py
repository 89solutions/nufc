"""Sources fetched one request at a time: small sites and rate-limited services. Used by fetch.py."""
import json, time, urllib.error, urllib.parse, urllib.request

UA = {"User-Agent": "nufc-data-project/1.0 (python; non-commercial research)"}
GATES = "https://www.englishfootballleaguetables.co.uk/stats/Report/gate"
PAGES = {
    **{f"gate/a{y}-{(y + 1) % 100:02d}.html": f"{GATES}/a{y}-{(y + 1) % 100:02d}.html"
       for y in range(1898, 2025) if not (1915 <= y <= 1918 or 1939 <= y <= 1945 or y == 2020)},
    **{f"11v11/{y}.html": f"https://www.11v11.com/teams/newcastle-united/tab/matches/season/{y}/"
       for y in (1969, 1970, 1971, 1978, 1999, 2002, 2006, 2007, 2013)},
}
WIKI = "https://en.wikipedia.org/w/api.php"
WIKIDATA = "https://query.wikidata.org/sparql"
SPARQL = """SELECT ?p ?pLabel ?dob ?dod ?pobLabel ?natLabel ?start ?end ?apps ?goals ?tm ?art WHERE {
 ?p p:P54 ?s . ?s ps:P54 wd:Q18716 .
 OPTIONAL{?s pq:P580 ?start} OPTIONAL{?s pq:P582 ?end} OPTIONAL{?s pq:P1350 ?apps} OPTIONAL{?s pq:P1351 ?goals}
 OPTIONAL{?p wdt:P569 ?dob} OPTIONAL{?p wdt:P570 ?dod} OPTIONAL{?p wdt:P19 ?pob} OPTIONAL{?p wdt:P1532 ?nat}
 OPTIONAL{?p wdt:P2446 ?tm}
 OPTIONAL{?art schema:about ?p; schema:isPartOf <https://en.wikipedia.org/>}
 SERVICE wikibase:label { bd:serviceParam wikibase:language "en,mul". } }"""


def polite(url):
    """GET that waits as long as the server asks when it is rate limited."""
    for _ in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(int(e.headers.get("retry-after", 30)) + 1)
    raise RuntimeError(f"still rate limited: {url}")


def wikipedia():
    """Wikitext of every Newcastle season article and the player and season lists, 40 pages per request."""
    def title(y):
        end = y + 1 if y in (1899, 1999) else f"{(y + 1) % 100:02d}"
        return f"{y}–{end} Newcastle United F.C. season"
    titles = [title(y) for y in range(1892, 2027) if not (1915 <= y <= 1918 or 1940 <= y <= 1944)]
    titles += ["List of Newcastle United F.C. players", "List of Newcastle United F.C. seasons"]
    pages = {}
    for i in range(0, len(titles), 40):
        q = dict(action="query", prop="revisions", rvprop="content|ids", rvslots="main", redirects=1, format="json",
                 formatversion=2, titles="|".join(titles[i:i + 40]))
        more = {}
        while more is not None:
            r = json.loads(polite(WIKI + "?" + urllib.parse.urlencode({**q, **more})))
            for p in r["query"]["pages"]:
                if p.get("revisions"):
                    v = p["revisions"][0]
                    pages[p["title"]] = {"rev": v["revid"], "text": v["slots"]["main"]["content"]}
            more = r.get("continue")
            time.sleep(2)
    return json.dumps(pages, ensure_ascii=False).encode()


JOBS = {**{n: (u, lambda u=u: polite(u)) for n, u in PAGES.items()},
        "wiki/pages.json": (WIKI, wikipedia),
        "wikidata/players.json": (WIKIDATA, lambda: polite(
            WIKIDATA + "?format=json&query=" + urllib.parse.quote(SPARQL)))}
