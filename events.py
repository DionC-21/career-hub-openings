"""Collects upcoming hackathons and conferences and writes the pages under events/.

Hackathons are for computer science and computer engineering. Conferences are sorted by major.

Inputs:
  events_seed.json   society and career conferences checked by hand (NSBE, SHPE, SWE, ASCE ...).
  public GitHub data, cloned into cache/events:
    Hack-HQ/hackhq                         hackathons (JSON)
    gkarpe2204/student-opportunities       hackathons from MLH and Devpost (JSON)
    tech-conferences/conference-data       developer conferences (JSON)
    huggingface/ai-deadlines               AI and robotics research conferences (YAML)
    sec-deadlines/sec-deadlines.github.io  security research conferences (YAML)

Outputs:
  events/README.md             counts and links
  events/hackathons.md         upcoming hackathons: United States, Canada, online
  events/<major>.md            conferences for one major
  data/events/hackathons.json, data/events/<major>.json, data/events/index.json

An event leaves the list the day after it ends. Python 3.9+, standard library only (needs `git`).

    python3 events.py             # collect and write everything
    python3 events.py --offline   # reuse the clones already in cache/events
"""
import argparse
import datetime as dt
import glob
import json
import pathlib
import re
import shutil
import subprocess
import sys

import programs
import years

HERE = pathlib.Path(__file__).parent
CACHE = HERE / "cache" / "events"
NAMES = {"aerospace": "Aerospace engineering", "biomedical": "Biomedical engineering", "chemical": "Chemical engineering",
         "civil": "Civil engineering", "compsci": "Computer science", "computer": "Computer engineering",
         "electrical": "Electrical engineering", "environmental": "Environmental engineering",
         "industrial": "Industrial engineering", "mechanical": "Mechanical engineering"}
HACKATHON_MAJORS = ["compsci", "computer"]
REPOS = {"hackhq": "Hack-HQ/hackhq", "student": "gkarpe2204/student-opportunities",
         "confs": "tech-conferences/conference-data", "ai": "huggingface/ai-deadlines",
         "sec": "sec-deadlines/sec-deadlines.github.io"}

STATES = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA "
             "RI SC SD TN TX UT VT VA WA WV WI WY DC PR".split())
PROVINCES = set("AB BC MB NB NL NS NT NU ON PE QC SK YT".split())
MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
SCHOOL_AGE = re.compile(r"high school|middle school|\bK-?12\b|ages? \d+\s*[–-]\s*1[0-8]\b|\bteens?\b", re.I)

# confs.tech topic file -> majors. Topics left out (leadership, product, ux, tech-comm) are not engineering events.
TOPIC_MAJORS = {"iot": ["computer", "electrical", "compsci"], "networking": ["computer", "compsci"],
                "data": ["compsci", "industrial"], "security": ["compsci", "computer"]}
for _t in ("android", "api", "devops", "dotnet", "general", "golang", "ios", "java", "javascript", "kotlin", "opensource",
           "php", "python", "sre", "testing", "typescript", "accessibility", "rust", "ruby", "css", "graphql", "cpp", "elixir"):
    TOPIC_MAJORS.setdefault(_t, ["compsci"])
# ai-deadlines tag -> majors (first match wins; anything else is computer science)
TAG_MAJORS = [("robotics", ["compsci", "computer", "electrical", "mechanical"]),
              ("signal-processing", ["electrical", "computer", "compsci"]),
              ("computer-vision", ["compsci", "computer"])]


def region_of(place, country=""):
    """'US', 'Canada', 'Online' or 'Other' from a free-text place."""
    text = f"{place} {country}".strip()
    if re.search(r"\b(online|virtual|remote|everywhere|worldwide)\b", text, re.I):
        return "Online"
    if re.search(r"\b(U\.?S\.?A\.?|United States|U\.S\.)\b", text):
        return "US"
    if re.search(r"\bCanada\b", text):
        return "Canada"
    tail = re.search(r",\s*([A-Z]{2})\s*$", place.strip())
    if tail and tail.group(1) in STATES:
        return "US"
    if tail and tail.group(1) in PROVINCES:
        return "Canada"
    return "Other"


