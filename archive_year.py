"""Writes the permanent archive of a past year: archive/<year>/<major>/<career type>.md.

    python3 archive_year.py --check          # says whether a past year still has to be archived
    python3 archive_year.py --out year_out   # writes it from the scraper's files in year_out/

It is needed twice each January: on the 1st for January to November, and on the 16th for the full year (see years.py).
archive/<year>/summary.json records how far the archive goes, so a run that fails is simply tried again the next day.
The refresh never touches these folders.
"""
import argparse
import datetime as dt
import json
import os
import pathlib
import shutil

import years
from build_pages import NAMES, slug, table, title_case

HERE = pathlib.Path(__file__).parent
FIRST_YEAR = 2026      # this repository has no openings from before
ROWS = 1500            # per page, so GitHub can still show it


def needed(day, root=HERE / "archive"):
    """(year, last date) still to be archived, or None."""
    last = years.archive_through(day)
    if last.year < FIRST_YEAR:
        return None
    f = root / str(last.year) / "summary.json"
    done = json.loads(f.read_text())["through"] if f.exists() else ""
    return None if done >= last.isoformat() else (last.year, last.isoformat())


def write(year, through, source, root=HERE / "archive"):
    base, counts = root / str(year), {}
    collected = {}
    for major in NAMES:
        f = source / f"{major}_listings.json"
        rows = json.loads(f.read_text()) if f.exists() else []
        collected[major] = [r for r in rows if f"{year}-01-01" <= (r.get("posted") or "") <= through and str(r.get("url", "")).startswith("https://")]
    empty = [m for m in NAMES if not collected[m]]
    if empty:                                            # never save half a year: summary.json would say it is finished
        raise SystemExit(f"nothing collected for {', '.join(empty)}; archive left as it was")
    shutil.rmtree(base, ignore_errors=True)
    for major, rows in collected.items():
        folder = base / major
        folder.mkdir(parents=True)
        groups = {}
        for r in rows:
            groups.setdefault(str(r.get("subfield") or "general").lower(), []).append(r)
        lines = [f"# {NAMES[major]}: {year} openings", "", f"[All of {year}](../README.md) · [Current openings](../../../majors/{major}/README.md)", "",
                 f"{len(rows):,} openings posted in {year}. Most have closed.", "", "| Career type | Openings | Pages |", "| --- | --- | --- |"]
        for sub in sorted(groups, key=lambda s: (-len(groups[s]), s)):
            items = sorted(groups[sub], key=lambda r: (r["posted"], r.get("at", ""), r["company"]), reverse=True)
            parts = [items[i:i + ROWS] for i in range(0, len(items), ROWS)]
            links = []
            for n, part in enumerate(parts, 1):
                name = f"{slug(sub)}{'' if n == 1 else f'-{n}'}.md"
                links.append(f"[{n}]({name})")
                (folder / name).write_text(f"# {NAMES[major]}: {title_case(sub)} ({year})\n\n[{NAMES[major]} in {year}](README.md)\n\n"
                                           f"Posted {part[-1]['posted']} to {part[0]['posted']}, page {n} of {len(parts)}. Most of these have closed.\n\n{table(part)}\n")
            lines.append(f"| {title_case(sub)} | {len(items):,} | {' '.join(links)} |")
        (folder / "README.md").write_text("\n".join(lines) + "\n")
        counts[major] = len(rows)
    last = dt.date.fromisoformat(through)
    index = [f"# Openings from {year}", "", "[Current openings](../../README.md)", "",
             f"Posted January 1 to {last:%B} {last.day}, {year}. Most have closed; use this to see who hires, for what and when.", "",
             "| Major | Openings |", "| --- | --- |"]
    index += [f"| [{NAMES[m]}]({m}/README.md) | {counts[m]:,} |" for m in sorted(counts, key=lambda k: NAMES[k])]
    (base / "README.md").write_text("\n".join(index) + "\n")
    (base / "summary.json").write_text(json.dumps({"year": year, "through": through, "openings": counts}, indent=1) + "\n")
    return counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--out", default="year_out", help="folder with the scraper's files, collected since January 1 of that year")
    a = ap.parse_args()
    job = needed(years.today())
    if a.check:
        print(f"{job[0]} has to be archived through {job[1]}" if job else "nothing to archive")
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
                fh.write(f"year={job[0] if job else ''}\n")
    elif job:
        print(json.dumps(write(*job, HERE / a.out)))
    else:
        print("nothing to archive")


if __name__ == "__main__":
    main()
