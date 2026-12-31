# Hackathons and conferences

`events.py` builds the pages under `events/` and the files under `data/events/`.
Python 3.9+, standard library only (needs `git` on the PATH).

    python3 test_events.py     # checks
    python3 events.py          # clone the lists, write everything
    python3 events.py --offline

## What goes where

**Hackathons** are for computer science and computer engineering only. They come from two
public lists that already gather MLH, Devpost and organizer sites: `Hack-HQ/hackhq` and
`gkarpe2204/student-opportunities`. The same event in both is kept once. Events for high
school students only are dropped. `events/hackathons.md` shows the United States, Canada
and online; other countries stay in `data/events/hackathons.json`.

**Top college hackathons** are the first table on that page. They are the rows of
`company_programs.json` with `"top": true`: checked by hand, with `travel` (help paying for
travel) and `note` (who can go, how to apply). Their details are laid over the automatic row
for the same event, so it is listed once. Those with no `start` have not posted dates yet:
add `start`, `end` and `deadline` when the organizer does.

**Conferences** are sorted by major, in three groups:

| Group | From | Majors |
| --- | --- | --- |
| Society and career | `events_seed.json`, checked by hand | all ten |
| Developer | `tech-conferences/conference-data` (confs.tech) | computer science, computer, a few for electrical and industrial |
| Research | `huggingface/ai-deadlines`, `sec-deadlines` | computer science, computer; robotics also electrical and mechanical |

Only the United States, Canada and online are kept. An event leaves the pages the day after it ends.

## Adding a society conference

Edit `events_seed.json`. Dates are `YYYY-MM-DD`. `majors` is a list of major keys or `["all"]`.
Use the organizer's own page for the date: listing sites are sometimes wrong
(SHPE 2027 is shown in the wrong city on several). Change `checked` when you go through them.

## What a hub page can read

`data/events/hackathons.json`, `data/events/<major>.json` and `data/events/index.json`.
Every row has `name`, `url`, `start`, `end`, `location` and `region`. Rows with `top: true` in
`hackathons.json` also have `travel` and `note`; a page can show those first.

## Limits

- Dates come from other people's lists and are not confirmed with each organizer.
- Engineering majors other than computer science have only the hand-checked society
  conferences. No public list of their conferences exists on GitHub.
- The two YAML lists are read with a small reader, not a YAML library. If their layout
  changes, the count for that list in `index.json` drops to zero.

## Seminars and summer research

`seminars` in `events_seed.json` holds free online talks. They repeat, so they have no end date; `when` is plain text,
so update it when you check them. Summer research programs live in `research_seed.json` and are written by `research.py`.
Only add a row after reading the program's own page, and set `checked` to that day.
