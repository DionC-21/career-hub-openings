"""Turns the scraper's out/<major>_listings.json into the small files the career hub reads.

One file per hub major in data/ (ComputerScience.json for Computer Science): only postings the scraper is sure about, from the
last 30 days, newest first, trimmed to MAX_ROWS so the hub stays fast.
Row keys: n note, d days to keep it (AI companies), t title, c company, l location, u link, p posted (YYYY-MM-DD),
          h time it came out (UTC, only when known), ha 1 when h is the hour it reached the list,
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
    "compsci": {"ai and machine": "AI and machine learning", "data science": "Data and analytics", "data engineering": "Data and analytics",
                "quant": "Data and analytics", "security": "Cybersecurity", "cloud": "Cloud and IT", "it and support": "Cloud and IT",
                "networking": "Cloud and IT"},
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


# Words in the title (or the company name) that put a posting on a hub career path, for each hub major.
# These add to the subfield mapping above, so thin paths such as Medical devices for Mechanical still get postings.
SEMI = r"micron|intel\b|applied materials|lam research|\bkla\b|globalfoundries|tsmc|samsung semiconductor|texas instruments|onsemi|asml|wolfspeed|skywater|entegris|semiconductor"
PHARMA = r"pharma|biotech|bioscience|therapeutics|genentech|amgen|pfizer|merck|bristol myers|astrazeneca|takeda|regeneron|novartis|abbvie|eli lilly|gilead|moderna|sanofi|boehringer|\bgsk\b|biogen|vertex"
AUTO = r"automotive|tesla|\bford\b|general motors|\bgm\b|toyota|honda|nissan|rivian|lucid motors|stellantis|hyundai|\bkia\b|\bbmw\b|volkswagen|mercedes|subaru|volvo|cummins|paccar|daimler|\baptiv\b|\bbosch\b|\bmagna\b|borgwarner|\bzf\b|\bdenso\b"
MEDDEV = r"medtronic|boston scientific|stryker|abbott|intuitive(?! machines)|zimmer|baxter|edwards lifesciences|becton|\bbd\b|philips|ge healthcare|siemens healthineers|hologic|dexcom|insulet|penumbra|resmed|medtech|medical"
KEYWORDS = {
    "Biomedical": {"Medical devices": r"medical device|\bdevice|biomedical|clinical|implantable|orthop|" + MEDDEV,
                   "Pharma and biotech": r"bioprocess|drug|cell therapy|gene therapy|biologic|" + PHARMA,
                   "Quality": r"\bquality|validation|regulatory|\bqa\b|\bqc\b",
                   "Biomaterials and imaging": r"biomaterial|imaging|tissue|biomechanic|neural"},
    "Chemical": {"Pharma and biotech": r"bioprocess|drug|biologic|fermentation|" + PHARMA,
                 "Batteries and energy storage": r"batter|energy storage|electrochem|\bcell engineer|fuel cell",
                 "Semiconductor process": r"wafer|\bfab\b|etch|lithograph|deposition|thin film|" + SEMI,
                 "Power and energy": r"\benergy|power plant|refin|petroleum|oil|\bgas\b|hydrogen|nuclear|renewable|solar|carbon capture",
                 "Quality": r"\bquality|\bqa\b|\bqc\b|validation",
                 "Materials": r"material|polymer|coating|composite|metallurg|ceramic",
                 "Environmental and safety": r"environmental|\behs\b|safety|wastewater|water treatment|air quality|compliance"},
    "Civil": {"Land development": r"land development|site development|site design|subdivision|civil site",
              "Sustainability": r"sustainab|resilien|green building|\bleed\b|stormwater|climate",
              "Water resources": r"water|hydrolog|hydraulic|stormwater|wastewater|coastal",
              "Transportation": r"transportation|traffic|highway|roadway|rail|transit|bridge|aviation|airport",
              "Geotechnical": r"geotech|soil|foundation|materials testing",
              "Structural": r"structur|bridge", "Construction": r"construction|field engineer|project engineer|estimat|superintendent"},
    "Computer": {"Embedded systems": r"embedded|firmware|microcontroller|\brtos\b|device driver|\bbsp\b",
                 "Robotics and autonomy": r"robot|autonom|perception|\bslam\b|motion planning|self-driving|\bdrone|\buav\b",
                 "AI and machine learning": r"machine learning|\bml\b|\bai\b|deep learning|computer vision|\bnlp\b|\bllm|data scien",
                 "Data and analytics": r"\bdata (scien|engineer|analy)|\banalytics|business intelligence|\bquant(itative)?\b",
                 "Cybersecurity": r"cyber|information security|\binfosec|security (engineer|analyst|software|research|operations|intern)|application security|penetration test",
                 "Cloud and IT": r"\bcloud|devops|site reliability|\bsre\b|infrastructure engineer|system administrator|it support|help ?desk|information technology",
                 "Chips and hardware": r"\bfpga|\basic\b|\brtl\b|verilog|\bvlsi|silicon|chip|\bsoc\b|hardware|\bpcb\b|digital design|design verification|" + SEMI,
                 "Systems engineering": r"systems engineer|system engineer|systems integration|validation|\btest engineer",
                 "Software": r"software|developer|full.?stack|back.?end|front.?end|\bweb\b|mobile"},
    "Electrical": {"Power and energy": r"\bpower\b|substation|transmission|distribution|utility|\bgrid|protection|renewable|solar|\bwind\b|nuclear|\benergy",
                   "Chips and hardware": r"\bfpga|\basic\b|\brtl\b|\bvlsi|silicon|chip|\bpcb\b|hardware|circuit|analog|mixed.signal|" + SEMI,
                   "RF and communications": r"\brf\b|antenna|microwave|wireless|radar|signal processing|\bdsp\b|communications|photonic",
                   "Embedded systems": r"embedded|firmware|microcontroller",
                   "Controls and automation": r"controls|automation|\bplc\b|\bscada|instrumentation|mechatronic",
                   "Robotics and autonomy": r"robot|autonom|\bdrone|\buav\b",
                   "Batteries and energy storage": r"batter|energy storage|\bbms\b|\bev\b|electric vehicle|charging|power electronics|inverter"},
    "Environmental": {"Water resources": r"water|hydrolog|stormwater|wastewater",
                      "Sustainability": r"sustainab|climate|\besg\b|decarbon|resilien",
                      "Environmental and safety": r"\behs\b|safety|compliance|remediation|air quality|environmental|hazard|waste",
                      "Power and energy": r"\benergy|renewable|solar|\bwind\b|utility|\bgrid|power|nuclear|carbon"},
    "Industrial": {"Manufacturing": r"manufactur|production|process engineer|\bplant\b|assembly",
                   "Supply chain and operations": r"supply chain|logistic|procurement|sourcing|materials planning|warehouse|operations|inventory|planner",
                   "Quality": r"\bquality|\bqa\b|\bqc\b|six sigma|reliability",
                   "Data and operations research": r"analy|data|operations research|optimization|continuous improvement|\blean\b|simulation",
                   "Human factors": r"human factors|ergonomic|usability|user research|\bux\b|human.centered|safety engineer",
                   "Systems engineering": r"systems engineer|system engineer|systems integration|industrial engineer"},
    "Mechanical": {"Medical devices": r"medical device|biomedical|surgical|implantable|orthop|" + MEDDEV,
                   "Controls and automation": r"controls|automation|\bplc\b|mechatronic|instrumentation",
                   "Robotics and autonomy": r"robot|autonom|mechatronic|\bdrone|\buav\b",
                   "Thermal and fluids": r"thermal|\bhvac|fluid|heat transfer|\bcfd\b|propulsion|combustion|turbine|cooling",
                   "Manufacturing": r"manufactur|production|tooling|\bcnc\b|process engineer|weld",
                   "Mechanical design": r"mechanical design|design engineer|product design|\bcad\b|mechanical engineer|\bfea\b|structures"},
}
# Computer Science is its own hub major. It reads only the compsci list, with hardware roles left out.
# Computer (computer engineering) reads both lists, so it keeps hardware and software.
CS = "Computer Science"
CS_PATHS = ["Software", "AI and machine learning", "Data and analytics", "Cybersecurity", "Cloud and IT", "Research"]
HARDWARE = re.compile(r"embedded|firmware|microcontroller|\brtos\b|device driver|\bbsp\b|\bfpga|\basics?\b|\brtl\b|verilog|\bvlsi|silicon|\bchips?\b"
                      r"|\bsoc\b(?! analyst)|hardware|\bpcb\b|digital design|design verification|semiconductor|circuit|electronic|electrical|mechanical"
                      r"|computer engineer|computer architect|robotics engineer|mechatronic|\bphotonic|\bantenna|\brf\b|manufactur|\blab technician", re.I)
# AI companies (ai_companies.json). They post few student roles, so the newest-first cut would push them out of the big list.
# Their postings are kept for AI_DAYS, up to AI_EACH for each company, and each company also gets a card that opens its careers page.
AI = json.loads((HERE / "ai_companies.json").read_text())
AI_DAYS, AI_EACH = 90, 8
AI_BY_NAME = {n.lower(): c for c in AI["companies"] for n in [c["name"], *c["also"]]}
AI_SKIP = re.compile(AI["skip_titles"], re.I)
PAGE = "Careers page"
SPACE = re.compile(r"space|launch|rocket|satellite|orbital|aero|aircraft|aviation|missile|avionic|flight", re.I)
AUTO_RE = re.compile(AUTO + r"|powertrain|chassis|vehicle dynamics|\bev\b|electric vehicle|drivetrain", re.I)
KEY_RE = {hub: {path: re.compile(rx, re.I) for path, rx in table.items()} for hub, table in KEYWORDS.items()}


def paths_for(major, subfield, kind, title="", company=""):
    out = []
    hub = HUB.get(major, "")
    text = f"{title} {company}"
    if major == "aerospace":
        out.append("Aerospace")
    elif major == "compsci":
        out.append(next((v for k, v in PATHS["compsci"].items() if subfield.startswith(k)), "Software"))
    else:
        hit = next((v for k, v in PATHS.get(major, {}).items() if subfield.startswith(k)), None)
        if hit == "Automotive" and not AUTO_RE.search(text):      # "vehicle" also means spacecraft and aircraft
            hit = "Aerospace" if SPACE.search(text) else "Mechanical design"
        if hit == "Chemical process" and re.search(SEMI, company, re.I):
            hit = "Semiconductor process"
        if hit:
            out.append(hit)
    for path, rx in KEY_RE.get(hub, {}).items():
        if path not in out and rx.search(title if path not in ("Pharma and biotech", "Medical devices", "Semiconductor process") else text):
            out.append(path)
    if hub == "Mechanical":
        if "Automotive" not in out and AUTO_RE.search(text):
            out.append("Automotive")
        if "Aerospace" not in out and SPACE.search(text):
            out.append("Aerospace")
    if kind == "Research" and "Research" not in out:
        out.append("Research")
    return out[:4]


def hubs_for(major, title):
    """The hub majors one posting belongs to."""
    hub = HUB[major]
    return [hub, CS] if major == "compsci" and not HARDWARE.search(title) else [hub]


def paths_in(hub, paths):
    return ([p for p in paths if p in CS_PATHS] or ["Software"]) if hub == CS else paths


def ai_company(name):
    return AI_BY_NAME.get(str(name or "").strip().lower())


def mislabeled(company, hub, title):
    """The public lists sometimes put another firm's job under an AI company's name."""
    return company is not None and (hub not in company["majors"] or bool(AI_SKIP.search(title)))


def season_over(title, today):
    """True for "Fall 2026" once that season started more than a month ago."""
    m = re.search(r"\b(winter|spring|summer|fall)\s+(20\d\d)\b", title, re.I)
    if not m:
        return False
    month = {"winter": 1, "spring": 1, "summer": 6, "fall": 9}[m.group(1).lower()]
    return dt.date(int(m.group(2)), month, 1) + dt.timedelta(days=31) < today


def page_row(company, today):
    return {"t": f"{company['name']} careers", "c": company["name"], "l": "", "u": company["careers"], "p": today,
            "k": PAGE, "s": "AI company", "x": ["AI and machine learning"], "n": company["note"]}


def time_keys(row):
    """h: when the posting came out (UTC, to the minute). ha: 1 when that is the hour it reached the list, not the company's own time."""
    return {**({"h": row["at"]} if row.get("at") else {}), **({"ha": 1} if row.get("at") and row.get("at_approx") else {})}


