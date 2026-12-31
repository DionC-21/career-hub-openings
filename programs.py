"""Company certificates, webinars, conferences and competitions, from company_programs.json.

learning.py and events.py call this file, so its rows reach the same pages and data files as the rest.
To add one, copy a row in company_programs.json, change it, and run learning.py and events.py.

type          where it shows
certificate   data/learning/<major>.json and learning/companies.md
webinar       the free seminars of data/events/<major>.json and events/companies.md
conference    the conferences of data/events/<major>.json and events/companies.md
hackathon     data/events/hackathons.json for compsci and computer; the conferences of the other majors
              when it has a date; always "competitions" in data/events/<major>.json and events/companies.md
program       early-career programs, fellowships and lab internships: data/research/<major>.json and research/companies.md
scholarship   the same two places, marked as a scholarship

A program row with cohort: true is a cohort (Claude Corps, CodePath courses, the MLH Fellowship): it gets its own first section,
"Cohorts and fellowships", on those pages, and cohort: true in the data files.

A certificate row can also carry academy (such as "Anthropic Academy"), level (Beginner, Intermediate, Advanced or Exam), length,
certificate (what you get) and catalog. catalog: true keeps a course out of the per-major lists, so a whole academy catalog does not
bury them; it shows in learning/academies.md and data/learning/academies.json. CAUTION below goes on every page that lists certificates.

New finds go in through add_programs.py, which leaves out what is already listed or not tied to this repository.
Python 3.9+, standard library only.
"""
import json
import pathlib
import re

import years

HERE = pathlib.Path(__file__).parent
NAMES = {"aerospace": "Aerospace", "biomedical": "Biomedical", "chemical": "Chemical", "civil": "Civil",
         "compsci": "Computer science", "computer": "Computer", "electrical": "Electrical",
         "environmental": "Environmental", "industrial": "Industrial", "mechanical": "Mechanical"}
TYPES = ("certificate", "webinar", "conference", "hackathon", "program", "scholarship")
# a company here and the name its postings use, when they differ
POSTED_AS = {"google (kaggle)": "google", "siemens eda": "siemens", "siemens mobility": "siemens", "ni (emerson)": "emerson",
             "splunk (cisco)": "splunk", "broadcom (vmware)": "broadcom", "solidworks (dassault systemes)": "dassault systemes",
             "dell": "dell technologies"}


CAUTION = ("A certificate shows interest and can get a resume past a keyword filter. It does not replace projects, internships or research. "
           "Pick two or three that match the company or role you want, and list them below your projects.")
COHORTS = ("A cohort is a group that starts and finishes together: a paid fellowship, a free course taught live, or a mentored program. "
           "Most take applications for a few weeks once or twice a year, so the date matters more than for a job posting.")
LEVELS = ("Beginner", "Intermediate", "Advanced", "Exam")
# rows added before academies were named: the academy each company's certificates belong to
ACADEMY = {"Anthropic": "Anthropic Academy", "OpenAI": "OpenAI Academy", "NVIDIA": "NVIDIA Deep Learning Institute", "MathWorks": "MATLAB Academy",
           "Cisco": "Cisco Networking Academy", "Ansys": "Ansys Innovation Courses", "Google": "Google Skills", "Google (Kaggle)": "Kaggle Learn",
           "Hugging Face": "Hugging Face Learn", "Nordic Semiconductor": "Nordic Developer Academy", "Autodesk": "Autodesk Learn",
           "Oracle": "Oracle University", "IBM": "IBM SkillsBuild", "AWS": "AWS training", "Microsoft": "Microsoft Learn",
           "Databricks": "Databricks Academy", "Snowflake": "Snowflake University", "MongoDB": "MongoDB University", "Salesforce": "Salesforce Trailhead",
           "Linux Foundation": "Linux Foundation Training", "Microchip": "Microchip University", "Infineon": "Infineon Academy",
           "Schneider Electric": "Schneider Electric University", "Universal Robots": "Universal Robots Academy", "Bentley Systems": "Bentley Education",
           "Siemens Healthineers": "Siemens Healthineers Academy", "Procore": "Procore Learning", "GitHub": "GitHub Education"}


def read(name):
    path = HERE / name
    return json.loads(path.read_text()) if path.exists() else {}


def load(today=None):
    """Every row that is still on and whose link is not dead."""
    today = today or years.today().isoformat()
    dead = {u for u, v in read("program_links.json").get("links", {}).items() if v["result"] == "dead"}
    dead |= set(read("dead_links.json").get("links", {}))
    rows = []
    for r in read("company_programs.json").get("programs", []):
        last = r.get("end") or r.get("start") or ""
        if r["url"] in dead or (last and last < today) or (r["type"] in ("hackathon", "program", "scholarship") and r.get("deadline") and r["deadline"] < today):
            continue
        rows.append(r)
    return rows


