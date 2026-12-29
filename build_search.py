"""Writes the company search index the career hub uses, so every company in this list can be found from the hub.

data/companies.json : every company with a posting in the last OPEN_DAYS days: [name, postings, majors].
data/co/<x>.json    : the newest postings for each company, in one file per first letter (0 for anything else).
The hub searches the first file, then reads only the letter files it needs.
Row keys: t title, l location, u link, p posted, h and ha time (see build_feed.py), k kind, m hub majors, x career paths.
"""
import json
import pathlib
import shutil

import company_pages
import years
from build_feed import AI, HUB, PAGE, ai_company, hubs_for, kind_for, mislabeled, page_row, paths_for, time_keys

HERE = pathlib.Path(__file__).parent
OPEN_DAYS = 90
# Newest postings kept for each company, by kind, so a search for internships is not crowded out by entry-level jobs.
PER_KIND = {"Internship": 10, "New grad": 6, "Research": 4}


def shard(name):
    ch = name.strip()[:1].lower()
    return ch if "a" <= ch <= "z" else "0"


def main():
    today = years.today()
    since = years.since(today, OPEN_DAYS)
    by_co = {}
    for src in HUB:
        f = HERE / "out" / f"{src}_listings.json"
        if not f.exists():
            continue
        rows = json.loads(f.read_text())
        rows = rows.get("listings", rows) if isinstance(rows, dict) else rows
        for r in rows:
            if r.get("active") is False or not str(r.get("url", "")).startswith("https://") or (r.get("posted") or "") < since:
                continue
            if years.season_over(r["title"], today):
                continue
            name = str(r.get("company") or "").strip()[:80]
            if not name:
                continue
            kind = kind_for(r)
            ai = ai_company(name)
            name = ai["name"] if ai else name
            hubs = [h for h in hubs_for(src, r["title"]) if not mislabeled(ai, h, r["title"])]
            if not hubs:
                continue
            co = by_co.setdefault(name.lower(), {"name": name, "rows": {}})
            item = co["rows"].setdefault(r["url"], {"t": r["title"][:120], "l": (r.get("location") or "")[:80], "u": r["url"],
                                                    "p": r["posted"], "k": kind, "m": [], "x": [], **time_keys(r)})
            for hub in hubs:
                if hub not in item["m"]:
                    item["m"].append(hub)
            for p in paths_for(src, str(r.get("subfield", "")).lower(), kind, r["title"], name):
                if p not in item["x"] and len(item["x"]) < 4:
                    item["x"].append(p)
    for c in AI["companies"]:               # every AI company can be found, even with nothing open
        r = page_row(c, today.isoformat())
        co = by_co.setdefault(c["name"].lower(), {"name": c["name"], "rows": {}})
        co["rows"][r["u"]] = {**{k: r[k] for k in "tlupkxn"}, "m": c["majors"]}
    out = HERE / "data"
    shutil.rmtree(out / "co", ignore_errors=True)
    (out / "co").mkdir(parents=True, exist_ok=True)
    names, shards = [], {}
    for co in by_co.values():
        rows = sorted(co["rows"].values(), key=lambda r: (r["p"], r.get("h", "")), reverse=True)
        majors = sorted({m for r in rows for m in r["m"]})
        names.append([co["name"], sum(r["k"] != PAGE for r in rows), majors])
        kept, used = [], {}
        for r in rows:
            group = "Internship" if r["k"] == "Co-op" else r["k"]
            if used.get(group, 0) < PER_KIND.get(group, 4):
                kept.append(r)
                used[group] = used.get(group, 0) + 1
        shards.setdefault(shard(co["name"]), {})[co["name"]] = kept
    names.sort(key=lambda n: (-n[1], n[0].lower()))
    (out / "companies.json").write_text(json.dumps({"updated": today.isoformat(), "companies": names}, ensure_ascii=False, separators=(",", ":")))
    for key, group in shards.items():
        (out / "co" / f"{key}.json").write_text(json.dumps(group, ensure_ascii=False, separators=(",", ":")))
    print(json.dumps({"companies": len(names), "files": len(shards)}))


if __name__ == "__main__":
    main()
    company_pages.main()        # this file rewrites the index, so the careers pages go back in every time
