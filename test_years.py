"""Checks for the January rule, the yearly archive, the safety check and the next-year lists. Run: python3 test_years.py"""
import datetime as dt
import json
import pathlib
import tempfile

import archive_year
import guard
import review
import years
from build_pages import NAMES
from scraper import editions

D = dt.date.fromisoformat


def test_january_rule():
    assert years.floor(D("2026-12-31")) == D("2026-01-01")
    assert years.floor(D("2027-01-01")) == years.floor(D("2027-01-15")) == D("2026-12-01")
    assert years.floor(D("2027-01-16")) == years.floor(D("2027-12-31")) == D("2027-01-01")
    assert years.since(D("2027-01-10"), 90) == "2026-12-01" and years.since(D("2027-01-10"), 30) == "2026-12-11"
    assert years.since(D("2027-01-16"), 90) == "2027-01-01" and years.since(D("2027-08-01"), 90) == "2027-05-03"


def test_seasons():
    day = D("2027-01-20")
    assert years.season_over("Software Intern (Summer 2026)", day) and years.season_over("2026 Fall Co-op", day)
    assert not years.season_over("Intern, Summer 2027", day) and not years.season_over("2027 Summer Intern", day)
    assert not years.season_over("Co-op Fall 2026 - Spring 2027", D("2027-01-05"))
    assert not years.season_over("Winter 2026 Intern", D("2026-12-29"))
    assert not years.season_over("Class of 2026 Engineer", day) and not years.season_over("", day)


def test_archive_runs_twice_then_stops():
    with tempfile.TemporaryDirectory() as t:
        root, src = pathlib.Path(t) / "archive", pathlib.Path(t) / "out"
        src.mkdir()
        rows = [{"posted": p, "company": "A", "title": "Engineer", "url": f"https://x.com/{p}", "subfield": "general", "kind": "internship"}
                for p in ("2025-12-30", "2026-03-01", "2026-11-30", "2026-12-20", "2027-01-02")]
        for m in NAMES:
            (src / f"{m}_listings.json").write_text(json.dumps(rows))
        assert archive_year.needed(D("2026-12-29"), root) is None
        assert archive_year.needed(D("2027-01-01"), root) == (2026, "2026-11-30")
        assert set(archive_year.write(2026, "2026-11-30", src, root).values()) == {2}
        assert archive_year.needed(D("2027-01-15"), root) is None
        assert archive_year.needed(D("2027-01-16"), root) == (2026, "2026-12-31")
        assert set(archive_year.write(2026, "2026-12-31", src, root).values()) == {3}
        assert archive_year.needed(D("2027-02-20"), root) is None
        (src / "civil_listings.json").write_text("[]")
        try:
            archive_year.write(2026, "2026-12-31", src, root)
            raise AssertionError("an incomplete year was saved")
        except SystemExit:
            assert (root / "2026" / "civil" / "general.md").exists()


def test_guard():
    old = {"majors": {"Civil": {"kept": 900}}, "scanned": {"civil": 9000}}
    assert guard.openings_problems({"majors": {"Civil": {"kept": 200}}, "scanned": {"civil": 8800}}, old) == []        # the January clear-out
    assert guard.openings_problems({"majors": {"Civil": {"kept": 200}}, "scanned": {"civil": 100}}, old)
    assert guard.openings_problems({"majors": {}, "scanned": {}}, old)
    assert guard.shrunk({"courses": [1] * 10}, {"courses": [1] * 100}, ["courses"]) == ["courses"]
    assert guard.shrunk({"courses": [1] * 2}, {"courses": [1] * 10}, ["courses"]) == []


def test_next_year_lists():
    lists = {"a": "https://github.com/x/2026-Jobs", "b": "https://github.com/x/Jobs"}
    heads = {"https://github.com/x/2026-Jobs": "old", "https://github.com/x/2027-Jobs": "new", "https://github.com/x/2028-Jobs": "new"}
    assert editions(lists, D("2027-01-01"), heads.get) == {**lists, "a-2027": "https://github.com/x/2027-Jobs"}
    heads["https://github.com/x/2027-Jobs"] = heads["https://github.com/x/2028-Jobs"] = "old"      # only renamed
    assert editions(lists, D("2027-01-01"), heads.get) == lists


def test_review():
    ended, old = review.look([{"end": "2027-01-01"}, {"checked": "2026-05-01"}, {}], "2027-01-01", D("2027-01-20"))
    assert len(ended) == 1 and len(old) == 1


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
