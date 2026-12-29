"""Compares the files just built with the last commit, so a broken source cannot empty the hub.

Openings: stops the run (exit 1) when a major was not scanned or the scan found less than half of last time's postings.
          It compares "scanned" (everything read, 180 days), not what is on show, because the January clear-out rightly halves that.
Learning, events and research: puts the last commit's files back when a file came out empty or lost more than half its rows.
"""
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).parent


def committed(path):
    r = subprocess.run(["git", "-C", str(HERE), "show", f"HEAD:{path}"], capture_output=True, text=True)
    try:
        return json.loads(r.stdout) if r.returncode == 0 else {}
    except ValueError:
        return {}


def openings_problems(new, old):
    out = []
    if not new.get("scanned"):
        return ["nothing was scanned"]
    for major, n in new["scanned"].items():
        if not n:
            out.append(f"{major}: nothing scanned")
    for major, n in old.get("scanned", {}).items():
        if new.get("scanned", {}).get(major, 0) < n / 2:
            out.append(f"{major}: scanned {new.get('scanned', {}).get(major, 0):,}, last time {n:,}")
    return sorted(out)


def shrunk(new, old, keys):
    """The keys whose list lost more than half its rows. Short lists are left alone: a few events ending is normal."""
    size = lambda d, k: len(d[k]) if isinstance(d.get(k), list) else 0          # index.json holds counts, not lists
    return [k for k in keys if size(old, k) >= 20 and size(new, k) < size(old, k) / 2]


def main():
    index = HERE / "data" / "index.json"
    problems = openings_problems(json.loads(index.read_text()) if index.exists() else {}, committed("data/index.json"))
    for folder, keys in (("learning", ("certificates", "courses")), ("events", ("conferences", "hackathons")), ("research", ())):
        bad = []
        listed = subprocess.run(["git", "-C", str(HERE), "ls-files", f"data/{folder}"], capture_output=True, text=True).stdout.split()
        for path in listed:
            f = HERE / path
            try:
                new = json.loads(f.read_text())
            except (OSError, ValueError):
                bad.append(f"{path} is missing or broken")
                continue
            bad += [f"{path}: {k} lost more than half" for k in shrunk(new, committed(path), keys)]
        if bad:
            print(f"::warning::{folder} kept from the last refresh. " + "; ".join(bad[:5]))
            subprocess.run(["git", "-C", str(HERE), "checkout", "HEAD", "--", folder, f"data/{folder}"], check=True)
    if problems:
        sys.exit("::error::Openings not saved. " + "; ".join(problems))
    print("files look right")


if __name__ == "__main__":
    main()
