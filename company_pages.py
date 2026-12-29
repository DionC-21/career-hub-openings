"""Adds a careers-page card for every employer in company_pages.json to the company search index.

Run after build_search.py. It edits data/companies.json and data/co/<letter>.json in place, so it also works
on its own when the scraper has not run. Running it twice changes nothing.
"""
import datetime as dt
import json
import pathlib
import re

import years

HERE = pathlib.Path(__file__).parent
PAGE = "Careers page"


def shard(name):
    ch = name.strip()[:1].lower()
    return ch if "a" <= ch <= "z" else "0"


def card(c, today):
    return {"t": f"{c['name']} careers", "l": "", "u": c["careers"], "p": today, "k": PAGE, "m": c["majors"], "x": [], "n": c["note"]}


def add(index, shards, companies, today):
    """index: rows of data/companies.json. shards: {letter: {company: rows}}. Both are changed in place."""
    known = {row[0].lower(): row for row in index}
    for c in companies:
        row = next((known[n.lower()] for n in [c["name"], *c["also"]] if n.lower() in known), None)
        if row is None:
            row = [c["name"], 0, []]
            index.append(row)
            known[c["name"].lower()] = row
        row[2] = sorted(set(row[2]) | set(c["majors"]))
        jobs = shards.setdefault(shard(row[0]), {}).setdefault(row[0], [])
        jobs[:] = [card(c, today)] + [j for j in jobs if j["k"] != PAGE]
    index.sort(key=lambda n: (-n[1], n[0].lower()))


def main():
    today = years.today().isoformat()
    companies = json.loads((HERE / "company_pages.json").read_text())["companies"]
    f = HERE / "data" / "companies.json"
    data = json.loads(f.read_text())
    folder = HERE / "data" / "co"
    shards = {p.stem: json.loads(p.read_text()) for p in folder.glob("*.json")}
    add(data["companies"], shards, companies, today)
    dump = lambda d: json.dumps(d, ensure_ascii=False, separators=(",", ":"))
    f.write_text(dump(data))
    for key in {shard(n) for c in companies for n in [c["name"], *c["also"]]}:
        if key in shards:
            (folder / f"{key}.json").write_text(dump(shards[key]))
    print(f"{len(companies)} careers pages added")


if __name__ == "__main__":
    main()
