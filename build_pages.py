"""Writes the pages people read on GitHub: one folder per major, one page per career type.

Open postings (posted in the last OPEN_DAYS days) go under majors/. Older ones, up to
ARCHIVE_DAYS days, go under archive/. Anything older than that is dropped.
A past year leaves both in January and goes to archive/<year>/ (see years.py and archive_year.py).
A page holds at most PAGE_ROWS postings so GitHub can still show it.
"""
import datetime as dt
import json
import pathlib
import re
import shutil
from zoneinfo import ZoneInfo

import coops
import years

ET = ZoneInfo("America/New_York")

HERE = pathlib.Path(__file__).parent
OPEN_DAYS = 90
ARCHIVE_DAYS = 180
PAGE_ROWS = 1500
NAMES = {"aerospace": "Aerospace engineering", "biomedical": "Biomedical engineering", "chemical": "Chemical engineering",
         "civil": "Civil engineering", "compsci": "Computer science", "computer": "Computer engineering",
         "electrical": "Electrical engineering", "environmental": "Environmental engineering",
         "industrial": "Industrial engineering", "mechanical": "Mechanical engineering"}
KINDS = {"internship": "Internship", "job": "Entry-level job", "research": "Research"}


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def cell(text):
    return str(text or "").replace("|", "/").replace("\n", " ").strip()


CAPS = {"ai": "AI", "fpga": "FPGA", "asic": "ASIC", "ehs": "EHS", "it": "IT", "qa": "QA", "sre": "SRE",
        "devops": "DevOps", "pcb": "PCB", "rf": "RF", "simplify": "Simplify"}


def title_case(text):
    words = re.split(r"(\W+)", text)
    words = [CAPS.get(w, w) if i or w in CAPS and w != "it" or text.startswith("it and") else w for i, w in enumerate(words)]
    text = "".join(words)
    return text[:1].upper() + text[1:]


def posted_text(r):
    """'2026-12-28' when only the day is known, '2026-12-28 8:33 AM' with a time, '~' before a time read from the list's hourly update."""
    if not r.get("at"):
        return r["posted"]
    t = dt.datetime.fromisoformat(r["at"].replace("Z", "+00:00")).astimezone(ET)
    return f"{t:%Y-%m-%d} {'~' if r.get('at_approx') else ''}{t.hour % 12 or 12}:{t:%M %p}"


def table(rows):
    out = ["| Company | Role | Location | Type | Posted (Eastern) | Link |", "| --- | --- | --- | --- | --- | --- |"]
    last = None
    for r in rows:
        company = cell(r["company"])
        shown = "↳" if company == last else f"**{company}**"
        last = company
        where = cell(r.get("location")).replace(", United States", "")
        out.append(f"| {shown} | {cell(r['title'])} | {where} | {KINDS.get(r.get('kind'), 'Internship')} | {posted_text(r)} | [Apply]({r['url']}) |")
    return "\n".join(out)


def page(folder, major, sub, rows, today, archived):
    name = NAMES[major]
    head = f"# {name}: {title_case(sub)}" + (" (archive)" if archived else "")
    if archived:
        lead = f"{len(rows):,} older postings, up to {ARCHIVE_DAYS} days old, or for a season that has started. Many of these have closed."
    else:
        lead = f"{len(rows):,} postings from the last {OPEN_DAYS} days, newest first. Updated {today.isoformat()}."
    back = "[All majors](../../README.md) · [" + name + "](README.md)"
    note = ""
    if sub.startswith(("engineering role at", "hardware (simplify", "software (simplify")):
        note = "\n\nThe title of these roles does not name the field, so read the posting before you apply."
    (folder / f"{slug(sub)}.md").write_text(f"{head}\n\n{back}\n\n{lead}{note}\n\n{table(rows)}\n")


