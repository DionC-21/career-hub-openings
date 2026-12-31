"""Checks for events.py. Run: python3 test_events.py"""
import datetime as dt
import json
import pathlib

import events
import programs
from events import NAMES, field, month_span, name_key, region_of, span, yaml_items, SCHOOL_AGE

HERE = pathlib.Path(__file__).parent


def test_region():
    assert region_of("West Lafayette, IN") == "US" and region_of("Toronto, ON") == "Canada"
    assert region_of("San Jose, CA, USA") == "US" and region_of("Montreal, Canada") == "Canada"
    assert region_of("Seattle, WA", "U.S.A.") == "US" and region_of("Online") == "Online"
    assert region_of("Rajpura, India") == "Other" and region_of("Linköping, SE") == "Other"


def test_dates():
    assert span("2027-01-08", "2027-01-10") == "Jan 8–10, 2027"
    assert span("2027-03-31", "2027-04-04") == "Mar 31 – Apr 4, 2027"
    assert span("2027-01-16", "2027-01-16") == "Jan 16, 2027" and span("", "") == "Dates not set"
    assert month_span("May 17-20", "2027") == ("2027-05-17", "2027-05-20")
    assert month_span("June 28 - July 1", "2027") == ("2027-06-28", "2027-07-01")
    assert month_span("March 22", "2027") == ("2027-03-22", "2027-03-22")
    assert month_span("TBD", "2027") == ("", "")


def test_same_event_same_key():
    assert name_key("BoilerMake XIV — Jan 22–24, 2027") == name_key("BoilerMake XIV")
    assert name_key("HoyaHacks 2027 (Student Hackathon)") == name_key("HoyaHacks")
    assert name_key("TreeHacks") != name_key("HackIllinois")


def test_school_age_filter():
    assert SCHOOL_AGE.search("804 Hacks 2026 (Student Hackathon, Ages 13–18)")
    assert SCHOOL_AGE.search("AIXelerate Build Sprint (High School Hackathon)")
    assert not SCHOOL_AGE.search("HackIllinois 2027 (Student Hackathon)")


def test_yaml_blocks():
    text = '- name: CCS\n  year: 2027\n  date: October 11-15\n  place: Atlanta, GA, USA\n  deadline:\n    - "2027-01-15 23:59"\n\n- name: NDSS\n  year: 2027\n'
    blocks = yaml_items(text, "name")
    assert len(blocks) == 2 and field(blocks[0], "place") == "Atlanta, GA, USA" and field(blocks[1], "year") == "2027"


def test_seed():
    seed = json.loads((HERE / "events_seed.json").read_text())
    for c in seed["conferences"]:
        a, b = dt.date.fromisoformat(c["start"]), dt.date.fromisoformat(c["end"])
        assert a <= b and (b - a).days < 10, c["name"]
        assert c["url"].startswith("https://"), c["name"]
        assert c["majors"] == ["all"] or set(c["majors"]) <= set(NAMES), c["name"]
    covered = {m for c in seed["conferences"] for m in (NAMES if c["majors"] == ["all"] else c["majors"])}
    assert covered == set(NAMES)


def test_top_hackathons():
    row = lambda name, start, **k: {"name": name, "url": "https://x.org/" + name.replace(" ", ""), "start": start, "end": start, "location": "", "format": "In-Person",
                                    "region": "US", "apply_by": "", "prize": "", "source": "MLH", **k}
    rows = events.one_each([row("SpartaHack", "2027-02-06", prize="$5"), row("SpartaHack 12", "2027-02-06", top=True), row("HackDuke", "2027-02-06"), row("SpartaHack 13", "2028-02-06")])
    assert sorted(r["name"] for r in rows) == ["HackDuke", "SpartaHack 12", "SpartaHack 13"]
    assert next(r for r in rows if r.get("top"))["prize"] == "$5"
    page = events.hackathon_page(rows, "2027-01-01")
    assert page.index("Top college hackathons") < page.index("In person: United States") and page.count("SpartaHack 12]") == 1
    listed = {r["name"]: r for r in programs.read("company_programs.json")["programs"] if r.get("top")}
    assert "TreeHacks 2027" in listed and all(r["type"] == "hackathon" and r["note"] for r in listed.values())


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
