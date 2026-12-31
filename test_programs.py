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
        assert r.get("start", "") <= r.get("end", "") and bool(r.get("start")) == bool(r.get("end")), r


def test_past_ones_drop_off():
    assert not [r for r in programs.load("2030-01-01") if r.get("start")]
    assert [r for r in programs.load("2030-01-01") if r["type"] == "certificate"]


def test_every_major_gets_some():
    for m in programs.NAMES:
        for kind in programs.TYPES:
            assert programs.of(kind, m, "2026-12-30") or kind == "webinar", (m, kind)


def test_no_double_certificates():
    certs = {"compsci": [{"name": "AWS Educate", "url": "https://aws.amazon.com/educate"}]}
    programs.add_certificates(certs)
    assert sum("AWS Educate" in c["name"] for c in certs["compsci"]) == 1


def test_old_deadlines_are_not_shown():
    row = {"note": "N", "deadline": "2027-03-01"}
    assert programs.with_deadline(row, "2027-03-01") == "N. Apply by 2027-03-01" and programs.with_deadline(row, "2027-03-02") == "N"
    assert programs.with_deadline({"note": "N"}) == "N"


def test_programs_reach_the_research_pages():
    rows = list(programs.research_rows("2026-12-30"))
    assert {r["kind"] for r in rows} == {"program", "scholarship"}
    assert all(set(r) >= {"name", "org", "where", "majors", "deadline", "dates", "pay", "url", "note", "checked"} for r in rows)
    assert not [r for r in programs.research_rows("2030-01-01") if r["deadline"]]


def test_filter_leaves_out_what_is_known_or_unrelated():
    import add_programs
    links, names = add_programs.known()
    companies, sectors = add_programs.employers()
    base = {"company": "Nowhere Corp", "type": "scholarship", "name": "A New Award", "url": "https://example.org/award", "cost": "$1,000",
            "majors": ["civil"], "note": "n", "sector": "Not a sector"}
    why = lambda **k: add_programs.why_not({**base, **k}, links, names, companies, sectors, "2026-12-30")
    assert why() == "not tied to an employer or sector in this repository"
    assert why(company="Kiewit") == "" and why(sector="Medical devices") == "" and why(company="Kiewit and Turner Construction") == ""
    assert why(company="Kiewit", deadline="2026-01-01") == "deadline has passed"
    assert why(company="Kiewit", url="https://science.osti.gov/wdts/suli") == "already listed"
    assert why(company="Break Through Tech (Cornell Tech)", name="AI Program with Cornell machine learning certificate") == "already listed"
    assert why(company="Kiewit", type="conference") == "a conference needs a start date"
    assert why(company="Kiewit", majors=["law"]) == "unknown type or major"


def test_academies_and_caution():
    groups = programs.academies("2026-12-30")
    names = [g["academy"] for g in groups]
    assert {"Anthropic Academy", "OpenAI Academy", "NVIDIA certification", "MATLAB Academy"} <= set(names)
    for g in groups:
        levels = [c["level"] for c in g["courses"] if c["level"]]
        assert set(levels) <= set(programs.LEVELS), g["academy"]
        assert levels == sorted(levels, key=programs.LEVELS.index), g["academy"]          # easiest first, exams last
    page = programs.academies_page("2026-12-30")
    assert programs.CAUTION in page and programs.CAUTION in programs.page((("certificate", "x"),), "t", "l", "2026-12-30")
    catalog = [r for r in ROWS if r.get("catalog")]
    assert catalog and all(r["type"] == "certificate" and r.get("academy") and r.get("level") in programs.LEVELS for r in catalog)
    listed = {c["url"] for c in programs.add_certificates({"compsci": []}, "2026-12-30")["compsci"]}
    assert "https://academy.claude.com/courses/claude-101" not in listed              # catalog rows stay out of the major lists
    assert "https://academy.claude.com/courses/claude-code-in-action" in listed


def test_cohorts_get_their_own_section():
    rows = list(programs.research_rows("2026-12-31"))
    cohorts = [r for r in rows if r.get("cohort")]
    assert any("Claude Corps" in r["name"] for r in cohorts) and all(r["kind"] == "program" for r in cohorts)
    page = programs.page((("cohort", "Cohorts and fellowships"), ("program", "Programs")), "T", "L", "2026-12-31")
    first, second = page.split("## Programs")
    assert "Claude Corps" in first and "Claude Corps" not in second and programs.COHORTS in first
    assert "Claude Corps" not in programs.page((("program", "Programs"),), "T", "L", "2027-03-01")      # gone after its deadline


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