def span(start, end):
    """'Jan 8–10, 2027' or 'Mar 31 – Apr 4, 2027' from two ISO dates."""
    if not start:
        return "Dates not set"
    a = dt.date.fromisoformat(start)
    b = dt.date.fromisoformat(end) if end else a
    if a == b:
        return f"{a:%b} {a.day}, {a.year}"
    if (a.year, a.month) == (b.year, b.month):
        return f"{a:%b} {a.day}–{b.day}, {a.year}"
    if a.year == b.year:
        return f"{a:%b} {a.day} – {b:%b} {b.day}, {a.year}"
    return f"{a:%b} {a.day}, {a.year} – {b:%b} {b.day}, {b.year}"


def month_span(text, year):
    """ISO start and end from 'May 17-20', 'June 28 - July 1' or 'March 22' plus a year."""
    m = re.match(r"\s*([A-Za-z]{3})[a-z.]*\s+(\d{1,2})(?:\s*[-–]\s*(?:([A-Za-z]{3})[a-z.]*\s+)?(\d{1,2}))?", text or "")
    if not m or m.group(1).lower() not in MONTHS:
        return "", ""
    try:
        start = dt.date(int(year), MONTHS[m.group(1).lower()], int(m.group(2)))
        month2 = MONTHS.get((m.group(3) or m.group(1)).lower(), start.month)
        end = dt.date(int(year) + (1 if month2 < start.month else 0), month2, int(m.group(4))) if m.group(4) else start
    except ValueError:
        return "", ""
    return start.isoformat(), end.isoformat()


def fetch(repo, offline):
    folder = CACHE / repo.replace("/", "__")
    if (folder / ".git").exists():
        if not offline:
            subprocess.run(["git", "-C", str(folder), "pull", "-q", "--depth", "1", "--ff-only"], capture_output=True, timeout=300)
        return folder
    if offline:
        return None
    CACHE.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["git", "clone", "-q", "--depth", "1", f"https://github.com/{repo}.git", str(folder)],
                       capture_output=True, text=True, timeout=600)
    if r.returncode:
        print(f"  could not clone {repo}: {r.stderr.strip()[:200]}", file=sys.stderr)
        shutil.rmtree(folder, ignore_errors=True)
        return None
    return folder


# ---------- hackathons ----------

def name_key(name):
    """Same event from two lists should give the same key: 'BoilerMake XIV — Jan 22–24' == 'boilermake xiv'."""
    name = re.split(r"\s+[—–|]\s+|\s+\(", name)[0]
    return re.sub(r"[^a-z0-9]+", "", re.sub(r"\b20\d\d\b", "", name.lower()))


def url_key(url):
    return re.sub(r"^https?://(www\.)?", "", (url or "").split("?")[0]).rstrip("/").lower()


def hackhq(folder):
    for x in json.loads((folder / ".github/scripts/listings.json").read_text()):
        if not x.get("active") or not x.get("is_visible", True):
            continue
        place = "; ".join(x.get("locations") or [])
        fmt = x.get("format") or ""
        yield {"name": re.split(r"\s+[—–]\s+", x["title"])[0].strip(), "full": x["title"], "url": x.get("url") or "",
               "start": x.get("startDate") or "", "end": x.get("endDate") or x.get("startDate") or "",
               "location": place, "format": "Online" if fmt == "Virtual" else fmt,
               "region": "Online" if fmt == "Virtual" else region_of(place),
               "apply_by": x.get("deadline") or "", "prize": x.get("prize") or "", "source": "HackHQ"}


def student_hackathons(folder):
    data = json.loads((folder / "data/conferences.json").read_text())
    for x in data.get("conferences", []):
        if x.get("category") != "hackathon":
            continue
        online = bool(x.get("online")) and not x.get("location")
        place = x.get("location") or ("Online" if online else "")
        country = x.get("country") or ""
        region = "Online" if online else {"United States": "US", "Canada": "Canada"}.get(country, region_of(place, country))
        prize = next((t for t in x.get("topics") or [] if "prize" in t.lower()), "")
        yield {"name": x["name"].strip(), "full": x["name"] + " " + " ".join(x.get("topics") or []), "url": x.get("url") or "",
               "start": x.get("start") or "", "end": x.get("end") or x.get("start") or "",
               "location": place if region != "Other" or not country else f"{place}, {country}".strip(", "),
               "format": "Online" if online else ("Hybrid" if x.get("online") else "In-Person"), "region": region,
               "apply_by": x.get("deadline") or "", "prize": prize,
               "source": {"mlh": "MLH", "devpost": "Devpost"}.get(x.get("source"), "student-opportunities")}


