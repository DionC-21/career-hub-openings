"""Checks the split between Computer Engineering and Computer Science. Run: python3 test_feed.py"""
from build_feed import CS, CS_PATHS, hubs_for, paths_for, paths_in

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
print("ok")
