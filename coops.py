"""Writes the co-ops and cohorts pages. build_pages.py calls it, because it needs the same open postings.

majors/co-ops-and-cohorts/README.md      what each one is, the cohorts, and how many co-ops each major has
majors/co-ops-and-cohorts/<major>.md     that major's co-ops
data/coops/<major>.json                  {updated, major, coops: [...], cohorts: [...]}
data/coops/index.json                    {updated, explain, before, majors: {major: {coops, cohorts}}}

A co-op is an open posting whose title says so. A cohort is a company_programs.json row with cohort: true.
Co-op keys: title, company, location, url, posted, at (time it came out, UTC, when known), at_approx, subfield, term, intern (true when the
title offers an internship or a co-op). Cohort keys: see programs.research_rows.
"""
import json
import pathlib
import re
import shutil

import programs

HERE = pathlib.Path(__file__).parent
CO_OP = re.compile(r"\bco-?ops?\b|\bco op\b|\bcooperative education\b", re.I)
INTERN = re.compile(r"\bintern(ship)?s?\b", re.I)
SEASON = r"(?:spring|summer|fall|winter)"
FOLDER = "co-ops-and-cohorts"
EXPLAIN = ("A co-op is a paid, full-time job in your field that usually lasts four to eight months, so it takes the place of a fall or spring "
           "semester. An internship usually fits inside one summer. A cohort is a group that starts and finishes together, such as a paid fellowship.")
BEFORE = ("A co-op or a full-time cohort can change your graduation date, housing and financial aid. Before you accept, ask your academic advisor, "
          "the career center and the financial aid office three things: do I stay enrolled, what happens to my grants, waivers and scholarships, and "
          "which classes will I need to move.")
FSU = ("FSU lists a zero-hour cooperative education course and charges one credit hour for it when it is your only class that term "
       "([FSU registrar](https://registrar.fsu.edu/summerfall-2026-general-financial-information)). Being registered does not by itself keep your aid, so ask first.")


def is_coop(title):
    return bool(CO_OP.search(title or ""))


def term(title):
    """'Spring/Summer 2027' or '2027' when the title says so, otherwise ''."""
    title = title or ""
    year = re.search(r"\b20[2-3]\d\b", title)
    seasons = re.search(rf"\b{SEASON}\b(?:\s*(?:/|&|-|–|and|or|to)\s*{SEASON}\b)*", title, re.I)
    parts = [re.sub(r"\s*(?:/|&|-|–|\band\b|\bor\b|\bto\b)\s*", "/", seasons[0], flags=re.I).title()] if seasons else []
    return " ".join(parts + ([year[0]] if year else []))


def row(r):
    return {"title": r["title"], "company": r["company"], "location": r.get("location") or "", "url": r["url"], "posted": r["posted"],
            **({"at": r["at"]} if r.get("at") else {}), **({"at_approx": True} if r.get("at") and r.get("at_approx") else {}),
            "subfield": r.get("subfield") or "", "term": term(r["title"]), **({"intern": True} if INTERN.search(r["title"]) else {})}


def unique(rows):
    """One row per link, newest first."""
    seen, out = set(), []
    for r in sorted(rows, key=lambda r: (r["posted"], r.get("at", ""), r["company"]), reverse=True):
        if r["url"] not in seen:
            seen.add(r["url"])
            out.append(r)
    return out


def write(open_rows, names, today, cell, posted_text):
    """open_rows: major -> the postings on show for it."""
    day = today.isoformat()
    folder, data = HERE / "majors" / FOLDER, HERE / "data" / "coops"
    for f in (folder, data):
        shutil.rmtree(f, ignore_errors=True)
        f.mkdir(parents=True)
    cohorts = sorted((r for r in programs.research_rows(day) if r.get("cohort")), key=lambda r: (r["deadline"] or "9999", r["name"]))
    counts, every = {}, set()
    for m in sorted(names, key=lambda k: names[k]):
        rows = unique([row(r) for r in open_rows.get(m, []) if is_coop(r["title"])])
        mine = [c for c in cohorts if m in c["majors"]]
        every |= {r["url"] for r in rows}
        counts[m] = {"coops": len(rows), "cohorts": len(mine)}
        (data / f"{m}.json").write_text(json.dumps({"updated": day, "major": m, "coops": rows, "cohorts": mine}, ensure_ascii=False, indent=1))
        lines = [f"# {names[m]}: co-ops", "", f"[Co-ops and cohorts](README.md) · [{names[m]}](../{m}/README.md)", "",
                 f"{len(rows)} open co-ops, newest first. Updated {day}.", "", f"> **Before you accept:** {BEFORE}", "",
                 "| Company | Role | Term | Location | Posted (Eastern) | Link |", "| --- | --- | --- | --- | --- | --- |"]
        lines += [f"| **{cell(r['company'])}** | {cell(r['title'])} | {r['term']} | {cell(r['location']).replace(', United States', '')} | "
                  f"{posted_text(r)} | [Apply]({r['url']}) |" for r in rows]
        (folder / f"{m}.md").write_text("\n".join(lines) + "\n")
    lines = ["# Co-ops and cohorts", "", "[All majors](../../README.md)", "", EXPLAIN, "", f"> **Before you accept:** {BEFORE}", "", FSU, "",
             "## Co-ops by major", "", f"{len(every)} open co-ops. Updated {day}. One posting can sit under more than one major.", "",
             "| Major | Open co-ops |", "| --- | --- |"]
    lines += [f"| [{names[m]}]({m}.md) | {counts[m]['coops']} |" for m in counts]
    lines += ["", "## Cohorts and fellowships", "", "Soonest deadline first. Rows with no date are closed for now or read applications as they arrive.", "",
              "| Name | From | Apply by | Pay | Majors | Note |", "| --- | --- | --- | --- | --- | --- |"]
    lines += [f"| [{cell(c['name'])}]({c['url']}) | {cell(c['org'])} | {c['deadline'] or 'See page'} | {cell(c['pay'])} | "
              f"{'All' if len(c['majors']) == len(names) else ', '.join(names[k].replace(' engineering', '') for k in c['majors'])} | {cell(c['note'])} |" for c in cohorts]
    (folder / "README.md").write_text("\n".join(lines) + "\n")
    (data / "index.json").write_text(json.dumps({"updated": day, "explain": EXPLAIN, "before": BEFORE, "coops": len(every),
                                                 "cohorts": len(cohorts), "majors": counts}, indent=1))
    return {"coops": len(every), "cohorts": len(cohorts)}
