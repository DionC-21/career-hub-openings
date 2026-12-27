"""Checks for company_pages.py and research.py. Run: python3 test_expansion.py"""
import json
import pathlib

from company_pages import PAGE, add
from events import NAMES
from research import open_programs

HERE = pathlib.Path(__file__).parent
HUBS = set(json.loads((HERE / "data" / "index.json").read_text())["majors"])

pages = json.loads((HERE / "company_pages.json").read_text())["companies"]
assert len({c["name"] for c in pages}) == len(pages)
for c in pages:
    assert c["careers"].startswith("https://") and c["checked"] and c["note"] and set(c["majors"]) <= HUBS, c["name"]

index, shards = [["Acme", 3, ["Civil"]]], {"a": {"Acme": [{"k": "Internship", "u": "x"}]}}
new = [{"name": "Acme Corp", "also": ["Acme"], "majors": ["Mechanical"], "careers": "https://a", "note": "n"},
       {"name": "Oura", "also": [], "majors": ["Computer"], "careers": "https://o", "note": "n"}]
add(index, shards, new, "2026-12-27")
once = json.dumps([index, shards])
add(index, shards, new, "2026-12-27")
assert json.dumps([index, shards]) == once                                  # running twice changes nothing
assert index == [["Acme", 3, ["Civil", "Mechanical"]], ["Oura", 0, ["Computer"]]]
assert [j["k"] for j in shards["a"]["Acme"]] == [PAGE, "Internship"] and shards["o"]["Oura"][0]["u"] == "https://o"

programs = json.loads((HERE / "research_seed.json").read_text())["programs"]
for p in programs:
    assert p["org"] and p["url"].startswith("https://") and (p["majors"] == ["all"] or set(p["majors"]) <= set(NAMES)), p["name"]
rows = open_programs(programs, "2027-02-02")
assert all(not p["deadline"] or p["deadline"] >= "2027-02-02" for p in rows) and rows[-1]["deadline"] == ""

for s in json.loads((HERE / "events_seed.json").read_text())["seminars"]:
    assert s["url"].startswith("https://") and set(s["majors"]) <= set(NAMES), s["name"]
print("ok")
