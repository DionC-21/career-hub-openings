# career-hub-openings

Daily list of engineering internships, entry-level jobs and research openings by major.
The Theta Tau Phi Delta career hub reads the files in `data/`.

## How it works

1. Every day at 9:17 UTC a GitHub Action runs `scraper.py` for all majors over the last 30 days.
2. `build_feed.py` turns the results into one small file per major in `data/` (at most 1,200 postings each,
   newest first, only postings whose title names the field).
3. The Action commits `data/` back to this repository. The hub reads `data/<Major>.json` when a brother opens it.

A posting leaves the list 30 days after it was posted.

## Files

| File | What it is |
| --- | --- |
| `scraper.py`, `majors.py` | Collect and filter postings from public lists on GitHub. See `SCRAPER.md`. |
| `build_feed.py` | Builds `data/` for the hub. Career path names here must match the hub's. |
| `data/index.json` | When the files were last built and how many postings each major has. |
| `.github/workflows/daily.yml` | The daily schedule. Run it by hand from the Actions tab with "Run workflow". |

## Sources

Public GitHub lists kept by SimplifyJobs and jobright-ai. LinkedIn, Indeed and Handshake are not used.