def of(kind, major=None, today=None):
    return [r for r in load(today) if r["type"] == kind and (major is None or major in r["majors"])]


def same(url):
    return re.sub(r"^https?://(www\.)?", "", (url or "").split("?")[0]).rstrip("/").lower()


def with_deadline(r, today=None):
    """The note, plus the date to apply by while it is still ahead."""
    ahead = r.get("deadline") and r["deadline"] >= (today or years.today().isoformat())
    return f"{r['note']}. Apply by {r['deadline']}" if ahead else r["note"]


def add_certificates(certs, today=None):
    """Adds the company rows to {major: [certificate rows]}, skipping what the major already has."""
    for m, have in certs.items():
        links = {same(c.get("url")) for c in have}
        names = [c["name"].lower() for c in have]
        for r in of("certificate", m, today):
            if r.get("catalog"):
                continue
            title = r["name"] if r["company"].split()[0].lower() in r["name"].lower() else f"{r['company']}: {r['name']}"
            if same(r["url"]) in links or any(n in title.lower() for n in names):
                continue
            have.append({"name": title, "area": r["company"], "cost": r["cost"], "free": r["free"], "best_paid": False,
                         "notes": with_deadline(r, today), "url": r["url"], "cost_source": "", "checked": r["checked"]})
    return certs


def webinars(major, today=None):
    return [{"name": r["name"], "org": r["company"], "url": r["url"], "when": "See the page", "note": r["note"], "checked": r["checked"]}
            for r in of("webinar", major, today)]


def conferences(hackathon_majors, today=None):
    """Conference rows, plus dated competitions for the majors that have no hackathon page."""
    for r in load(today):
        if r["type"] not in ("conference", "hackathon") or not r.get("start"):
            continue
        contest = r["type"] == "hackathon"
        majors = [m for m in r["majors"] if not (contest and m in hackathon_majors)]
        note = f"{r['note']}. {r['cost']}" if r["note"] else r["cost"]
        if contest and r.get("deadline"):
            note = f"Apply by {r['deadline']}. {note}"
        yield {"name": r["name"] + (" (student competition)" if contest else ""), "org": r["company"], "url": r["url"],
               "start": r["start"], "end": r["end"], "location": r["location"], "region": "US", "kind": "society",
               "topic": r["company"], "note": note, "majors": majors, "source": "company", "deadline": "", "deadline_label": ""}


def hackathons(hackathon_majors, today=None):
    for r in of("hackathon", None, today):
        if not set(r["majors"]) & set(hackathon_majors):
            continue
        online = r.get("location", "Online") == "Online"
        yield {"name": r["name"], "full": r["name"], "url": r["url"], "start": r.get("start", ""), "end": r.get("end", ""),
               "location": r.get("location", ""), "format": "Online" if online else "In-Person", "region": "Online" if online else "US",
               "apply_by": r.get("deadline", ""), "prize": "", "source": r["company"],
               **({"top": True, "travel": r.get("travel", ""), "note": r["note"]} if r.get("top") else {})}


def research_rows(today=None):
    """Company programs and scholarships, shaped like the rows of research_seed.json. kind tells them apart from research."""
    for r in load(today):
        if r["type"] in ("program", "scholarship"):
            dates = f"{r['start']} to {r['end']}" if r.get("start") and r.get("end") else ""
            yield {"name": r["name"] + (" (scholarship)" if r["type"] == "scholarship" and "scholarship" not in r["name"].lower() else ""),
                   "org": r["company"], "where": r.get("location", ""), "majors": r["majors"], "deadline": r.get("deadline", ""), "dates": dates,
                   "pay": r["cost"], "url": r["url"], "note": r["note"], "checked": r["checked"], "kind": r["type"],
                   **({"cohort": True} if r.get("cohort") else {})}


