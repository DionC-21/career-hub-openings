#!/usr/bin/env python3
"""Find dead links in the certificates, courses, hackathons and conferences, and take them out.

    python3 check_links.py              # open every link, save the dead ones, remove them from data/
    python3 check_links.py --apply-only # no network: remove the links already listed in dead_links.json

Python 3.9+, standard library only. Opening about 2,200 links takes a few minutes.

A link counts as dead only when the site says the page is gone (404 or 410), or the site's
address no longer exists. A site that blocks scripts (403, 429), is slow or has a server
error is left alone, because the page usually still opens in a browser.

learning.py and events.py write the data files again on every run, so run this after them
(the daily workflow does). dead_links.json is the saved list; delete a line from it to bring
a link back.
"""
import argparse
import concurrent.futures
import datetime
import glob
import json
import os
import socket
import sys
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DEAD_FILE = os.path.join(HERE, "dead_links.json")
LISTS = ("certificates", "courses", "conferences", "seminars", "hackathons", "programs", "competitions")
AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
         "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
GONE = (404, 410)


def data_files():
    files = glob.glob(os.path.join(HERE, "data", "learning", "*.json"))
    files += glob.glob(os.path.join(HERE, "data", "events", "*.json"))
    files += glob.glob(os.path.join(HERE, "data", "research", "*.json"))
    return sorted(f for f in files if not f.endswith("index.json"))


def all_links():
    links = set()
    for path in data_files():
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        for key in LISTS:
            for row in data.get(key, []):
                url = str(row.get("url", ""))
                if url.startswith("http"):
                    links.add(url)
    return sorted(links)


def lookup_address(url):
    """A deleted YouTube video still answers 200 on its own page, so ask YouTube's lookup instead."""
    parts = urllib.parse.urlsplit(url)
    host = parts.netloc.lower().replace("www.", "")
    video = host == "youtu.be" or (host == "youtube.com" and parts.path in ("/watch", "/playlist"))
    if video:
        return "https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(url, safe="")
    return url


def status_of(url, timeout=15):
    """Returns (dead, reason). dead is True only when the page is certainly gone."""
    request = urllib.request.Request(lookup_address(url), headers={"User-Agent": AGENT, "Accept": "text/html,*/*"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as answer:
            return False, str(answer.status)
    except urllib.error.HTTPError as err:
        return err.code in GONE, str(err.code)
    except urllib.error.URLError as err:
        reason = err.reason
        # The address itself does not exist any more.
        if isinstance(reason, socket.gaierror):
            return True, "no such site"
        return False, "could not connect: " + str(reason)[:60]
    except Exception as err:  # timeouts, odd redirects, bad certificates
        return False, "could not check: " + str(err)[:60]


def load_dead():
    if not os.path.exists(DEAD_FILE):
        return {}
    with open(DEAD_FILE, encoding="utf-8") as fh:
        return json.load(fh).get("links", {})


def save_dead(dead):
    with open(DEAD_FILE, "w", encoding="utf-8") as fh:
        json.dump({"checked": datetime.date.today().isoformat(), "links": dict(sorted(dead.items()))}, fh, indent=1)
        fh.write("\n")


def apply(dead):
    """Removes rows whose link is in the dead list from every data file. Returns how many rows went."""
    removed = 0
    for path in data_files():
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        changed = False
        for key in LISTS:
            rows = data.get(key)
            if not isinstance(rows, list):
                continue
            kept = [row for row in rows if str(row.get("url", "")) not in dead]
            if len(kept) != len(rows):
                removed += len(rows) - len(kept)
                data[key] = kept
                changed = True
        if changed:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, indent=1)
                fh.write("\n")
    return removed


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--apply-only", action="store_true", help="do not open any link; remove the saved dead ones")
    parser.add_argument("--workers", type=int, default=16)
    args = parser.parse_args()

    dead = load_dead()
    if not args.apply_only:
        links = all_links()
        print(f"Opening {len(links):,} links...")
        unsure = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
            for url, (gone, reason) in zip(links, pool.map(status_of, links)):
                if gone:
                    dead[url] = reason
                    print("  dead  ", reason, url)
                elif reason == "200":
                    dead.pop(url, None)  # it was dead before and opens again, so it comes back
                else:
                    unsure += 1
        save_dead(dead)
        print(f"{len(dead):,} dead links saved in dead_links.json. {unsure:,} could not be checked and were kept.")
    removed = apply(dead)
    print(f"Removed {removed:,} rows from the data files.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
