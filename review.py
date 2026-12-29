"""Writes REVIEW.md: the hand-checked entries a person should look at. Nothing here stops a refresh.

Openings, courses, hackathons and most conferences come from public lists and refresh by themselves. Prices, company programs,
society conferences and summer research were read by hand; past ones and dead links leave by themselves, but new ones have to be added.
"""
import datetime as dt
import json
import pathlib

import years

HERE = pathlib.Path(__file__).parent
STALE_DAYS = 180
FILES = [("learning_seed.json", ["certificates"]), ("events_seed.json", ["conferences", "seminars"]),
         ("company_programs.json", ["programs"]), ("research_seed.json", ["programs"])]


def look(rows, checked, day):
    """(ended, old): rows whose date has passed, and rows last checked more than STALE_DAYS ago."""
    now, limit = day.isoformat(), (day - dt.timedelta(days=STALE_DAYS)).isoformat()
    ended = [r for r in rows if (r.get("end") or r.get("start") or r.get("deadline") or "9999") < now]
    gone = {id(r) for r in ended}
    return ended, [r for r in rows if id(r) not in gone and (r.get("checked") or checked or "9999") < limit]


def main():
    day = years.today()
    lines = ["# Entries to check by hand", "", f"Written {day.isoformat()} by `review.py`. Everything else refreshes by itself.", ""]
    total = 0
    for name, keys in FILES:
        data = json.loads((HERE / name).read_text())
        rows = [r for k in keys for r in data.get(k, [])]
        ended, old = look(rows, data.get("checked", ""), day)
        total += len(ended) + len(old)
        lines += [f"## `{name}`", "", f"{len(rows)} entries, {len(ended)} ended, {len(old)} not checked in {STALE_DAYS} days.", ""]
        for title, part in (("Ended: put in the next date or take it out", ended), ("Check that the price and link still hold", old)):
            if part:
                lines += [f"**{title}**", ""] + [f"- [{r['name']}]({r['url']})" if r.get("url") else f"- {r['name']}" for r in part] + [""]
    (HERE / "REVIEW.md").write_text("\n".join(lines))
    print(f"{total} entries to check by hand")


if __name__ == "__main__":
    main()
