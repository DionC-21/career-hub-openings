"""Checks the split between Computer Engineering and Computer Science. Run: python3 test_feed.py"""
import datetime as dt

from build_feed import CS, CS_PATHS, ai_company, hubs_for, kind_for, mislabeled, paths_for, paths_in, season_over

SOFT = ["Software Engineer Intern", "Cyber Security Analyst Intern", "Data Scientist", "Cloud Engineer", "SOC Analyst Intern"]
HARD = ["Embedded Software Engineer Intern", "Firmware Engineer", "FPGA Engineer", "ASIC Design Intern", "Hardware Engineer"]
for t in SOFT:
    assert hubs_for("compsci", t) == ["Computer", CS], t
for t in HARD:
    assert hubs_for("compsci", t) == ["Computer"], t
assert hubs_for("computer", "Software Engineer Intern") == ["Computer"]       # the computer engineering list never feeds CS
assert paths_for("compsci", "security", "Internship", "Security Analyst Intern") == ["Cybersecurity"]
for t in SOFT + HARD:
    assert set(paths_in(CS, paths_for("compsci", "", "Internship", t))) <= set(CS_PATHS), t
# AI companies: other spellings, wrong-company rows, fellowships, past seasons
assert ai_company("Perplexity AI")["name"] == "Perplexity" and ai_company("Some Shop") is None
assert mislabeled(ai_company("Perplexity"), "Civil", "Engineer, Civil Design") and not mislabeled(None, "Civil", "Engineer")
assert kind_for({"title": "Anthropic Fellows Program, AI Safety", "company": "Anthropic", "kind": "job"}) == "Research"
assert season_over("Intern (Fall 2026)", dt.date(2026, 12, 27)) and not season_over("Intern (Summer 2027)", dt.date(2026, 12, 27))
print("ok")
