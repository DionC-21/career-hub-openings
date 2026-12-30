"""Checks for programs.py. Run: python3 test_programs.py"""
import datetime as dt
import json
import pathlib

import programs

ROWS = json.loads((pathlib.Path(__file__).parent / "company_programs.json").read_text())["programs"]


def test_rows_are_complete():
    seen = set()
    for r in ROWS:
        assert r["type"] in programs.TYPES and r["company"] and r["name"] and r["cost"], r
        assert r["url"].startswith("https://") and (r["url"], r["name"]) not in seen, r["url"]
        seen.add((r["url"], r["name"]))
        assert r["majors"] and set(r["majors"]) <= set(programs.NAMES), r
        assert r["checked_how"] in ("opened", "read", "listed"), r
        assert r["type"] != "conference" or r.get("start"), r
        for k in ("start", "end", "deadline"):
            assert not r.get(k) or dt.date.fromisoformat(r[k])
        assert r.get("start", "") <= r.get("end", ""), r


def test_past_ones_drop_off():
    assert not [r for r in programs.load("2030-01-01") if r.get("start")]
    assert [r for r in programs.load("2030-01-01") if r["type"] == "certificate"]


def test_every_major_gets_some():
    for m in programs.NAMES:
        for kind in programs.TYPES:
            assert programs.of(kind, m, "2026-12-28") or kind == "webinar", (m, kind)


def test_no_double_certificates():
    certs = {"compsci": [{"name": "AWS Educate", "url": "https://aws.amazon.com/educate"}]}
    programs.add_certificates(certs)
    assert sum("AWS Educate" in c["name"] for c in certs["compsci"]) == 1


def test_old_deadlines_are_not_shown():
    row = {"note": "N", "deadline": "2027-03-01"}
    assert programs.with_deadline(row, "2027-03-01") == "N. Apply by 2027-03-01" and programs.with_deadline(row, "2027-03-02") == "N"
    assert programs.with_deadline({"note": "N"}) == "N"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
