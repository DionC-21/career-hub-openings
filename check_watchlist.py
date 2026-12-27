"""Lists the well-known employers that have no posting in this repository, so they can be added by hand.

Reads watchlist.json (employers by field) and data/companies.json (every company with an open posting).
Writes MISSING.md. A company is missing when no listed company name contains its name as a whole word.
To bring one in, add its job board to sources.json (see SCRAPER.md); the daily run reads those boards.

    python3 check_watchlist.py
"""
import datetime as dt
import json
import pathlib
import re

HERE = pathlib.Path(__file__).parent


def missing(names, listed):
    out = []
    for name in names:
        spellings = "|".join(re.escape(n) for n in name.split("|"))
        rx = re.compile(r"(?<![A-Za-z0-9])(" + spellings + r")(?![A-Za-z0-9])", re.I)
        if not any(rx.search(c) for c in listed):
            out.append(name.split("|")[0])
    return out


def main():
    fields = json.loads((HERE / "watchlist.json").read_text())["fields"]
    listed = [c[0] for c in json.loads((HERE / "data" / "companies.json").read_text())["companies"]]
    boards = {c["name"].lower() for c in json.loads((HERE / "sources.json").read_text())["companies"]}
    lines = ["# Employers with no posting here", "",
             f"Checked {dt.date.today().isoformat()} against {len(listed):,} companies with an open posting.",
             "A name here means the public lists carried nothing for it in the last 90 days: it may not be hiring students right now, "
             "or the lists may not cover it. Names marked (board added) are read from the company's own job board in `sources.json`; "
             "they stay here until that board has a role that fits.", ""]
    total = 0
    for field, names in fields.items():
        gone = missing(names, listed)
        total += len(gone)
        shown = [f"{n} (board added)" if n.lower() in boards else n for n in gone]
        lines += [f"## {field}", "", f"{len(gone)} of {len(names)} missing: " + (", ".join(shown) if shown else "none") + ".", ""]
    (HERE / "MISSING.md").write_text("\n".join(lines))
    print(f"{total} watchlist employers have no posting; see MISSING.md")


if __name__ == "__main__":
    main()
