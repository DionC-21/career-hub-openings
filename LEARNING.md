# Certificates and courses

`learning.py` builds the pages under `learning/` and the files under `data/learning/`.
Python 3.9+, standard library only (needs `git` on the PATH).

    python3 test_learning.py     # checks
    python3 learning.py          # clone the lists (about 30 MB), write everything
    python3 learning.py --offline

## Two kinds of rows

**Certificates** come from `learning_seed.json`. Each one was looked up by hand:
name, what a student pays, a link, and one note. Nothing scrapes these, because
prices and student discounts are not published in any list. To add or fix one,
edit the file. `majors` is a list of major keys, or `["all"]` for every major.
`free` puts it at the top of the table; `best_paid` marks the one paid certificate
employers ask for most. Change `checked` to the date you last went through them.

**Courses** come from the public GitHub lists in `learning_sources.json`. The script
clones each list, reads its markdown, and turns every course link into a row.
Fields for a list:

| Field | Meaning |
| --- | --- |
| `repo` | owner/name on GitHub |
| `majors` | majors its courses go to |
| `files` | markdown files to read (default `README.md`) |
| `sections` | read only under headings that match |
| `skip_sections` | extra headings to skip |
| `route` | a heading that matches sends its courses to these majors instead |
| `require_course_like` | keep a link only if it points at a course site or says course or lecture |
| `kind` | `certificate` when every course in the list gives a free certificate |
| `label` | topic name to use when the heading is only "Courses" or "Other" |

## What a hub page can read

`data/learning/<major>.json` holds `certificates` and `courses` for one major.
`data/learning/index.json` holds the counts, the date and how many rows each list gave.
Major keys are the scraper's ten (`compsci` and `computer` are separate, `aerospace` is its own).

## Limits

- `learning.py` does not open the course links. `check_links.py` does: it opens every certificate, course,
  hackathon and conference link, saves the dead ones in `dead_links.json` and removes them from `data/`.
  Run it after `learning.py` and `events.py`. `python3 check_links.py --apply-only` removes the saved
  dead links again without opening anything. The pages under `learning/` and `events/` still list them.
- Civil, environmental and industrial have few courses: no public list for them
  exists on GitHub yet. Add one to `learning_sources.json` when you find it.
- "Free to audit" on Coursera and edX means the videos are free and the certificate is paid.
- If a list changes its layout the count for it drops. Check `lists` in `index.json`.

Rows added from December 27, 2026 on carry their own `checked` date: the linked page was read that day.
