"""python3 test_filter.py  -  titles the filter must keep or drop."""
from scraper import classify, entry_level
KEEP = {
 "Civil Engineering Intern": ("civil (general)", "internship"),
 "Bridge Engineering Intern- Summer 2027": ("structural", "internship"),
 "Entry-Level Geotechnical Engineer": ("geotechnical", "job"),
 "Water Resources Engineering Intern- Summer 2027": ("water", "internship"),
 "Intern, Highways": ("transportation", "internship"),
 "Transportation Student Intern - Traffic (Fall 2026)": ("transportation", "internship"),
 "Site Civil Intern": ("land development", "internship"),
 "Intern/Co-op – Land Surveying (Summer 2027)": ("surveying", "internship"),
 "Field Engineer Intern - Northwest District, Heavy Civil (Summer 2027)": ("construction", "internship"),
 "Undergraduate Research Assistant - Civil and Environmental Engineering": ("environmental", "research"),
}
DROP = ["Infrastructure Software Engineer", "Vehicle Structures Engineering Intern", "Civil Rights Analyst",
        "Internet Measurement Research Intern - Traffic Control", "Postdoctoral Scientist - Structural Studies",
        "Survey Participant", "Geotechnical Administrative Assistant", "Mechanical Engineering - Intern",
        "Undergraduate Summer Intern – Protein Engineering and Structural Biology"]
bad = [(t, classify(t), want) for t, want in KEEP.items() if classify(t) != want] + [(t, classify(t), None) for t in DROP if classify(t)]
assert entry_level("Staff Engineer - Geotechnical") and entry_level("Highway Design Engineer - Districts 1 & 7")
assert not entry_level("Senior Civil Engineer") and not entry_level("Civil Engineer III")
CHEM_KEEP = ["Chemical Engineering Intern - Summer 2027", "Process Engineer Co-Op- Ergon Refinery", "Associate MSAT Engineer",
             "Intern - Wet Etch Process Development Engineer", "2027 Summer Intern- Chemical or Electrical Engineering (OT Systems)",
             "Process Safety Engineer Intern", "Undergrad Intern - Manufacturing and Clinical Supply - Process Development (Summer 2027)"]
CHEM_DROP = ["Business Process Analyst", "Process Engineering (Assembly) Intern", "Chemical Dependency Counselor",
             "Software Engineer, Payments Processing", "ETCH Process Engineering Technician (B Shift Nights)",
             "Manufacturing Production Process Engineer I", "Mechanical Engineering - Intern"]
bad += [(t, None, "keep") for t in CHEM_KEEP if not classify(t, major="chemical")] + [(t, classify(t, major="chemical"), None) for t in CHEM_DROP if classify(t, major="chemical")]
assert not entry_level("Staff Process Engineer", "chemical")
print("FAILED" if bad else f"ok: {len(KEEP)} kept, {len(DROP)} dropped"); [print(" ", b) for b in bad]


# ---- the eight majors added later: (major, title, company, should_keep)
MORE_CASES = [
 ("biomedical","Biomedical Engineering Co-Op","ZOLL",True), ("biomedical","R&D Engineer Intern","Medtronic",True),
 ("biomedical","Software Engineer Intern","Medtronic",False), ("biomedical","Water Resources Engineering Internship","Baxter & Woodman",False),
 ("mechanical","Mechanical Design Engineer I","Wabtec",True), ("mechanical","HVAC Engineering Intern","PAE",True),
 ("mechanical","ASIC Design Engineer","NVIDIA",False), ("mechanical","Site Reliability Engineer","Acme",False),
 ("electrical","Engineering Intern - Substation","Quanta",True), ("electrical","RF Hardware Engineer","Northwood",True),
 ("electrical","Quality Control Inspector","Acme",False), ("electrical","Distribution Center Associate","Acme",False),
 ("aerospace","Propulsion Engineer Intern","Relativity Space",True), ("aerospace","GNC Systems Engineering Intern","Draper",True),
 ("aerospace","Flight Attendant","Delta",False), ("aerospace","Aviation Civil Engineer","Jacobs",False),
 ("computer","FPGA Design Engineer Intern","RTX",True), ("computer","Embedded Firmware Engineer Intern","Cirrus Logic",True),
 ("computer","Full Stack Developer","Acme",False), ("computer","Hardware Store Associate","Ace Hardware",False),
 ("compsci","Software Engineer Intern","Podium",True), ("compsci","Machine Learning Engineer Intern","TikTok",True),
 ("compsci","Mechanical Engineer Intern","Acme",False), ("compsci","Real Estate Development Intern","Acme",False),
 ("environmental","Water/Wastewater Engineering Intern","Tetra Tech",True), ("environmental","EHS Intern","Zoetis",True),
 ("environmental","Environment Artist","Riot",False), ("environmental","Environmental Services Aide","Hospital",False),
 ("industrial","Industrial Engineer Intern","FedEx",True), ("industrial","Supply Chain Analyst","Home Depot",True),
 ("industrial","Sales Operations Analyst","Acme",False), ("industrial","Industrial Designer","Acme",False),
]
bad = [(m, t) for m, t, c, keep in MORE_CASES if bool(classify(t, c, m)) != keep]
assert not bad, bad
print(f"ok: {len(MORE_CASES)} more cases across 8 majors")


# ---- computer science: game development is its own field, apart from graphics and XR
GAME_CASES = [
 ("Gameplay Engineer - 2027 Summer Internship", "game development"), ("Engine Programmer Intern", "game development"),
 ("Unreal Gameplay Developer - Mobile Game", "game development"), ("Game Software Engineer Intern", "game development"),
 ("Tools Programmer Intern (Graphics)", "game development"), ("Rendering VFX Software Engineer", "graphics and XR"),
 ("AR/VR Software Engineer - Spatial System UI", "graphics and XR"), ("Junior 3D Graphics Software Engineer", "graphics and XR"),
]
GAME_NOT = ["Game Producer Intern, Teamfight Tactics", "University - 2027 Summer Games Systems Engineer Intern", "Game Mathematician Intern",
            "Video Game Playtester / Intern", "Building Automation System Graphics Engineer Intern"]
bad = [(t, classify(t, major="compsci"), want) for t, want in GAME_CASES if (classify(t, major="compsci") or [None])[0] != want]
bad += [(t, classify(t, major="compsci"), None) for t in GAME_NOT if (classify(t, major="compsci") or [None])[0] in ("game development", "graphics and XR")]
print("FAILED game cases" if bad else f"ok: {len(GAME_CASES)} game and graphics titles sorted, {len(GAME_NOT)} kept out"); [print(" ", b) for b in bad]
assert not bad
