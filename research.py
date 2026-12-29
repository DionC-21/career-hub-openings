"""Writes the summer research pages from research_seed.json.

research/README.md, research/<major>.md, data/research/<major>.json, data/research/index.json.
A program leaves the pages the day after its deadline. Programs with no deadline shown stay, listed last.
"""
import datetime as dt
import json
import pathlib
import shutil

import years
from events import NAMES, cell, short

HERE = pathlib.Path(__file__).parent


def open_programs(programs, today):
    rows = [p for p in programs if not p["deadline"] or p["deadline"] >= today]
    return sorted(rows, key=lambda p: (p["deadline"] or "9999", p["name"]))


def main():
    today = years.today().isoformat()
    seed = json.loads((HERE / "research_seed.json").read_text())
    rows = open_programs(seed["programs"], today)
    root, data = HERE / "research", HERE / "data" / "research"
    for folder in (root, data):
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
    index = ["# Summer research for undergraduates", "", "[Openings by major](../README.md)", "",
             f"{len(rows)} summer programs still open. Each one was read on the program's own page on {short(seed['checked'])}. "
             "Many NSF-funded programs take only US citizens and permanent residents, so check before you apply.", "",
             "| Major | Programs | Next deadline |", "| --- | --- | --- |"]
    counts = {}
    for m in sorted(NAMES, key=lambda k: NAMES[k]):
        mine = [p for p in rows if p["majors"] == ["all"] or m in p["majors"]]
        counts[m] = len(mine)
        page = [f"# {NAMES[m]}: summer research", "", f"[All majors](README.md) · [Openings](../majors/{m}/README.md)", "",
                f"{len(mine)} programs, soonest deadline first.", "",
                "| Program | Apply by | Dates | Pay | Where | Note |", "| --- | --- | --- | --- | --- | --- |"]
        page += [f"| [{cell(p['name'])}]({p['url']}) | {short(p['deadline']) or 'See page'} | {cell(p['dates'])} | {cell(p['pay'])} | "
                 f"{cell(p['where'])} | {cell(p['note'])} |" for p in mine]
        (root / f"{m}.md").write_text("\n".join(page) + "\n")
        (data / f"{m}.json").write_text(json.dumps({"updated": today, "major": NAMES[m], "programs": mine}, ensure_ascii=False, separators=(",", ":")))
        first = f"{cell(mine[0]['name'])}, {short(mine[0]['deadline']) or 'see page'}" if mine else ""
        index.append(f"| [{NAMES[m]}]({m}.md) | {len(mine)} | {first} |")
    index += ["", "More programs: [Pathways to Science](https://www.pathwaystoscience.org/programs.aspx) searches summer research across the country.", ""]
    (root / "README.md").write_text("\n".join(index))
    (data / "index.json").write_text(json.dumps({"updated": today, "checked": seed["checked"], "programs": len(rows), "majors": counts}, indent=1))
    print(json.dumps(counts))


if __name__ == "__main__":
    main()