def academies(today=None):
    """Every academy with its courses, easiest first: [{academy, company, majors, courses: [...]}], largest academy first."""
    groups = {}
    for r in of("certificate", None, today):
        name = r.get("academy") or ACADEMY.get(r["company"])
        if not name:
            continue
        g = groups.setdefault(name, {"academy": name, "company": r["company"], "majors": [], "courses": []})
        g["majors"] = sorted(set(g["majors"]) | set(r["majors"]))
        g["courses"].append({"name": r["name"], "url": r["url"], "level": r.get("level", ""), "length": r.get("length", ""), "cost": r["cost"],
                             "free": r["free"], "certificate": r.get("certificate", ""), "note": with_deadline(r, today), "checked": r["checked"]})
    order = {level: i for i, level in enumerate(LEVELS)}
    for g in groups.values():
        g["courses"].sort(key=lambda c: (order.get(c["level"], 1), not c["free"], c["name"].lower()))
        g["free"] = sum(c["free"] for c in g["courses"])
    return sorted(groups.values(), key=lambda g: (-len(g["courses"]), g["academy"].lower()))


def academies_page(today=None):
    cell = lambda t: str(t or "").replace("|", "/").replace("\n", " ").strip()
    groups = academies(today)
    lines = ["# Company academies", "", "[Openings by major](../README.md) · [Certificates and courses by major](README.md) · "
             "[Every company certificate](companies.md)", "", f"> **Before you start:** {CAUTION}", "",
             f"{sum(len(g['courses']) for g in groups)} courses, badges and exams from {len(groups)} company academies. "
             "Beginner courses come first in each table and paid exams last.", "",
             "| Academy | Courses | Free | Majors |", "| --- | --- | --- | --- |"]
    anchor = lambda name: re.sub(r"[^a-z0-9 -]", "", name.lower()).replace(" ", "-")
    for g in groups:
        majors = "All" if len(g["majors"]) == len(NAMES) else ", ".join(NAMES[m] for m in g["majors"])
        lines.append(f"| [{cell(g['academy'])}](#{anchor(g['academy'])}) | {len(g['courses'])} | {g['free']} | {majors} |")
    for g in groups:
        lines += ["", f"## {g['academy']}", "", "| Course | Level | Length | Cost | What you get | Note |", "| --- | --- | --- | --- | --- | --- |"]
        lines += [f"| [{cell(c['name'])}]({c['url']}) | {c['level']} | {cell(c['length'])} | {cell(c['cost'])} | {cell(c['certificate'])} | {cell(c['note'])} |"
                  for c in g["courses"]]
    return "\n".join(lines) + "\n"


def openings():
    return {re.sub(r"[^a-z0-9]", "", c[0].lower()): c[1] for c in read("data/companies.json").get("companies", [])}


def page(kinds, title, lead, today=None):
    """One table per kind, by company, with how many openings the company has in this repository."""
    count, rows = openings(), load(today)
    cell = lambda t: str(t or "").replace("|", "/").replace("\n", " ").strip()
    lines = [f"# {title}", "", "[Openings by major](../README.md) · [Certificates and courses](../learning/README.md) · "
             "[Hackathons and conferences](../events/README.md)", "", lead, "",
             *([f"> **Before you start:** {CAUTION}", ""] if any(k == "certificate" for k, _ in kinds) else []),
             "Openings is how many postings from that company are in this repository now. A blank means no match by name.", ""]
    for kind, heading in kinds:
        part = sorted((r for r in rows if (r["type"] == "program" and bool(r.get("cohort")) == (kind == "cohort") if kind in ("cohort", "program")
                                   else r["type"] == kind) and not r.get("top")), key=lambda r: (r["company"].lower(), r["name"].lower()))
        if not part:
            continue
        dated = kind in ("conference", "hackathon")
        lines += [f"## {heading}", "", *([COHORTS, ""] if kind == "cohort" else []), f"{len(part)} from {len({r['company'] for r in part})} companies and groups.", "",
                  "| Company | Openings | Name | " + ("Dates | Where | " if dated else "") + "Cost | Majors | Note |",
                  "| --- | --- | --- | " + ("--- | --- | " if dated else "") + "--- | --- | --- |"]
        for r in part:
            key = POSTED_AS.get(r["company"].lower(), r["company"].lower())
            n = count.get(re.sub(r"[^a-z0-9]", "", key), "")
            majors = "All" if len(r["majors"]) == len(NAMES) else ", ".join(NAMES[m] for m in r["majors"])
            when = f"{r.get('start', '')}{' to ' + r['end'] if r.get('end') and r['end'] != r.get('start') else ''} | {cell(r.get('location'))} | " if dated else ""
            note = cell(with_deadline(r, today))
            if r["checked_how"] == "listed":
                note += ". The site hides its page from checks, so confirm the details there"
            lines.append(f"| {cell(r['company'])} | {n} | [{cell(r['name'])}]({r['url']}) | {when}{cell(r['cost'])} | {majors} | {note} |")
        lines.append("")
    return "\n".join(lines)