def one_each(rows):
    """Drop a second listing of one event: same start date, and one name begins with the other ('SpartaHack', 'SpartaHack 12')."""
    kept = []
    for r in sorted(rows, key=lambda r: (not r.get("top"), -len(r["name"]))):
        mine = name_key(r["name"])
        twin = next((k for k in kept if r["start"] and k["start"] == r["start"] and k["region"] == r["region"] and len(mine) > 5
                     and (name_key(k["name"]).startswith(mine) or (len(name_key(k["name"])) > 5 and mine.startswith(name_key(k["name"]))))), None)
        if twin:
            for field in ("end", "apply_by", "prize", "location"):
                twin[field] = twin[field] or r[field]
        else:
            kept.append(r)
    return kept


def hackathons(offline, today, stats):
    rows, seen = [], {}
    for key, reader in (("hackhq", hackhq), ("student", student_hackathons)):
        folder = fetch(REPOS[key], offline)
        if not folder:
            stats[REPOS[key]] = "unavailable"
            continue
        n = 0
        try:
            for r in reader(folder):
                n += 1
                if r["end"] and r["end"] < today:
                    continue
                if not r["url"].startswith("https://") or SCHOOL_AGE.search(r["full"]):
                    continue
                keys = [k for k in (name_key(r["name"]), url_key(r["url"])) if k]
                old = next((seen[k] for k in keys if k in seen), None)
                if old:                                                # same event in both lists: fill the gaps
                    for field in ("start", "end", "apply_by", "prize", "location"):
                        old[field] = old[field] or r[field]
                    continue
                r.pop("full")
                for k in keys:
                    seen[k] = r
                rows.append(r)
        except (OSError, ValueError, KeyError) as e:
            print(f"  {REPOS[key]}: {e}", file=sys.stderr)
        stats[REPOS[key]] = n
    for r in programs.hackathons(HACKATHON_MAJORS, today):               # run by companies
        r.pop("full")
        old = seen.get(name_key(r["name"])) or seen.get(url_key(r["url"]))
        if not old:
            rows.append(r)
        elif r.get("top"):                                             # hand-checked details win over the lists
            old.update({k: v for k, v in r.items() if v and k != "source"})
    rows = one_each(rows)
    rows.sort(key=lambda r: (r["start"] or "9999", r["name"].lower()))
    return rows


# ---------- conferences ----------

def confs_tech(folder, today):
    year = int(today[:4])
    for y in (year, year + 1):
        for f in sorted(glob.glob(str(folder / "conferences" / str(y) / "*.json"))):
            topic = pathlib.Path(f).stem
            majors = TOPIC_MAJORS.get(topic)
            if not majors:
                continue
            for x in json.loads(pathlib.Path(f).read_text()):
                place = ", ".join(p for p in (x.get("city"), x.get("country")) if p)
                yield {"name": x["name"], "url": x.get("url") or "", "start": x.get("startDate") or "",
                       "end": x.get("endDate") or x.get("startDate") or "", "location": place or "Online",
                       "region": region_of(place, x.get("country") or "") if place else "Online",
                       "kind": "developer", "topic": topic, "deadline": x.get("cfpEndDate") or "",
                       "deadline_label": "Talk proposals", "majors": majors, "source": "confs.tech"}


def yaml_items(text, first_key):
    """Split a flat YAML list into blocks, one per item. Enough for the two deadline lists; not a YAML parser."""
    return re.split(rf"(?m)^- {first_key}:", "\n" + text)[1:]


def field(block, key):
    m = re.search(rf"(?m)^\s{{2}}{key}:\s*(.*)$", block)
    return m.group(1).strip().strip("'\"") if m else ""


