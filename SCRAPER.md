# internship-scraper

Collects internships, entry-level jobs and research openings
from public feeds, filters by job title, removes duplicates, writes CSV and JSON.
Python 3.9+, standard library only (needs `git` on the PATH).

    python3 test_filter.py                               # filter checks
    python3 scraper.py --major civil --since 2026-09-26      # GitHub sources (first run clones ~125 MB)
    python3 scraper.py --major chemical --since 2026-09-26
    python3 scraper.py --since 2026-09-26 --live   # + company boards in sources.json + USAJOBS

    python3 scraper.py --major all --since 2026-09-26                # all ten majors in one pass (~100 s)
    python3 scraper.py --major mechanical,electrical --since 2026-09-26

Majors: civil, chemical, biomedical, mechanical, electrical, aerospace, computer
(computer engineering), compsci, environmental, industrial. Filters for the first
two live in `scraper.py`, the other eight in `majors.py`.

Output lands in `out/<major>_listings.csv` and `.json`. With a single major,
`out/<major>_rejected.json` holds everything the filter dropped, for auditing.

A posting can appear under more than one major (a manufacturing engineer shows up
in mechanical and industrial; water roles in civil and environmental). That is intended.

USAJOBS needs a free key from developer.usajobs.gov:
`export USAJOBS_KEY=... USAJOBS_EMAIL=you@example.com`

To run it daily for free, put it in a GitHub Actions workflow on a cron schedule
and commit `out/` back to the repo.

Tested: the two GitHub sources (Simplify, Jobright), on 2026-12-26.
Not yet run against live servers: greenhouse, ashby, lever, smartrecruiters, workday, usajobs.

Chemical results carry a `confidence` column. `high` means the title names a
chemical field or the employer is in a process industry. `check` means a bare
"Process Engineer" title at an employer the script does not recognise; about
half of those are chemical roles.

`check` in the other majors:
- biomedical, aerospace: a general engineering title (mechanical, test, quality...)
  at a med-device or aerospace employer. The title does not name the field.
- computer, compsci: kept only because Simplify filed it under Hardware or Software.

## Posting times

Rows carry `at` (UTC, to the minute) when a time is known. `at_approx` means the list shows only the day, so the time is
when the row first appeared in the list's hourly update, and only if that was on the same Eastern day.
Simplify stamps many rows with midnight UTC; those keep only the day.

In the hub files the same values are `h` (the time, UTC) and `ha` (1 when it is the hour it reached the list).
`p` is still the day, in Eastern time when the time is known, so a page that reads only `p` keeps working.
