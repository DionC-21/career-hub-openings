"""Writes the summer research pages from research_seed.json, plus company programs and scholarships from company_programs.json.

research/README.md, research/<major>.md, data/research/<major>.json, data/research/index.json.
A program leaves the pages the day after its deadline. Programs with no deadline shown stay, listed last.
"""
import datetime as dt
import json
import pathlib
import shutil

import years
import programs
from events import NAMES, cell, short

HERE = pathlib.Path(__file__).parent


def open_programs(programs, today):
    rows = [p for p in programs if not p["deadline"] or p["deadline"] >= today]
    return sorted(rows, key=lambda p: (p["deadline"] or "9999", p["name"]))


def main():
    today = years.today().isoformat()
    seed = json.loads((HERE / "research_seed.json").read_text())
    rows = open_programs(seed["programs"], today)
    extra = open_programs(list(programs.research_rows(today)), today)      # run by companies, labs and agencies
    root, data = HERE / "research", HERE / "data" / "research"
    for folder in (root, data):
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
    index = ["# Summer research for undergraduates", "", "[Openings by major](../README.md)", "",
             f"{len(rows)} summer programs still open. Each one was read on the program's own page on {short(seed['checked'])}. "
             "Many NSF-funded programs take only US citizens and permanent residents, so check before you apply.", "",
             f"Each major's page also lists {len(extra)} company programs, fellowships and scholarships. "
             "[All of them in one table](companies.md).", "",
             "| Major | Research programs | Company programs and scholarships | Next research deadline |", "| --- | --- | --- | --- |"]
    counts = {}
    for m in sorted(NAMES, key=lambda k: NAMES[k]):
        mine = [p for p in rows if p["majors"] == ["all"] or m in p["majors"]]
        counts[m] = len(mine)
        page = [f"# {NAMES[m]}: summer research", "", f"[All majors](README.md) · [Openings](../majors/{m}/README.md)", "",
                f"{len(mine)} programs, soonest deadline first.", "",
                "| Program | Apply by | Dates | Pay | Where | Note |", "| --- | --- | --- | --- | --- | --- |"]
        page += [f"| [{cell(p['name'])}]({p['url']}) | {short(p['deadline']) or 'See page'} | {cell(p['dates'])} | {cell(p['pay'])} | "
                 f"{cell(p['where'])} | {cell(p['note'])} |" for p in mine]
        for kind, title in (("cohort", "Cohorts and fellowships"), ("program", "Company programs and lab internships"),
                            ("scholarship", "Scholarships from companies and agencies")):
            part = [p for p in extra if m in p["majors"] and
                    (p["kind"] == "program" and bool(p.get("cohort")) == (kind == "cohort") if kind != "scholarship" else p["kind"] == kind)]
            if part:
                page += ["", f"## {title}", "", *([programs.COHORTS, ""] if kind == "cohort" else []), "| Name | From | Apply by | Pay or award | Note |", "| --- | --- | --- | --- | --- |"]
                page += [f"| [{cell(p['name'])}]({p['url']}) | {cell(p['org'])} | {short(p['deadline']) or 'See page'} | {cell(p['pay'])} | {cell(p['note'])} |"
                         for p in part]
            mine = mine + part
        company = len(mine) - counts[m]
        (root / f"{m}.md").write_text("\n".join(page) + "\n")
        (data / f"{m}.json").write_text(json.dumps({"updated": today, "major": NAMES[m], "programs": mine}, ensure_ascii=False, separators=(",", ":")))
        first = f"{cell(mine[0]['name'])}, {short(mine[0]['deadline']) or 'see page'}" if counts[m] else ""
        index.append(f"| [{NAMES[m]}]({m}.md) | {counts[m]} | {company} | {first} |")
    index += ["", "More programs: [Pathways to Science](https://www.pathwaystoscience.org/programs.aspx) searches summer research across the country.", ""]
    (root / "README.md").write_text("\n".join(index))
    (root / "companies.md").write_text(programs.page((("cohort", "Cohorts and fellowships"), ("program", "Programs and lab internships"), ("scholarship", "Scholarships")),
        "Company programs and scholarships", "Cohorts, early-career programs, fellowships, lab internships and scholarships run or paid for by employers and nonprofits. "
        "Each leaves the day after its deadline.", today))
    (data / "index.json").write_text(json.dumps({"updated": today, "checked": seed["checked"], "programs": len(rows), "majors": counts}, indent=1))
    print(json.dumps(counts))


if __name__ == "__main__":
    main()