def ai_deadlines(folder):
    for f in sorted(glob.glob(str(folder / "src/data/conferences/*.yml"))):
        for block in yaml_items(pathlib.Path(f).read_text(errors="replace"), "title"):
            title = block.split("\n", 1)[0].strip().strip("'\"")
            start, end, year = field(block, "start"), field(block, "end"), field(block, "year")
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", start):
                continue
            tags = re.findall(r"(?m)^\s{2}- ([a-z][a-z-]+)\s*$", block)
            majors = next((m for tag, m in TAG_MAJORS if tag in tags), ["compsci"])
            # the next paper or abstract deadline
            dues = re.findall(r"type:\s*(submission|paper|abstract)\s*\n(?:.*\n)*?\s+date:\s*'?(\d{4}-\d{2}-\d{2})", block)
            place = ", ".join(p for p in (field(block, "city"), field(block, "country")) if p)
            yield {"name": f"{title} {year}".strip(), "url": field(block, "link"), "start": start, "end": end or start,
                   "location": place, "region": region_of(place, field(block, "country")), "kind": "research",
                   "topic": (tags[0].replace("-", " ") if tags else "machine learning"),
                   "deadlines": sorted(d for _, d in dues), "deadline_label": "Paper", "majors": majors, "source": "ai-deadlines"}


def sec_deadlines(folder):
    text = (folder / "_data/conferences.yml").read_text(errors="replace")
    for block in yaml_items(text, "name"):
        name, year = block.split("\n", 1)[0].strip().strip("'\""), field(block, "year")
        start, end = month_span(field(block, "date"), year) if year.isdigit() else ("", "")
        if not start:
            continue
        place = field(block, "place")
        yield {"name": f"{name} {year}", "url": field(block, "link"), "start": start, "end": end, "location": place,
               "region": region_of(place), "kind": "research", "topic": "security",
               "deadlines": sorted(re.findall(r'"(\d{4}-\d{2}-\d{2})', block)), "deadline_label": "Paper",
               "majors": ["compsci", "computer"], "source": "sec-deadlines"}


def seed_conferences():
    seed = json.loads((HERE / "events_seed.json").read_text())
    for c in seed["conferences"]:
        majors = list(NAMES) if c["majors"] == ["all"] else c["majors"]
        yield dict(c, majors=majors, kind="society", region="US", topic=c.get("org", ""), source="checked by hand",
                   deadline=c.get("deadline", ""), deadline_label=c.get("deadline_label", ""))
    return seed["checked"]


def seminars():
    """Free talks and webinar series per major, from events_seed.json. They repeat, so they have no end date."""
    out = {m: [] for m in NAMES}
    for s in json.loads((HERE / "events_seed.json").read_text()).get("seminars", []):
        for m in s["majors"]:
            out[m].append({k: v for k, v in s.items() if k != "majors"})
    for m in out:
        have = {url_key(s["url"]) for s in out[m]}
        out[m] += [w for w in programs.webinars(m) if url_key(w["url"]) not in have]
    return out


def conferences(offline, today, stats):
    rows = list(seed_conferences()) + list(programs.conferences(HACKATHON_MAJORS, today))
    for key, reader in (("confs", lambda f: confs_tech(f, today)), ("ai", ai_deadlines), ("sec", sec_deadlines)):
        folder = fetch(REPOS[key], offline)
        if not folder:
            stats[REPOS[key]] = "unavailable"
            continue
        n = 0
        try:
            for r in reader(folder):
                n += 1
                if "deadlines" in r:                                   # keep the next deadline that has not passed
                    r["deadline"] = next((d for d in r.pop("deadlines") if d >= today), "")
                rows.append(r)
        except (OSError, ValueError, KeyError) as e:
            print(f"  {REPOS[key]}: {e}", file=sys.stderr)
        stats[REPOS[key]] = n
    out = {m: [] for m in NAMES}
    seen = {m: set() for m in NAMES}
    for r in rows:
        if (r["end"] or r["start"]) < today or not str(r.get("url", "")).startswith("https://"):
            continue
        if r["region"] == "Other":                                     # United States, Canada and online only
            continue
        if r.get("deadline") and r["deadline"] < today:
            r["deadline"] = ""
        key = (name_key(r["name"]), r["start"][:7])
        for m in r["majors"]:
            if key not in seen[m]:
                seen[m].add(key)
                out[m].append({k: v for k, v in r.items() if k != "majors"})
    for m in out:
        out[m].sort(key=lambda r: (r["start"], r["name"].lower()))
    return out


