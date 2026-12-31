"""Collects certificates and courses for each major and writes the pages under learning/.

Two inputs:
  learning_seed.json     certificates checked by hand (name, cost for a student, link).
  company_programs.json  certificates that companies run (read by programs.py).
  learning_sources.json  public GitHub lists of free courses. Each list is cloned, its
                         markdown is read, and every course link becomes one row.

Outputs:
  learning/README.md                 one row per major
  learning/<major>/README.md         certificates, then the course topics
  learning/<major>/courses.md        every course, grouped by topic
  data/learning/<major>.json         the same rows for the career hub
  data/learning/index.json           counts and the date

Python 3.9+, standard library only (needs `git` on the PATH).

    python3 learning.py              # collect and write everything
    python3 learning.py --offline    # reuse the clones already in cache/learning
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
from urllib.parse import urlparse

import programs
import years

HERE = pathlib.Path(__file__).parent
CACHE = HERE / "cache" / "learning"
NAMES = {"aerospace": "Aerospace engineering", "biomedical": "Biomedical engineering", "chemical": "Chemical engineering",
         "civil": "Civil engineering", "compsci": "Computer science", "computer": "Computer engineering",
         "electrical": "Electrical engineering", "environmental": "Environmental engineering",
         "industrial": "Industrial engineering", "mechanical": "Mechanical engineering"}

MD_LINK = re.compile(r"\[((?:[^\[\]]|\[[^\]]*\])+)\]\(\s*<?(https?://[^)\s>]+)>?[^)]*\)")
HTML_LINK = re.compile(r"<a\s[^>]*href=[\"'](https?://[^\"']+)[\"'][^>]*>(.*?)</a>", re.I)
HEADING = re.compile(r"^(#{1,5})\s+(.*)$")
SUBTOPIC = re.compile(r"^\s*[-*]\s+(?:#{1,5}\s+)?\*\*([^*\[\]]{3,80})\*\*:?\s*$")
TITLE_BLOCK = re.compile(r"^\s*\*{3}(.+?)\*{3}")

# link text that names the action, not the course
GENERIC = re.compile(r"^\W*(link|website|web ?site|watch.*|course page|videos?( and data.*)?|lectures?( - .*)?|lecture (videos|notes|slides)|"
                     r"slides|notes|assignments?|labs?|readings?|resources?|syllabus|alt|here|download|playlist|youtube|"
                     r"video lectures?|course (website|materials?|notes|homepage)|homepage|materials?|code|repo|github|book|textbook|"
                     r"version|fall \d{4}|spring \d{4}|\d{4})\W*$", re.I)
SKIP_HOSTS = re.compile(r"(^|\.)(shields\.io|awesome\.re|discord\.(gg|com)|twitter\.com|x\.com|facebook\.com|linkedin\.com|"
                        r"patreon\.com|reddit\.com|t\.me|instagram\.com|amazon\.[a-z.]+|amzn\.to|badgen\.net|"
                        r"githubusercontent\.com|himpfen\.io|paypal\.com|buymeacoffee\.com|ko-fi\.com)$", re.I)
# a platform's front page is not a course
PLATFORM_ROOT = re.compile(r"(^|\.)(youtube\.com|khanacademy\.org|edx\.org|coursera\.org|udemy\.com|udacity\.com|nptel\.ac\.in)$", re.I)
COURSE_HOSTS = re.compile(r"(^|\.)(ocw\.mit\.edu|openlearninglibrary\.mit\.edu|youtube\.com|youtu\.be|coursera\.org|edx\.org|"
                          r"nptel\.ac\.in|khanacademy\.org|udacity\.com|open\.edu|ocw\.tudelft\.nl|online\.stanford\.edu|"
                          r"classcentral\.com|futurelearn\.com|swayam\.gov\.in|learn\.saylor\.org)$", re.I)
PLAIN_TOPIC = re.compile(r"^(courses?|open courses|educational resources|theory|technical tutorials|other|general|"
                         r"university course archives|misc(ellaneous)?)$", re.I)
COURSE_WORDS = re.compile(r"\b(courses?|lectures?|mooc|opencourseware|class(es)?|tutorials?|lessons?|curriculum|training series)\b", re.I)
PROVIDERS = [(r"ocw\.mit\.edu|openlearninglibrary\.mit\.edu", "MIT OpenCourseWare"), (r"youtube\.com|youtu\.be", "YouTube"),
             (r"coursera\.org", "Coursera"), (r"edx\.org", "edX"), (r"nptel\.ac\.in", "NPTEL"),
             (r"khanacademy\.org", "Khan Academy"), (r"udacity\.com", "Udacity"), (r"udemy\.com", "Udemy"),
             (r"open\.edu", "Open University"), (r"ocw\.tudelft\.nl", "TU Delft OpenCourseWare"),
             (r"freecodecamp\.org", "freeCodeCamp"), (r"github\.com|github\.io", "GitHub"),
             (r"stanford\.edu", "Stanford"), (r"berkeley\.edu", "UC Berkeley"), (r"cmu\.edu", "Carnegie Mellon"),
             (r"mit\.edu", "MIT"), (r"cornell\.edu", "Cornell"), (r"washington\.edu", "University of Washington"),
             (r"archive\.org", "Internet Archive")]


def clean(text):
    """Markdown and HTML out, plain words left."""
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r":[a-z0-9_+-]+:", " ", text)                       # :emoji: codes
    text = MD_LINK.sub(lambda m: m.group(1), text)
    text = re.sub(r"[*_`]+", "", text)
    text = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]", " ", text)
    return " ".join(text.split()).strip(" -–—:|")


def host_of(url):
    return (urlparse(url).netloc or "").lower().removeprefix("www.")


def provider_of(url):
    host = host_of(url)
    for pattern, name in PROVIDERS:
        if re.search(r"(^|\.)(" + pattern + r")$", host):
            return name
    return host


def cost_of(url):
    host = host_of(url)
    if re.search(r"(^|\.)udemy\.com$", host):
        return "Paid"
    if re.search(r"(^|\.)(coursera\.org|edx\.org)$", host):
        return "Free to audit"
    return "Free"


def keep_url(url, repo):
    u = urlparse(url)
    host = host_of(url)
    if not host or SKIP_HOSTS.search(host):
        return False
    if host == "github.com" and u.path.strip("/").lower().startswith(repo.lower()):
        return False                                                   # the list linking to itself
    if PLATFORM_ROOT.search(host) and len(u.path.strip("/")) < 2 and not u.query:
        return False
    return True


def first_link(line):
    """(name, url, rest of the line) for the first link on the line, or None."""
    best = None
    for m in MD_LINK.finditer(line):
        best = (m.start(), m.group(1), m.group(2), line[m.end():])
        break
    m = HTML_LINK.search(line)
    if m and (best is None or m.start() < best[0]):
        best = (m.start(), m.group(2), m.group(1), line[m.end():])
    return best[1:] if best else None


def parse(text, src):
    """Yield one dict per course link in a markdown file, following the rules in src."""
    include = re.compile(src["sections"], re.I) if src.get("sections") else None
    exclude = re.compile(r"^(contents?|table of contents|contribut\w+|license|related.*|community.*|team|code of conduct|"
                         r"legend|other awesome lists|contributors|congratulations|final project"
                         + ("|" + src["skip_sections"] if src.get("skip_sections") else "") + r")$", re.I)
    routes = [(re.compile(k, re.I), v) for k, v in (src.get("route") or {}).items()]
    cols = src.get("columns") or {}
    section, sub, pending, path = "", "", "", []
    for raw in text.splitlines():
        h = HEADING.match(raw)
        if h:
            level, name = len(h.group(1)), clean(h.group(2))
            path = path[:level - 1] + [""] * (level - 1 - len(path)) + [name]
            section, sub, pending = name, "", ""
            continue
        m = SUBTOPIC.match(raw)
        if m and src.get("subtopics"):
            sub = clean(m.group(1))
            continue
        m = TITLE_BLOCK.match(raw)
        if m:
            pending = clean(m.group(1))
            continue
        if not section or exclude.search(section):
            continue
        full = " / ".join(p for p in path if p)                       # every heading above this line
        trail = " / ".join(p for p in path[1:] if p)                  # the same without the page title
        if include and not (include.search(trail) or include.search(full)):
            continue
        if src.get("top_level_only") and raw[:1] in (" ", "\t"):
            continue
        if re.match(r"\s*\*\*(instructor|author|publisher)", raw, re.I):
            continue
        link = first_link(raw)
        if not link:
            continue
        name, url, rest = clean(link[0]), link[1].rstrip(".,"), link[2]
        if GENERIC.match(name) and "name" in cols and "|" in raw:      # a table with the title in its own column
            name = clean(raw.strip().strip("|").split("|")[cols["name"]])
        elif GENERIC.match(name):
            if not pending:
                continue
            name, pending = pending, ""                               # title sat on the line above the link
        if not keep_url(url, src["repo"]) or len(name) < 3:
            continue
        provider, level, hours = "", "", ""
        cells = [c.strip() for c in raw.strip().strip("|").split("|")] if "|" in raw else []
        if cells and cols:
            provider = clean(cells[cols["provider"]]) if len(cells) > cols.get("provider", 99) else ""
            level = clean(cells[cols["level"]]) if len(cells) > cols.get("level", 99) else ""
            hours = clean(cells[cols["hours"]]) if len(cells) > cols.get("hours", 99) else ""
        else:
            bold = re.match(r"\s*\*\*(.+?)\*\*", rest)                # "[CS 61C](url) **Great Ideas ...** *UC Berkeley*"
            if bold:
                name = f"{name}: {clean(bold.group(1))}"
                school = re.match(r"\s*\*([^*]+)\*", rest[bold.end():])
                provider = clean(school.group(1)) if school else ""
        if src.get("require_course_like") and not (COURSE_HOSTS.search(host_of(url)) or COURSE_WORDS.search(name + " " + clean(rest)[:160])):
            continue
        majors = src["majors"]
        for pattern, target in routes:
            if pattern.search(full):
                majors = target
                break
        topic = sub or (src.get("topic") or section)
        if PLAIN_TOPIC.match(topic) and src.get("label"):
            topic = src["label"]                                      # "Courses" says nothing once lists are merged
        yield {"name": name[:160], "url": url, "provider": provider or provider_of(url), "topic": topic,
               "kind": src.get("kind", "course"), "cost": cost_of(url), "level": level, "hours": hours,
               "majors": majors, "source": src["repo"]}


def fetch(repo, offline):
    """Shallow clone of a list into cache/learning. Returns the folder, or None if it cannot be had."""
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


def collect(offline=False):
    """Every course row from every list, plus a count per list."""
    rows, stats = [], {}
    for src in json.loads((HERE / "learning_sources.json").read_text())["lists"]:
        folder = fetch(src["repo"], offline)
        if not folder:
            stats[src["repo"]] = "unavailable"
            continue
        n = 0
        for pattern in src.get("files", ["README.md"]):
            for f in sorted(glob.glob(str(folder / pattern), recursive=True)):
                text = pathlib.Path(f).read_text(errors="replace")
                one = dict(src)
                if src.get("topic_from_title"):                        # one file per subject: the H1 is the topic
                    title = re.search(r"^#\s+(.+)$", text, re.M)
                    one["topic"] = re.sub(r"^Awesome\s+", "", clean(title.group(1))) if title else pathlib.Path(f).stem.replace("_", " ").title()
                for row in parse(text, one):
                    rows.append(row)
                    n += 1
        stats[src["repo"]] = n
    return rows, stats


def by_major(rows):
    """Split rows by major and drop repeats of the same link inside a major."""
    out = {m: [] for m in NAMES}
    seen = {m: set() for m in NAMES}
    for r in rows:
        key = re.sub(r"^https?://(www\.)?", "", r["url"]).rstrip("/").lower()
        for m in r["majors"]:
            if m in out and key not in seen[m]:
                seen[m].add(key)
                out[m].append({k: v for k, v in r.items() if k != "majors"})
    for m in out:
        out[m].sort(key=lambda r: (r["topic"].lower(), r["name"].lower()))
    return out


def certificates():
    """Hand-checked certificates per major: free ones first, the best paid one last."""
    seed = json.loads((HERE / "learning_seed.json").read_text())
    out = {m: [] for m in NAMES}
    for c in seed["certificates"]:
        general = c["majors"] == ["all"]
        for m in (list(NAMES) if general else c["majors"]):
            first = c["name"].split()[0].lower()
            if general and any(c.get("url") and c["url"] == k.get("url") or k["name"].split()[0].lower() == first for k in out[m]):
                continue                                               # the major already has its own row for this one
            out[m].append({k: v for k, v in c.items() if k != "majors"})
    programs.add_certificates(out)
    for m in out:
        out[m].sort(key=lambda c: (0 if c["free"] else 2 if c.get("best_paid") else 1))
    return out, seed["checked"]


def cell(text):
    return str(text or "").replace("|", "/").replace("\n", " ").strip()


def linked(name, url):
    return f"[{cell(name)}]({url})" if url else cell(name)


def write_pages(certs, courses, checked, today):
    root = HERE / "learning"
    shutil.rmtree(root, ignore_errors=True)
    index = ["# Certificates and courses by major", "", "[Openings by major](../README.md)", "",
             f"Certificates were checked by hand on {checked}. Course lists were collected on {today}.", "",
             f"> **Before you start:** {programs.CAUTION}", "",
             "[Company academies](academies.md) lists whole catalogs from Anthropic, OpenAI, NVIDIA and others, easiest course first.", "",
             "| Major | Certificates | Free certificates | Free courses that give a certificate | Other courses |",
             "| --- | --- | --- | --- | --- |"]
    for m in sorted(NAMES, key=lambda k: NAMES[k]):
        folder = root / m
        folder.mkdir(parents=True)
        cs, rows = certs[m], courses[m]
        with_cert = [r for r in rows if r["kind"] == "certificate"]
        plain = [r for r in rows if r["kind"] != "certificate"]
        index.append(f"| [{NAMES[m]}]({m}/README.md) | {len(cs)} | {sum(1 for c in cs if c['free'])} | {len(with_cert):,} | {len(plain):,} |")
        page = [f"# {NAMES[m]}: certificates and courses", "", "[All majors](../README.md) · [Openings](../../majors/" + m + "/README.md) · "
                "[Company academies](../academies.md)", "", f"> **Before you start:** {programs.CAUTION}", "",
                "## Certificates", "",
                f"Prices are what a student pays, checked on {checked}. Free ones come first; the row marked best paid is the one employers ask for most.", "",
                "| Certificate | Area | Cost for a student | Notes |", "| --- | --- | --- | --- |"]
        for c in cs:
            name = linked(c["name"], c.get("url"))
            if c.get("best_paid"):
                name = f"**Best paid:** {name}"
            page.append(f"| {name} | {cell(c.get('area'))} | {cell(c['cost'])} | {cell(c.get('notes'))} |")
        if rows:
            topics = {}
            for r in rows:
                topics.setdefault(r["topic"], []).append(r)
            page += ["", "## Courses", "",
                     f"{len(rows):,} courses in {len(topics)} topics, collected from public lists. [See every course](courses.md).", "",
                     "| Topic | Courses | With a certificate |", "| --- | --- | --- |"]
            body = [f"# {NAMES[m]}: courses", "", "[All majors](../README.md) · [" + NAMES[m] + " certificates](README.md)", "",
                    f"{len(rows):,} courses collected on {today}. The links come from public lists and were not opened one by one, so a few may be dead."]
            for topic in sorted(topics, key=str.lower):
                items = topics[topic]
                anchor = re.sub(r"[^a-z0-9 -]", "", topic.lower()).replace(" ", "-")
                page.append(f"| [{cell(topic)}](courses.md#{anchor}) | {len(items)} | {sum(1 for r in items if r['kind'] == 'certificate')} |")
                body += ["", f"## {topic}", "", "| Course | Provider | Cost | Certificate | Length |", "| --- | --- | --- | --- | --- |"]
                for r in items:
                    length = f"{r['hours']} h" if re.fullmatch(r"[\d.]+", r.get("hours") or "") else cell(r.get("hours"))
                    body.append(f"| {linked(r['name'], r['url'])} | {cell(r['provider'])} | {r['cost']} | {'Yes' if r['kind'] == 'certificate' else ''} | {length} |")
            (folder / "courses.md").write_text("\n".join(body) + "\n")
        else:
            page += ["", "## Courses", "", "No public course list for this major has been added yet."]
        (folder / "README.md").write_text("\n".join(page) + "\n")
    sources = json.loads((HERE / "learning_sources.json").read_text())["lists"]
    index += ["", "[Every company certificate in one table](companies.md)", "", "## Where the courses come from", ""]
    (root / "academies.md").write_text(programs.academies_page(today))
    (root / "companies.md").write_text(programs.page((("certificate", "Certificates and badges"),), "Certificates from companies",
        "Certificates, badges and job simulations that companies run themselves."))
    index += [f"- [{s['repo']}](https://github.com/{s['repo']})" for s in sources]
    index += ["", "A course can sit under more than one major. Embedded systems shows under computer engineering and computer science.", ""]
    (root / "README.md").write_text("\n".join(index))


def write_data(certs, courses, checked, today, stats):
    folder = HERE / "data" / "learning"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    counts = {}
    groups = programs.academies(today)
    (folder / "academies.json").write_text(json.dumps({"updated": today, "caution": programs.CAUTION, "levels": list(programs.LEVELS),
                                                       "academies": groups}, separators=(",", ":"), ensure_ascii=False))
    for m in NAMES:
        mine = [{"academy": g["academy"], "company": g["company"], "courses": len(g["courses"]), "free": g["free"]} for g in groups if m in g["majors"]]
        (folder / f"{m}.json").write_text(json.dumps(
            {"updated": today, "certificates_checked": checked, "major": NAMES[m], "caution": programs.CAUTION, "academies": mine,
             "certificates": certs[m], "courses": courses[m]}, separators=(",", ":"), ensure_ascii=False))
        counts[m] = {"certificates": len(certs[m]), "free_certificates": sum(1 for c in certs[m] if c["free"]),
                     "courses": len(courses[m]), "courses_with_certificate": sum(1 for r in courses[m] if r["kind"] == "certificate")}
    (folder / "index.json").write_text(json.dumps({"updated": today, "certificates_checked": checked, "caution": programs.CAUTION,
                                                   "academies": len(groups), "academy_courses": sum(len(g["courses"]) for g in groups),
                                                   "majors": counts, "lists": stats}, indent=1))
    return counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="reuse cache/learning, do not touch the network")
    a = ap.parse_args()
    today = years.today().isoformat()
    rows, stats = collect(a.offline)
    got = [n for n in stats.values() if isinstance(n, int)]
    if not got or sum(got) == 0:
        sys.exit("no list could be read; pages left as they were")
    courses = by_major(rows)
    certs, checked = certificates()
    write_pages(certs, courses, checked, today)
    counts = write_data(certs, courses, checked, today, stats)
    for repo, n in stats.items():
        print(f"  {repo}: {n}")
    print(json.dumps(counts))


if __name__ == "__main__":
    main()