def main():
    today = years.today()
    open_since, old_since = years.since(today, OPEN_DAYS), years.since(today, ARCHIVE_DAYS)
    week = (today - dt.timedelta(days=7)).isoformat()
    shutil.rmtree(HERE / "majors", ignore_errors=True)
    for major in NAMES:                                  # archive/<year>/ stays
        shutil.rmtree(HERE / "archive" / major, ignore_errors=True)
    summary, showing = [], {}
    for major in sorted(NAMES, key=lambda m: NAMES[m]):
        f = HERE / "out" / f"{major}_listings.json"
        if not f.exists():
            continue
        rows = json.loads(f.read_text())
        rows = [r for r in rows if r.get("active") is not False and str(r.get("url", "")).startswith("https://") and (r.get("posted") or "") >= old_since]
        groups = {}
        for r in rows:
            groups.setdefault(str(r.get("subfield") or "general").lower(), []).append(r)
        index, total_open, total_week, total_old = [], 0, 0, 0
        for sub in sorted(groups, key=lambda s: -len(groups[s])):
            items = sorted(groups[sub], key=lambda r: (r["posted"], r.get("at", ""), r["company"]), reverse=True)
            is_open = lambda r: r["posted"] >= open_since and not years.season_over(r["title"], today)
            fresh = [r for r in items if is_open(r)]
            live, old = fresh[:PAGE_ROWS], (fresh[PAGE_ROWS:] + [r for r in items if not is_open(r)])[:PAGE_ROWS * 2]
            showing.setdefault(major, []).extend(live)
            if live:
                folder = HERE / "majors" / major
                folder.mkdir(parents=True, exist_ok=True)
                page(folder, major, sub, live, today, False)
            if old:
                folder = HERE / "archive" / major
                folder.mkdir(parents=True, exist_ok=True)
                page(folder, major, sub, old, today, True)
            new = sum(1 for r in live if r["posted"] >= week)
            total_open += len(live); total_week += new; total_old += len(old)
            index.append((sub, len(live), new, len(old)))
        lines = [f"# {NAMES[major]}", "", "[All majors](../../README.md)", "",
                 f"{total_open:,} open postings in {sum(1 for i in index if i[1])} career types. Updated {today.isoformat()}.", "",
                 "| Career type | Open | New this week | Archive |", "| --- | --- | --- | --- |"]
        for sub, n, new, old in index:
            link = f"[{title_case(sub)}]({slug(sub)}.md)" if n else title_case(sub)
            arch = f"[{old:,}](../../archive/{major}/{slug(sub)}.md)" if old else ""
            lines.append(f"| {link} | {n:,} | {new:,} | {arch} |")
        (HERE / "majors" / major).mkdir(parents=True, exist_ok=True)
        (HERE / "majors" / major / "README.md").write_text("\n".join(lines) + "\n")
        if (HERE / "archive" / major).exists():
            (HERE / "archive" / major / "README.md").write_text(f"# {NAMES[major]} (archive)\n\n[Back to the open postings](../../majors/{major}/README.md)\n")
        summary.append((major, total_open, total_week, total_old, index))
    extra = coops.write(showing, NAMES, today, cell, posted_text)
    lines = ["# Engineering openings by major", "",
             "Internships, entry-level jobs and research openings for engineering students, sorted by major and then by career type. "
             f"Updated {today.isoformat()}.", "",
             "| Major | Open postings | New this week | Archived |", "| --- | --- | --- | --- |"]
    for major, n, new, old, _ in summary:
        lines.append(f"| [{NAMES[major]}](majors/{major}/README.md) | {n:,} | {new:,} | {old:,} |")
    past = sorted((p.parent for p in (HERE / "archive").glob("20*/summary.json")), reverse=True)
    if past:
        lines += ["", "Past years: " + " · ".join(f"[{p.name}](archive/{p.name}/README.md)" for p in past)]
    lines += ["", "## Co-ops and cohorts", "",
              f"[Co-ops and cohorts](majors/{coops.FOLDER}/README.md): {extra['coops']:,} open co-ops by major, and {extra['cohorts']} cohorts and fellowships "
              "with their deadlines. Read the note there about enrollment and financial aid before you accept one.",
              "", "## Certificates and courses", "",
              "[Certificates and free courses for each major](learning/README.md): what each certificate costs a student, "
              "free ones first, and course lists grouped by topic.",
              "", "## Summer research", "",
              "[Paid summer research programs for undergraduates](research/README.md), by major, soonest deadline first.",
              "", "## Hackathons and conferences", "",
              "[Upcoming hackathons and conferences](events/README.md): hackathons for computer science and computer engineering, "
              "and conferences for every major, soonest first.",
              "", "## Career types by major", ""]
    for major, n, new, old, index in summary:
        lines += [f"### {NAMES[major]}", ""]
        lines += [f"- [{title_case(sub)}](majors/{major}/{slug(sub)}.md) ({k:,})" for sub, k, _, _ in index if k]
        lines.append("")
    lines += ["## How this list works", "",
              "- Posting times are Eastern. `~` marks the hour a posting reached the list, which can be later than the company's own time. Other times are the ones the source reports. "
              "No time means only the day is known.",
              f"- A posting stays on its page for {OPEN_DAYS} days after it was posted, then moves to the archive.",
              f"- The archive keeps it until it is {ARCHIVE_DAYS} days old, then it is removed.",
              f"- On January 1 the past year moves to its own archive. December's openings stay up through January {years.GRACE_DAYS}, then they move too.",
              "- A posting can sit under more than one major. A manufacturing engineer role shows under mechanical and industrial.",
              "- United States postings only.",
              "- The Theta Tau Phi Delta career hub reads the files in `data/`, which hold the newest 30 days for each major, never past the January rule.", "",
              "## Sources", "",
              "Public GitHub lists kept by SimplifyJobs and jobright-ai, plus the job boards in `sources.json`. "
              "LinkedIn, Indeed and Handshake are not used. [Employers with no posting here](MISSING.md).", "",
              "## For the maintainer", "",
              "| File | What it does |", "| --- | --- |",
              "| `scraper.py`, `majors.py` | Collect and filter postings. See `SCRAPER.md`. |",
              "| `build_pages.py` | Writes `majors/`, `archive/` and this page. |",
              "| `build_feed.py` | Writes `data/` for the career hub. |",
              "| `build_search.py` | Writes `data/companies.json` and `data/co/`, which let the hub search every company here. |",
              "| `coops.py` | Writes `majors/co-ops-and-cohorts/` and `data/coops/`. `build_pages.py` runs it. |",
              "| `learning.py` | Writes `learning/` and `data/learning/`: certificates and courses. See `LEARNING.md`. |",
              "| `company_programs.json`, `programs.py` | Certificates, webinars, conferences and competitions that companies run. `learning.py` and `events.py` add them to every major. |",
              "| `add_programs.py` | Filters new finds against this repository and adds the ones that pass to `company_programs.json`. |",
              "| `check_programs.py` | Opens every company link and saves the result in `program_links.json`. Runs on GitHub when the list changes. |",
              "| `events.py` | Writes `events/` and `data/events/`: hackathons and conferences. See `EVENTS.md`. |",
              "| `ai_companies.json` | AI companies the hub always keeps, with their majors, careers page and job board. Add a line to add a company. |",
              "| `research.py`, `research_seed.json` | Writes `research/` and `data/research/`: summer research programs, each read on its own page. |",
              "| `company_pages.json`, `company_pages.py` | Employers the public lists miss, each with a careers page the hub can open. |",
              "| `sources.json` | Job boards of companies the public lists miss (Oura, Reddit, Discord, Wisk). Read with `--live`. |",
              "| `watchlist.json`, `check_watchlist.py` | Well-known employers by field, and the check that writes `MISSING.md`. |",
              "| `years.py` | The January rule. Every builder asks it which openings may be on show. |",
              "| `archive_year.py` | Writes `archive/<year>/`, the permanent archive of a past year. |",
              "| `guard.py`, `publish.sh` | Stop a broken refresh from emptying the hub, and push the new files. |",
              "| `review.py` | Writes `REVIEW.md`: hand-checked entries that ended or need another look. |",
              "| `.github/workflows/daily.yml` | Runs the refresh five times a day. Start it by hand from the Actions tab. |",
              "| `.github/workflows/archive-year.yml` | Archives the past year each January. |", ""]
    (HERE / "README.md").write_text("\n".join(lines))
    print(json.dumps({m: {"open": n, "week": w, "archived": o} for m, n, w, o, _ in summary}))


if __name__ == "__main__":
    main()
