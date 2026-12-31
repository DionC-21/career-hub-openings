"""Filters new finds against what this repository already holds, then adds the ones that pass to company_programs.json.

    python3 add_programs.py finds.json            # says what would be added and why the rest is left out
    python3 add_programs.py finds.json --write    # adds them

finds.json is a list of rows shaped like the ones in company_programs.json, plus "sector": one of the fields in watchlist.json.
A find is left out when
  - its link or its company-and-name is already in company_programs.json or one of the hand-checked seed files;
  - it is not tied to this repository: its company is not in watchlist.json or data/companies.json and its sector is not a watchlist field;
  - its date or deadline has passed, or a field is missing or wrong.
Nothing here opens a link. check_programs.py does that on GitHub when company_programs.json changes.
"""
import datetime as dt
import json
import pathlib
import re
import sys

import programs
import years

HERE = pathlib.Path(__file__).parent
SEEDS = (("learning_seed.json", ("certificates",)), ("events_seed.json", ("conferences", "seminars")), ("research_seed.json", ("programs",)))
NEEDED = ("company", "type", "name", "url", "cost", "majors", "note", "sector")
key = lambda text: re.sub(r"[^a-z0-9]", "", str(text).lower())


def known():
    """Links and names already listed anywhere in the repository."""
    links, names = set(), set()
    for r in programs.read("company_programs.json").get("programs", []):
        links.add((programs.same(r["url"]), key(r["name"])))
        names.add(key(r["company"]) + key(r["name"]))
    for file, lists in SEEDS:
        data = programs.read(file)
        for r in (r for k in lists for r in data.get(k, [])):
            links.add((programs.same(r["url"]), ""))
            names.add(key(r.get("org", "")) + key(r["name"]))
            names.add(key(r["name"]))                    # a seed row may not name its company
    return links, names


def employers():
    """Every spelling of every employer in the watchlist and in the postings, and the watchlist's sectors."""
    fields = programs.read("watchlist.json").get("fields", {})
    names = {key(n) for group in fields.values() for entry in group for n in entry.split("|")}
    names |= {key(c[0]) for c in programs.read("data/companies.json").get("companies", [])}
    return names, set(fields)


def why_not(row, links, names, companies, sectors, today):
    """The reason a find is left out, or "" when it may go in."""
    missing = [k for k in NEEDED if not row.get(k)]
    if missing:
        return "missing " + ", ".join(missing)
    if row["type"] not in programs.TYPES or not set(row["majors"]) <= set(programs.NAMES):
        return "unknown type or major"
    if not row["url"].startswith("https://"):
        return "link is not https"
    for k in ("start", "end", "deadline"):
        try:
            if row.get(k) and dt.date.fromisoformat(row[k]).isoformat() < today and k != "start":
                return f"{k} has passed"
        except ValueError:
            return f"{k} is not a date"
    if row["type"] == "conference" and not row.get("start"):
        return "a conference needs a start date"
    link = programs.same(row["url"])
    if (link, key(row["name"])) in links or (link, "") in links or key(row["company"]) + key(row["name"]) in names or key(row["name"]) in names:
        return "already listed"
    parts = [key(p) for p in re.split(r"\s*(?:,|\band\b|\bwith\b|\(|\)|/)\s*", row["company"]) if p.strip()]
    if not (set(parts) | {key(row["company"])}) & companies and row["sector"] not in sectors:
        return "not tied to an employer or sector in this repository"
    return ""


def main():
    finds = json.loads(pathlib.Path(sys.argv[1]).read_text())
    write = "--write" in sys.argv
    today = years.today().isoformat()
    links, names = known()
    companies, sectors = employers()
    data = programs.read("company_programs.json")
    added = 0
    for row in finds:
        reason = why_not(row, links, names, companies, sectors, today)
        print(f"{'left out: ' + reason if reason else 'add':52} {row.get('type', '?'):11} {row.get('company', '?')}: {row.get('name', '?')}")
        if reason:
            continue
        row = {**row, "free": bool(row.get("free", str(row["cost"]).lower().startswith("free"))), "checked": row.get("checked", today),
               "checked_how": row.get("checked_how", "listed")}
        links.add((programs.same(row["url"]), key(row["name"])))
        names.add(key(row["company"]) + key(row["name"]))
        data["programs"].append(row)
        added += 1
    if write and added:
        (HERE / "company_programs.json").write_text(json.dumps(data, indent=1, ensure_ascii=False))
    print(f"{added} of {len(finds)} {'added' if write else 'would be added'}")


if __name__ == "__main__":
    main()