# ---------- pages ----------

def cell(text):
    return str(text or "").replace("|", "/").replace("\n", " ").strip()


def short(date):
    if not date:
        return ""
    d = dt.date.fromisoformat(date)
    return f"{d:%b} {d.day}, {d.year}"


def hackathon_page(rows, today):
    lines = ["# Hackathons", "", "[All events](README.md) · [Openings by major](../README.md)", "",
             f"{sum(1 for r in rows if r['region'] != 'Other'):,} upcoming hackathons for computer science and computer engineering students, collected on {today}. "
             "A hackathon leaves this page the day after it ends. Events for high school students only are left out.", ""]
    top = [r for r in rows if r.get("top")]
    if top:
        lines += ["## Top college hackathons", "",
                  "Large or well-known ones that take students from other schools, plus the ones in Florida. Most are free with food included, and some help pay for travel. "
                  "Many fill up or admit in rounds, so apply weeks ahead. Those with no dates yet are at the end.", "",
                  "| Hackathon | Dates | Where | Apply by | Travel help | Good to know |", "| --- | --- | --- | --- | --- | --- |"]
        lines += [f"| [{cell(r['name'])}]({r['url']}) | {span(r['start'], r['end']) if r['start'] else 'Not posted yet'} | {cell(r['location'])} | "
                  f"{short(r['apply_by']) or 'See the site'} | {cell(r.get('travel', ''))} | {cell(r.get('note', ''))} |" for r in top]
        lines.append("")
        rows = [r for r in rows if not r.get("top")]
    groups = [("In person: United States", lambda r: r["region"] == "US" and r["start"]),
              ("In person: Canada", lambda r: r["region"] == "Canada" and r["start"]),
              ("Online", lambda r: r["region"] == "Online" and r["start"]),
              ("Dates not set yet", lambda r: not r["start"] and r["region"] != "Other")]
    for title, test in groups:
        part = [r for r in rows if test(r)]
        if not part:
            continue
        lines += [f"## {title}", "", f"{len(part)} events, soonest first.", "",
                  "| Hackathon | Dates | Where | Apply by | Prizes | Listed on |", "| --- | --- | --- | --- | --- | --- |"]
        for r in part:
            where = cell(r["location"]) or r["format"]
            if r["format"] == "Hybrid":
                where += " (hybrid)"
            lines.append(f"| [{cell(r['name'])}]({r['url']}) | {span(r['start'], r['end'])} | {where} | {short(r['apply_by'])} | "
                         f"{cell(r['prize'])[:60]} | {r['source']} |")
        lines.append("")
    other = sum(1 for r in rows if r["region"] == "Other")
    lines += [f"{other} more in other countries are in `data/events/hackathons.json`.", ""]
    return "\n".join(lines)


def conference_page(major, rows, today, checked, talks=()):
    lines = [f"# {NAMES[major]}: conferences", "",
             f"[All events](README.md) · [Openings](../majors/{major}/README.md) · [Certificates and courses](../learning/{major}/README.md)", "",
             f"{len(rows)} upcoming conferences in the United States, Canada or online, soonest first. Collected on {today}."]
    if major in HACKATHON_MAJORS:
        lines += ["", "Hackathons are on [their own page](hackathons.md)."]
    kinds = [("society", "Society, career and company conferences",
              f"Checked by hand on {checked} or later. Society ones have career fairs and student programs; company ones are run by employers."),
             ("developer", "Developer conferences", "From confs.tech. The date in the last column is when talk proposals close."),
             ("research", "Research conferences", "Where papers are published. The date in the last column is the next paper deadline.")]
    for kind, title, lead in kinds:
        part = [r for r in rows if r["kind"] == kind]
        if not part:
            continue
        third = "Run by" if kind == "society" else "Topic"
        last = "Note" if kind == "society" else "Deadline"
        lines += ["", f"## {title}", "", lead, "", f"| Conference | Dates | Where | {third} | {last} |", "| --- | --- | --- | --- | --- |"]
        for r in part:
            tail = cell(r.get("note")) if kind == "society" else short(r.get("deadline"))
            lines.append(f"| [{cell(r['name'])}]({r['url']}) | {span(r['start'], r['end'])} | {cell(r['location'])} | {cell(r['topic'])} | {tail} |")
    if talks:
        lines += ["", "## Free seminars and webinars", "", "Online and free to join live. Each page was read on the date shown.", "",
                  "| Series | Run by | When | Note | Checked |", "| --- | --- | --- | --- | --- |"]
        lines += [f"| [{cell(s['name'])}]({s['url']}) | {cell(s['org'])} | {cell(s['when'])} | {cell(s['note'])} | {short(s['checked'])} |" for s in talks]
    return "\n".join(lines) + "\n"


