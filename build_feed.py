"""Turns the scraper's out/<major>_listings.json into the small files the career hub reads.

One file per hub major in data/: only postings the scraper is sure about, from the
last 30 days, newest first, trimmed to MAX_ROWS so the hub stays fast.
Row keys: t title, c company, l location, u link, p posted (YYYY-MM-DD),
k kind (Internship, Co-op, New grad, Research), s subfield, x career paths.
"""
import datetime as dt
import json
import pathlib
import re

HERE = pathlib.Path(__file__).parent
MAX_ROWS = 1200
SHARE = {"Internship": 780, "Co-op": 780, "New grad": 300, "Research": 120}

# scraper major -> hub major
HUB = {"aerospace": "Mechanical", "biomedical": "Biomedical", "chemical": "Chemical", "civil": "Civil",
       "compsci": "Computer", "computer": "Computer", "electrical": "Electrical",
       "environmental": "Environmental", "industrial": "Industrial", "mechanical": "Mechanical"}

# scraper subfield (lower case, starts with) -> the hub's career path names
PATHS = {
    "civil": {"construction": "Construction", "structural": "Structural", "transportation": "Transportation",
              "water": "Water resources", "coastal": "Water resources", "geotechnical": "Geotechnical",
              "environmental": "Sustainability", "land development": "Land development"},
    "mechanical": {"manufacturing": "Manufacturing", "design and product": "Mechanical design",
                   "analysis and simulation": "Mechanical design", "thermal and fluids": "Thermal and fluids",
                   "robotics": "Robotics and autonomy", "vehicles": "Automotive", "energy": "Power and energy",
                   "materials": "Materials", "test and reliability": "Quality"},
    "electrical": {"controls": "Controls and automation", "power": "Power and energy", "buildings": "Power and energy",
                   "electronics": "Chips and hardware", "semiconductor": "Chips and hardware",
                   "analog": "RF and communications", "signal": "RF and communications"},
    "computer": {"embedded": "Embedded systems", "fpga": "Chips and hardware", "hardware": "Chips and hardware",
                 "computer architecture": "Chips and hardware", "networking": "Chips and hardware",
                 "validation": "Systems engineering", "robotics": "Robotics and autonomy", "systems software": "Software"},
    "compsci": {"ai and machine": "AI and machine learning", "data science": "AI and machine learning"},
    "chemical": {"process engineering": "Chemical process", "process control": "Chemical process",
                 "oil": "Chemical process", "chemical": "Chemical process", "food": "Chemical process",
                 "water": "Environmental and safety", "process safety": "Environmental and safety",
                 "pharma": "Pharma and biotech", "semiconductor": "Semiconductor process",
                 "polymers": "Materials", "batteries": "Batteries and energy storage", "energy": "Power and energy"},
    "biomedical": {"medical devices": "Medical devices", "diagnostics": "Medical devices", "clinical": "Medical devices",
                   "medical imaging": "Biomaterials and imaging", "biomechanics": "Biomaterials and imaging",
                   "tissue": "Biomaterials and imaging", "neural": "Biomaterials and imaging"},
    "environmental": {"water": "Water resources", "ehs": "Environmental and safety", "remediation": "Environmental and safety",
                      "air quality": "Environmental and safety", "sustainability": "Sustainability"},
    "industrial": {"manufacturing": "Manufacturing", "quality": "Quality", "supply chain": "Supply chain and operations",
                   "operations": "Data and operations research", "continuous": "Data and operations research",
                   "ergonomics": "Human factors"},
}


def paths_for(major, subfield, kind):
    out = []
    if major == "aerospace":
        out.append("Aerospace")
    elif major == "compsci":
        out.append(next((v for k, v in PATHS["compsci"].items() if subfield.startswith(k)), "Software"))
    else:
        hit = next((v for k, v in PATHS.get(major, {}).items() if subfield.startswith(k)), None)
        if hit:
            out.append(hit)
    if kind == "Research":
        out.append("Research")
    return out


def kind_for(row):
    if row.get("kind") == "research":
        return "Research"
    if re.search(r"\bco-?op\b", row.get("title", ""), re.I):
        return "Co-op"
    return "Internship" if row.get("kind") == "internship" else "New grad"


def main():
    today = dt.date.today()
    since = (today - dt.timedelta(days=30)).isoformat()
    merged = {}
    for src, hub in HUB.items():
        f = HERE / "out" / f"{src}_listings.json"
        if not f.exists():
            continue
        rows = json.loads(f.read_text())
        rows = rows.get("listings", rows) if isinstance(rows, dict) else rows
        for r in rows:
            if r.get("confidence") != "high" or r.get("active") is False or not str(r.get("url", "")).startswith("https://"):
                continue
            if (r.get("posted") or "") < since:
                continue
            kind = kind_for(r)
            sub = str(r.get("subfield", "")).lower()
            item = {"t": r["title"][:120], "c": r["company"][:80], "l": (r.get("location") or "")[:80], "u": r["url"],
                    "p": r["posted"], "k": kind, "s": r.get("subfield", ""), "x": paths_for(src, sub, kind)}
            merged.setdefault(hub, {}).setdefault(r["url"], item)
    out = HERE / "data"
    out.mkdir(exist_ok=True)
    counts = {}
    for hub, by_url in merged.items():
        rows = sorted(by_url.values(), key=lambda r: (r["p"], r["c"]), reverse=True)
        kept, used = [], {}
        for r in rows:                      # newest first, with a share for each kind
            group = "Internship" if r["k"] == "Co-op" else r["k"]
            if used.get(group, 0) < SHARE[group] and len(kept) < MAX_ROWS:
                kept.append(r)
                used[group] = used.get(group, 0) + 1
        counts[hub] = {"kept": len(kept), "found": len(rows)}
        (out / f"{hub}.json").write_text(json.dumps({"updated": today.isoformat(), "found": len(rows), "rows": kept},
                                                    ensure_ascii=False, separators=(",", ":")))
    (out / "index.json").write_text(json.dumps({"updated": today.isoformat(), "majors": counts}, indent=1))
    print(json.dumps(counts))


if __name__ == "__main__":
    main()