def kind_for(row):
    if re.search(r"\bfellows? program|\bresidency\b", row.get("title", ""), re.I) and ai_company(row.get("company")):
        return "Research"        # a paid research term, not a job that waits for graduation
    if row.get("kind") == "research":
        return "Research"
    if re.search(r"\bco-?op\b", row.get("title", ""), re.I):
        return "Co-op"
    return "Internship" if row.get("kind") == "internship" else "New grad"


def main():
    today = dt.date.today()
    since = (today - dt.timedelta(days=30)).isoformat()
    ai_since = (today - dt.timedelta(days=AI_DAYS)).isoformat()
    merged = {}
    for src in HUB:
        f = HERE / "out" / f"{src}_listings.json"
        if not f.exists():
            continue
        rows = json.loads(f.read_text())
        rows = rows.get("listings", rows) if isinstance(rows, dict) else rows
        for r in rows:
            if r.get("confidence") != "high" or r.get("active") is False or not str(r.get("url", "")).startswith("https://"):
                continue
            ai = ai_company(r["company"])
            if (r.get("posted") or "") < (ai_since if ai else since):
                continue
            if ai and season_over(r["title"], today):
                continue
            kind = kind_for(r)
            sub = str(r.get("subfield", "")).lower()
            item = {"t": r["title"][:120], "c": (ai["name"] if ai else r["company"])[:80], "l": (r.get("location") or "")[:80], "u": r["url"],
                    "p": r["posted"], "k": kind, "s": r.get("subfield", ""), "x": paths_for(src, sub, kind, r["title"], r["company"]), **time_keys(r)}
            if ai:
                item["d"] = AI_DAYS
            for name in hubs_for(src, r["title"]):
                if mislabeled(ai, name, r["title"]):
                    continue
                mine = {**item, "x": paths_in(name, item["x"])}
                seen = merged.setdefault(name, {}).setdefault(r["url"], mine)
                if seen is not mine:
                    seen["x"] = (seen["x"] + [p for p in mine["x"] if p not in seen["x"]])[:4]
    out = HERE / "data"
    out.mkdir(exist_ok=True)
    counts = {}
    for hub, by_url in merged.items():
        rows = sorted(by_url.values(), key=lambda r: (r["p"], r.get("h", ""), r["c"]), reverse=True)
        kept, used, held = [], {}, {}
        for r in rows:                      # AI companies first, so the cut below cannot drop them
            if "d" in r and held.get(r["c"], 0) < AI_EACH:
                kept.append(r)
                held[r["c"]] = held.get(r["c"], 0) + 1
        for r in rows:                      # then newest first, with a share for each kind
            if "d" in r:
                continue
            group = "Internship" if r["k"] == "Co-op" else r["k"]
            if used.get(group, 0) < SHARE[group] and len(kept) < MAX_ROWS:
                kept.append(r)
                used[group] = used.get(group, 0) + 1
        kept.sort(key=lambda r: (r["p"], r.get("h", ""), r["c"]), reverse=True)
        kept += [page_row(c, today.isoformat()) for c in AI["companies"] if hub in c["majors"]]
        counts[hub] = {"kept": len(kept), "found": len(rows)}
        (out / f"{hub.replace(' ', '')}.json").write_text(json.dumps({"updated": today.isoformat(), "found": len(rows), "rows": kept},
                                                    ensure_ascii=False, separators=(",", ":")))
    (out / "index.json").write_text(json.dumps({"updated": today.isoformat(), "majors": counts}, indent=1))
    print(json.dumps(counts))


if __name__ == "__main__":
    main()