def write(hacks, confs, today, checked, stats):
    root, data = HERE / "events", HERE / "data" / "events"
    for folder in (root, data):
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
    (root / "hackathons.md").write_text(hackathon_page(hacks, today))
    (data / "hackathons.json").write_text(json.dumps({"updated": today, "majors": HACKATHON_MAJORS, "hackathons": hacks},
                                                     separators=(",", ":"), ensure_ascii=False))
    shown = [r for r in hacks if r["region"] != "Other"]
    index = ["# Hackathons and conferences", "", "[Openings by major](../README.md) · [Certificates and courses](../learning/README.md)", "",
             f"Collected on {today}. Society conferences were checked by hand on {checked}.", "",
             "## Hackathons", "",
             f"[{len(shown):,} upcoming hackathons](hackathons.md) for computer science and computer engineering: "
             f"{sum(1 for r in shown if r['region'] == 'US')} in the United States, "
             f"{sum(1 for r in shown if r['region'] == 'Canada')} in Canada, {sum(1 for r in shown if r['region'] == 'Online')} online.", "",
             "## Conferences", "",
             "| Major | Society and career | Developer | Research | Free seminars | Next conference |", "| --- | --- | --- | --- | --- | --- |"]
    counts, talks = {}, seminars()
    for m in sorted(NAMES, key=lambda k: NAMES[k]):
        rows = confs[m]
        (root / f"{m}.md").write_text(conference_page(m, rows, today, checked, talks[m]))
        (data / f"{m}.json").write_text(json.dumps({"updated": today, "major": NAMES[m], "conferences": rows, "seminars": talks[m],
                                                    "competitions": programs.of("hackathon", m, today)},
                                                   separators=(",", ":"), ensure_ascii=False))
        k = {kind: sum(1 for r in rows if r["kind"] == kind) for kind in ("society", "developer", "research")}
        counts[m] = dict(k, total=len(rows), seminars=len(talks[m]))
        nxt = f"{cell(rows[0]['name'])}, {span(rows[0]['start'], rows[0]['end'])}" if rows else ""
        index.append(f"| [{NAMES[m]}]({m}.md) | {k['society']} | {k['developer']} | {k['research']} | {len(talks[m])} | {nxt} |")
    index += ["", "[Everything run by companies, in one table](companies.md)", "", "## Where this comes from", ""]
    (root / "companies.md").write_text(programs.page((("conference", "Conferences"), ("webinar", "Webinars"), ("hackathon", "Hackathons and competitions")),
        "Conferences, webinars and competitions from companies", "Run or sponsored by companies, or where many employers exhibit. Past ones drop off by themselves.", today))
    index += [f"- [{repo}](https://github.com/{repo})" for repo in REPOS.values()]
    index += ["- `events_seed.json` in this repository, for the society conferences", ""]
    (root / "README.md").write_text("\n".join(index))
    summary = {"updated": today, "seed_checked": checked, "hackathons": len(hacks), "hackathons_shown": len(shown),
               "conferences": counts, "lists": stats}
    (data / "index.json").write_text(json.dumps(summary, indent=1))
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="reuse cache/events, do not touch the network")
    a = ap.parse_args()
    today = years.today().isoformat()
    stats = {}
    hacks = hackathons(a.offline, today, stats)
    confs = conferences(a.offline, today, stats)
    if not any(isinstance(n, int) and n for n in stats.values()):
        sys.exit("no list could be read; pages left as they were")
    checked = json.loads((HERE / "events_seed.json").read_text())["checked"]
    print(json.dumps(write(hacks, confs, today, checked, stats)))


if __name__ == "__main__":
    main()
