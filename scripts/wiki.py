"""Read the saved Wikipedia wikitext, attendance pages and 11v11 pages."""
import html, json, pathlib, re, unicodedata
import pandas as pd

RAW = pathlib.Path(__file__).resolve().parent.parent / "raw"
NU = "Newcastle United"


def season(start):
    return f"{int(start)}-{(int(start) + 1) % 100:02d}"


def num(x):
    x = pd.to_numeric(str(x).replace(",", ""), errors="coerce")
    return None if pd.isna(x) else int(x)


def strip_refs(x):
    return re.sub(r"<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->", "", x, flags=re.S)


def plain(x):
    """Wikitext to plain text."""
    x = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", strip_refs(x))
    x = re.sub(r"\{\{.*?\}\}|<[^>]+>|'{2,}", " ", x, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(x)).strip()


def pages():
    return {k: v["text"] for k, v in json.loads((RAW / "wiki/pages.json").read_text()).items()}


FIELD = re.compile(r"\|\s*(\w+)\s*=\s*(.*?)(?=\n\s*\|\s*\w+\s*=|\|\s*(?:time|team1|team2|score|report|goals1|goals2|"
                   r"stadium|location|attendance|referee|result|note)\s*=|\Z)", re.S)
PAIR = re.compile(r"(\d+)\s*[–−-]\s*(\d+)")


def template(t, i):
    """The {{...}} starting at i, without its closing braces."""
    depth, j = 0, i
    while j < len(t):
        if t.startswith("{{", j):
            depth += 1; j += 2
        elif t.startswith("}}", j):
            depth -= 1; j += 2
            if not depth:
                break
        else:
            j += 1
    return t[i:j - 2]


def matches():
    """Every competitive match box in the season articles."""
    for title, t in pages().items():
        if not re.match(r"\d{4}–", title):
            continue
        for m in re.finditer(r"\{\{\s*football ?box", t, re.I):
            heads = re.findall(r"^=+\s*(.*?)\s*=+\s*$", t[:m.start()], re.M)
            head = plain(heads[-1]) if heads else ""
            if re.search("friendl|pre-season|testimonial", head, re.I):
                continue
            f = {k.lower(): v for k, v in FIELD.findall(template(t, m.start()))}
            get = lambda k: plain(f.get(k, ""))
            score, t1, t2 = PAIR.search(get("score")), get("team1"), get("team2")
            if not score or (NU in t1) == (NU in t2):
                continue
            home = NU in t1
            d = re.search(r"\{\{[^|}]*\|(?:df=\w+\|)?(\d{4})\|(\d+)\|(\d+)", f.get("date", ""))
            date = pd.to_datetime("-".join(d.groups()) if d else get("date") or None, errors="coerce", dayfirst=not d)
            gate = re.match(r"\d[\d,]*", get("attendance"))
            gate = int(gate[0].replace(",", "")) if gate else 0
            pens = PAIR.search(get("penaltyscore"))
            yield dict(date=None if pd.isna(date) else date.strftime("%Y-%m-%d"), season=season(title[:4]), home=home,
                       opponent=t2 if home else t1, hg=int(score[1]), ag=int(score[2]),
                       attendance=gate if gate >= 100 else None, ground=get("stadium") or None,
                       referee=get("referee") or None, round=get("round"), head=head,
                       extra_time=int("yes" in f.get("aet", "")),
                       shootout=None if not pens else "W" if (int(pens[1]) > int(pens[2])) == home else "L")


def top_scorers():
    """season -> (name or names, goals), all competitions."""
    out = {}
    for block in re.split(r"\n\|-", pages()["List of Newcastle United F.C. seasons"].replace("\n|}", "\n|-")):
        y = re.search(r"!\s*\[\[(\d{4})[–-]", block)
        cells = [c.strip() for c in re.findall(r"^\|(.*)$", strip_refs(block), re.M)]
        if y and len(cells) > 2 and plain(cells[-1]).isdigit():
            names = [plain(n) for n in re.split(r"<hr ?/?>|<br ?/?>", cells[-2])]
            out[season(y[1])] = ("; ".join(n for n in names if n), int(plain(cells[-1])))
    return out


def players():
    """Notable players: article title, position, appearances and goals in all competitions."""
    out = []
    for line in pages()["List of Newcastle United F.C. players"].splitlines():
        c = strip_refs(line).split("||")
        link = re.search(r"\[\[([^|\]]+)", c[0]) if len(c) >= 6 else None
        if link:
            t = link[1].strip()
            years = [int(y) for y in re.findall(r"\d{4}", c[3])]
            out.append(dict(title=t[0].upper() + t[1:], role=plain(c[2]), first=min(years), last=max(years), total_appearances=num(plain(c[4])),
                            total_goals=num(plain(c[5]))))
    return pd.DataFrame(out).drop_duplicates("title")


def gates():
    """season -> (average home league gate, average away league gate), as published."""
    out = {}
    for p in (RAW / "gate").glob("a*.html"):
        t = html.unescape(re.sub(r"<[^>]+>", "|", p.read_text(encoding="utf-8", errors="replace")))
        t = re.sub(r"\s*(\|\s*)+", "|", re.sub(r"\s+", " ", t))
        r = re.search(r"\|Newcastle United\|\d+\|([\d,]+)\|\d+\|([\d,]+)\|", t)
        if r:
            out[p.stem[1:]] = tuple(num(x) for x in r.groups())
    return out


def words(x):
    x = unicodedata.normalize("NFKD", x).encode("ascii", "ignore").decode().lower()
    return {w for w in re.findall(r"\w+", x) if len(w) > 3}


def eleven_dates():
    """season -> [(date, at home, opponent, (goals for, against))] from the saved 11v11 pages."""
    out = {}
    for p in sorted((RAW / "11v11").glob("*.html")):
        for r in re.findall(r"<tr>.*?</tr>", p.read_text(encoding="utf-8", errors="replace"), re.S):
            c = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()
                 for x in re.findall(r"<td.*?</td>", r, re.S)]
            if len(c) < 5 or not re.match(r"\d+-\d+", c[3]):
                continue
            h, a = c[1].split(" v ")
            x, y = map(int, re.match(r"(\d+)-(\d+)", c[3]).groups())
            home = h == NU
            out.setdefault(season(int(p.stem) - 1), []).append(
                (pd.to_datetime(c[0], format="%d %b %Y").strftime("%Y-%m-%d"), home, a if home else h,
                 (x, y) if home else (y, x)))
    return out
