"""Checks for the co-ops and cohorts pages. Run: python3 test_coops.py"""
import datetime as dt
import json
import pathlib
import tempfile

import coops
from build_pages import NAMES, cell, posted_text


def test_which_titles_are_coops():
    for t in ("Firmware Embedded Co-op", "Process Engineer Co-Op- Ergon Refinery", "Engineering Coop, Fall 2027", "Intern/Co-op - Civil", "Co-ops 2027"):
        assert coops.is_coop(t), t
    for t in ("Software Engineer Intern", "Hardware-Software Co-Optimization Intern", "Cooperative Robotics Intern", "Co-Design Intern", None):
        assert not coops.is_coop(t), t


def test_term():
    assert coops.term("Transmission Engineering Co-op - Spring/Summer 2027") == "Spring/Summer 2027"
    assert coops.term("2027 Spring Co-Op, Surgical Development") == "Spring 2027"
    assert coops.term("Co-op (Fall and Spring) ") == "Fall/Spring"
    assert coops.term("Co-op January to June 2027") == "2027" and coops.term("Firmware Co-op") == ""


def test_pages_and_files():
    base = {"company": "Acme", "location": "Tampa, FL, United States", "posted": "2026-12-30", "subfield": "embedded"}
    rows = {"computer": [{**base, "title": "Firmware Co-op", "url": "https://a.example/1"}, {**base, "title": "Firmware Co-op", "url": "https://a.example/1"},
                         {**base, "title": "Firmware Intern", "url": "https://a.example/2"}, {**base, "title": "Intern/Co-op", "url": "https://a.example/3"}],
            "electrical": [{**base, "title": "Firmware Co-op", "url": "https://a.example/1"}]}
    old = coops.HERE
    with tempfile.TemporaryDirectory() as tmp:
        coops.HERE = pathlib.Path(tmp)
        try:
            assert coops.write(rows, NAMES, dt.date(2026, 12, 31), cell, posted_text)["coops"] == 2        # counted once across majors
            d = json.loads((coops.HERE / "data/coops/computer.json").read_text())
            home = (coops.HERE / "majors" / coops.FOLDER / "README.md").read_text()
            assert len(list((coops.HERE / "data/coops").glob("*.json"))) == len(NAMES) + 1
        finally:
            coops.HERE = old
    assert [r["url"][-1] for r in d["coops"]] == ["1", "3"] and d["coops"][1]["intern"] and "intern" not in d["coops"][0]
    assert any("Claude Corps" in c["name"] for c in d["cohorts"]) and "Claude Corps" in home and coops.BEFORE in home


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("ok")
