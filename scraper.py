#!/usr/bin/env python3
"""
civil_scraper.py - collect civil engineering internships, entry-level jobs and
research openings from public job feeds, filter them, dedupe them, write CSV/JSON.

Standard library only. Python 3.9+.

  python3 civil_scraper.py --since 2026-09-26            # GitHub sources only
  python3 civil_scraper.py --since 2026-09-26 --live     # + company boards in sources.json
  USAJOBS_KEY=... USAJOBS_EMAIL=you@x.com python3 civil_scraper.py --live   # + federal

Sources
  GitHub (no key, no rate limit worth worrying about):
    simplify   SimplifyJobs internship + new-grad listings.json
    jobright   jobright-ai engineering internship + new-grad READMEs, walked
               through git history so postings that scrolled off are recovered
  Live (--live), configured in sources.json:
    greenhouse, lever, smartrecruiters   public JSON GET feeds, one per company
    workday                              the JSON search the careers page itself calls
    usajobs                              official API, free key
"""
import argparse, csv, datetime as dt, json, os, re, subprocess, sys, time, urllib.request, urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo

UA = "civil-scraper/1.0 (student project)"
HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache"

# ----------------------------------------------------------------- filter ---
# Whole phrases, not loose keywords: "structur" also matches "infrastructure
# software engineer", which is how tech roles leak into civil lists.
SUBFIELDS = [
    ("structural",     r"\bstructural\b|\bbridges?\b|\bstructures\b.*\b(highway|bridge|civil|transportation)"),
    ("geotechnical",   r"\bgeotech\w*|\bgeolog\w* engineer|\bsoils? engineer|\bmaterials testing\b"),
    ("transportation", r"\btransportation (engineer\w*|plann\w+|design\w*|intern\w*|analyst|technician|modell?ing|infrastructure|systems?|civil)|\b(engineer\w*|intern\w*|designer|planner|plann\w+|trainee|graduate|eit|civil)\b.*\btransportation\b|\btransportation\b.*\b(intern\w*|co-?op|engineer\w*|eit)\b|\btraffic (engineer\w*|signal\w*|operations|analysis|safety|design|intern|technician|studies|impact)|\broadways?\b|\bhighways?\b|\broads (&|and) |\bpavements?\b|\brail(road|way)? (engineer|design)|\btransit (engineer|design|planning)|\baviation (engineer|civil)|\bairfield\b"),
    ("water",          r"\bwater resources?\b|\bwastewater\b|\bstormwater\b|\bdrinking water\b|\bwater[/ &]+wastewater\b|\bhydrolog\w*|\bhydraulics? (engineer|model|&|and)\b|\bh&h\b|\bdams?\b.*\bengineer|\bwater (engineer|infrastructure|treatment|utilit\w+|systems? engineer)|\bwater\b.*\bcivil\b|\bcivil\b.*\bwater\b"),
    ("environmental",  r"\benvironmental engineer\w*|\bcivil[/ &-]+environmental\b|\benvironmental (compliance|remediation|permitting)\b.*\b(engineer|intern)|\bremediation engineer"),
    ("construction",   r"\bconstruction (engineer\w*|manage\w*|project (engineer|manager)|inspect\w*|intern\w*|estimat\w*|field|superintendent|coordinator|materials)|\b(project|field|office|field/office) engineer\b.*\b(construction|civil|heavy|infrastructure|district)|\bheavy civil\b|\bestimat\w+\b.*\b(construction|civil)|\bconstruction\b.*\b(intern\w*|co-?op|engineer\w*|technician|inspector)\b|\b(intern\w*|co-?op|engineer\w*|technician|inspector)\b.*\bconstruction\b|\bpre-?construction\b"),
    ("land development", r"\bland development\b|\bsite[ /-]?civil\b|\bsite (design|development) (engineer|intern)|\bland planning\b.*engineer|\bmunicipal engineer\w*|\butilit(y|ies) (engineer|design)\b.*\b(civil|intern)|\bdrainage\b"),
    ("surveying",      r"\b(land|building|quantity|construction|field) survey\w*|\bsurvey(ing|or)?,? (intern\w*|technician|engineer|crew|co-?op|cad)|\bsurvey\b.*\b(intern\w*|crew|field)\b|\bgeomatics\b"),
    ("coastal",        r"\bcoastal engineer\w*|\bwaterfront\b|\bports? (engineer|&|and) |\bmarine structural"),
    ("civil (general)", r"\bcivil\b"),
]
SUBFIELDS = [(n, re.compile(p, re.I)) for n, p in SUBFIELDS]

EXCLUDE = re.compile(
    r"civil rights|civil (litigation|law|liberties|affairs|society|service commission|justice|process)|civilian"
    r"|\bsoftware\b|\bfirmware\b|\bfull[- ]?stack\b|\bdevops\b|\bmachine learning\b|\bdata scien\w+|\bcyber"
    r"|\bstructural (biolog|bioinformatic|heart|variant|genomic|stud(y|ies)|chemist|protein)\w*|\bmolecular\b|\bprotein\b"   # biology
    r"|\bbridge (program|loan|financ\w+|to )|\bmarket research\b|\belectrification of transportation\b|\b(internet|network|web|air) traffic\b|\btraffic control(ler)?\b(?!.*\b(civil|roadway|highway|work zone)\b)"
    r"|\bsurvey (participant|research\w*|methodolog\w+|statistic\w+|taker)|\bengineer surveyor\b|\bfire science\b|\bpost[- ]?doc\w*"
    r"|\badministrative assistant\b|\breceptionist\b|\((mechanical|electrical)\)|\b(mechanical|electrical|architectural) engineer\w* intern\b(?!.*\bcivil\b)"
    r"|\btransportation (security|coordinator|dispatcher|driver|logistics|specialist - logistics)"
    r"|\b(aircraft|airframe|aero\w*|spacecraft|vehicle|launch|propulsion|turbine|engine|satellite|missile|rotor\w*|payload|naval architect\w*|ship|hull)\b.*\bstructur\w+|\bstructur\w+\b.*\b(aircraft|airframe|aero\w*|spacecraft|vehicle|launch|propulsion|satellite|missile|rotor\w*|payload|composites?|dynamics|stress|loads)\b"
    r"|\bdata ?cent(er|re)\b.*\b(mechanical|electrical|controls|commissioning)|\b(mechanical|electrical|controls|commissioning)\b.*\bdata ?cent(er|re)\b"
    r"|\bwater (sports|polo|park)\b|\battorney\b|\bparalegal\b|\blegal\b|\bnurs\w+|\bteacher\b|\baccount(ant|ing)\b|\bmarketing\b|\bsales\b|\brecruit\w+|\bhuman resources\b",
    re.I)

# ------------------------------------------------------- chemical filter ---
CHEM_SUBFIELDS = [
    ("process safety",   r"\bprocess safety\b|\bPSM\b"),
    ("pharma / bioprocess", r"\bbioprocess\w*|\bbiochemical engineer\w*|\b(upstream|downstream) (process|development|manufacturing|purification)|\bMSAT\b|\bfermentation\b|\bcell culture\b.*\b(engineer\w*|process|intern\w*|co-?op)|\b(drug (substance|product)|biologics|pharmaceutical|vaccine|api)\b.*\bprocess\b|\bprocess\b.*\b(drug (substance|product)|biologics|pharmaceutical|vaccine)\b|\bformulation (engineer\w*|development)|\bpurification (engineer\w*|process|development)"),
    ("oil, gas and refining", r"\brefin(ery|ing)\b|\bpetrochemicals?\b|\bpetroleum engineer\w*|\breservoir engineer\w*|\b(upstream|midstream|downstream)\b.*\bengineer\w*|\bLNG\b.*\bengineer\w*|\bgas processing\b|\bpipeline (process|facilities) engineer"),
    ("semiconductor process", r"\b(etch|lithograph\w+|photolithograph\w+|thin[- ]films?|deposition|cvd|pvd|cmp|diffusion|implant|wet (clean|process\w*)|epi\w*|wafer|fab|semiconductor|plasma|yield)\b.*\bprocess\b|\bprocess\b.*\b(etch|lithograph\w+|thin[- ]films?|deposition|cmp|wafer|fab|semiconductor|plasma|integration)\b|\bprocess integration engineer"),
    ("batteries and electrochemistry", r"\belectrochem\w+|\bbattery\b.*\b(process|cell|materials|chemical|electrode|electrolyte)\b|\b(cell|electrode|electrolyte|cathode|anode)\b.*\b(process|engineer\w*)\b.*\bbatter\w+|\b(cathode|anode|electrolyte|electrode) (engineer\w*|process|materials)|\belectrolyz\w+|\bfuel cells?\b.*\bengineer"),
    ("polymers and materials", r"\bpolymers?\b|\bplastics? (engineer\w*|process)|\bcoatings?\b.*\b(engineer\w*|chemist|process|r&d|intern\w*)|\bcatalys\w+|\bresins?\b|\badhesives?\b.*\b(engineer\w*|r&d|intern\w*)|\bcomposites? process"),
    ("energy transition", r"\bhydrogen\b.*\b(engineer\w*|process|intern\w*)|\bcarbon capture\b|\bCCUS\b|\b(renewable|sustainable) (fuels?|diesel)\b|\bbiofuels?\b"),
    ("process control",  r"\bprocess controls?\b|\bDCS\b.*\bengineer|\badvanced process control"),
    ("water and environmental", r"\b(water|wastewater) treatment\b.*\b(process|engineer\w*|intern\w*)|\bprocess\b.*\b(water|wastewater)\b|\bair quality engineer\w*|\benvironmental engineer\w*"),
    ("food and consumer", r"\bfood (process\w*|engineer\w*|scien\w+)\b.*\b(engineer\w*|intern\w*|co-?op)|\bbrew(ing|ery)\b.*\b(engineer\w*|process)|\b(dairy|beverage)\b.*\bprocess"),
    ("process engineering", r"\bprocess(es)? (engineer\w*|design|development|technology|engineering)\b|\bprocess\b.*\b(engineer\w*)\b.*\b(intern\w*|co-?op)|\b(engineer\w*|intern\w*|co-?op)\b[ ,:/–-]+process\b|\bunit operations\b|\bplant (process|technical) engineer|\btechnical service engineer\b.*\bchemical"),
    ("chemical (general)", r"\bchemical engineer\w*|\bchem\.? ?e\b|\bchemicals?\b.*\b(intern\w*|co-?op|engineer\w*|r&d|new grad\w*|graduate|rotation\w*|development program)\b|\b(intern\w*|co-?op|engineer\w*|r&d|rotation\w*)\b.*\bchemicals?\b|\b(manufacturing|production|operations|plant|unit|project) engineer\w*\b.*\b(chemical|polymer|refin\w+)"),
]
CHEM_SUBFIELDS = [(n, re.compile(p, re.I)) for n, p in CHEM_SUBFIELDS]
CHEM_EXCLUDE = re.compile(
    r"\bsoftware\b|\bfirmware\b|\bdevops\b|\bfull[- ]?stack\b|\bmachine learning\b|\bdata (scien\w+|engineer\w*|process\w*)|\bcyber|\bIT\b|\bERP\b|\bSAP\b|\bRPA\b"
    r"|\bbusiness process\w*|\bprocess (improvement|excellence|analyst|server|automation|mining|owner|manager|associate|coordinator|specialist|operator|technician|tech)\b"
    r"|\b(claims?|loan|payment|payroll|order|mortgage|billing|invoice|document|transaction|mail|image|signal|natural language|language|audio|video|word|food)\s+process(ing|or)\b|\bprocessing (associate|clerk|specialist|agent)"
    r"|\bchemical dependency\b|\bchemical (sales|operator|handler|technician|applicator|hygiene|buyer)\b|\b(operator|driver|warehouse|janitor\w*|custodi\w+|sales|account (manager|executive)|marketing|recruit\w+|attorney|legal|nurs\w+|counselor|accountant)\b"
    , re.I)
CHEM_SOFT_EXCLUDE = re.compile(      # skipped when the title says "chemical"
    r"\b(mechanical|electrical|civil|structural|industrial|software|quality|supplier|test|packaging|welding|tooling|assembly|machining|molding|stamping|smt|pcb\w*|laser|optical|optics)\b[ /&-]*\b(process )?engineer\w*(?!.*\bchemical\b)"
    r"|\b(assembly|weld\w*|machin\w+|mold\w*|stamping|casting|forging|paint|smt|pcba?|harness|sheet metal|additive|3d print\w*|logistics|warehouse|supply chain|hr|finance|sales|revenue|digital|test)\b.*\bprocess\b"
    r"|\bprocess\b.*\b(assembly|weld\w*|machin\w+|stamping|smt|pcba?|harness|sheet metal|logistics|supply chain|aircraft|vehicle body|body shop)\b"
    r"|\b(manufacturing|production) (production )?process engineer\w*|\bprocess engineer\w* tech\w*|\btechnician\b",
    re.I)
CHEM_HARD_MORE = re.compile(r"\bpost[- ]?doc\w*|\badministrative assistant\b|\bdata ?cent(er|re)\b", re.I)
# Employers where a bare "Process Engineer" title is a chemical engineering role.
CHEM_EMPLOYERS = re.compile(
    r"dow\b|basf|dupont|exxon|chevron|shell\b|\bbp\b|olin\b|celanese|eastman|lyondell|air products|linde|air liquide|honeywell|uop|procter|p&g|\b3m\b|corning|micron|intel\b|regeneron|amgen|merck|pfizer|lilly|sanofi|takeda|abbvie|genentech|roche|novartis|gsk|bristol|biogen|moderna|gilead|vertex|\badm\b|cargill|ingredion|primient|poet\b|momentive|oxy\b|occidental|marathon|phillips 66|valero|citgo|ergon|albemarle|ecolab|kenvue|applied materials|lam research|globalfoundries|texas instruments|samsung|tsmc|wolfspeed|onsemi|skywater|chemours|huntsman|westlake|sabic|ineos|covestro|evonik|solvay|syensqo|arkema|cabot|ashland|lubrizol|sherwin|ppg|axalta|rpm|h\.?b\.? fuller|henkel|avery|owens corning|kimberly|georgia-pacific|international paper|packaging corporation|westrock|domtar|koch|flint hills|invista|mosaic|nutrien|cf industries|nucor|cleveland-cliffs|alcoa|ati\b|freeport|rare earth|lithium|redwood|tesla|panasonic|lg energy|quantumscape|form energy|worley|fluor|bechtel|kbr\b|burns & mcdonnell|jacobs|harris group|kiewit|zachry|wood plc|technip|mcdermott|pepsi|coca-cola|nestl|kraft|general mills|mars\b|anheuser|molson|tyson|kellanova|unilever|colgate|clorox|church & dwight|johnson & johnson|bayer|corteva|syngenta|fmc\b|zoetis|elanco|catalent|lonza|thermo fisher|danaher|cytiva|eurofins|national lab|savannah river|chemical|chem\b|pharma|petro|refin|polymer|plastics|resin|coatings|paper|pulp|biofuel|ethanol|energy|bio",
    re.I)
# In plants and fabs "Staff" is a senior grade, unlike civil consulting.
CHEM_SENIOR = re.compile(r"\bstaff\b|\bexpert\b|\bfellow\b(?!ship)", re.I)

MAJORS = {
    "civil":    dict(sub=SUBFIELDS, exclude=EXCLUDE, senior=None),
    "chemical": dict(sub=CHEM_SUBFIELDS, exclude=CHEM_EXCLUDE, senior=CHEM_SENIOR),   # soft excludes applied in classify()
}

from majors import MORE
MAJORS.update(MORE)

INTERN = re.compile(r"\bintern(ship|s)?\b|\bco-?op\b|\bstudent trainee\b|\bsummer (20\d\d|associate|student|hire)\b|\bpathways\b|\bapprentice", re.I)
RESEARCH = re.compile(r"\bresearch\w*|\bREU\b|\bfellow(ship)?\b|\bgraduate (research )?assistant", re.I)
# "Staff Engineer" is the entry title at civil consultancies, so "staff" is not a seniority word here.
SENIOR = re.compile(r"\b(senior|sr\.?|principal|lead|manager|director|supervisor|chief|head of|vp|vice president|superintendent|experienced|mid[- ]level|iii|iv|level (3|4|5))\b"
                    r"|\b(engineer|designer|technician|inspector|specialist|planner|estimator|surveyor|scientist|geologist|analyst|professional) (ii|2|3|4|5)\b", re.I)
US = re.compile(r"united states|\busa?\b|, [A-Z]{2}\b|\bremote\b", re.I)
NON_US = re.compile(r"canada|united kingdom|\buk\b|australia|india|ireland|germany|singapore|new zealand|, (ON|BC|AB|QC|MB|SK|NS|NB)\b")


def classify(title, company="", major="civil", category=""):
    """Return (subfield, kind) or None. kind is internship / research / job."""
    m = MAJORS[major]
    t = " ".join(title.split())
    if m["exclude"].search(t):
        return None
    if major == "chemical" and (CHEM_HARD_MORE.search(t) or (CHEM_SOFT_EXCLUDE.search(t) and not re.search(r"\bchemicals?\b", t, re.I))):
        return None
    sub = next((n for n, rx in m["sub"] if rx.search(t)), None)
    if (not sub and m.get("employers") and m["employers"].search(company or "") and m["employer_titles"].search(t)
            and not re.search(r"\bsoftware\b|\bdata (engineer|scien)\w*|\bcyber\w*|\bIT\b|\bfinanc\w+|\bsupply chain\b", t, re.I)):
        sub = "engineering role at an industry employer"       # title alone does not name the field
    if not sub and major == "computer" and category == "Hardware":
        sub = "hardware (Simplify category)"
    if not sub and major == "compsci" and category in ("Software", "Software Engineering", "AI/ML/Data", "Data Science, AI & Machine Learning", "Quant"):
        sub = "software (Simplify category)"
    if not sub:
        return None
    if RESEARCH.search(t):
        kind = "research"
    elif INTERN.search(t):
        kind = "internship"
    else:
        kind = "job"
    return sub, kind


def entry_level(title, major="civil"):
    extra = MAJORS[major]["senior"]
    return not SENIOR.search(title) and not (extra and extra.search(title))


# ------------------------------------------------------------------ fetch ---
ET = ZoneInfo("America/New_York")


def http(url, data=None, headers=None, tries=3, timeout=30):
    h = {"User-Agent": UA, "Accept": "application/json"}
    h.update(headers or {})
    body = json.dumps(data).encode() if data is not None else None
    if body:
        h["Content-Type"] = "application/json"
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=body, headers=h)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:
            if i == tries - 1:
                raise
            time.sleep(2 * (i + 1))          # polite backoff


def row(source, company, title, location, url, posted, **extra):
    return dict(source=source, company=(company or "").strip(), title=" ".join((title or "").split()),
                location=(location or "").strip(), url=url or "", posted=posted or "", **extra)


def day(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%d")


# Posting times. "at" is the moment a posting came out, in UTC to the minute; it is left out when only the day is known.
# "posted" is then the Eastern day of that moment. "at_approx" marks a time read from the list's
# hourly update. Without it, "at" is the time the source itself reports (Simplify's stamp, or the company's own job board).
def when(moment):
    """posted / at for a source that gives a real time: a timestamp in seconds or an ISO string."""
    if not moment:
        return {"posted": ""}
    if isinstance(moment, (int, float)):
        t = dt.datetime.fromtimestamp(moment, dt.timezone.utc)
    else:
        try:
            t = dt.datetime.fromisoformat(str(moment).replace("Z", "+00:00"))
        except ValueError:
            return {"posted": str(moment)[:10]}
        if t.tzinfo is None:                     # a day, or a time with no zone: keep the day only
            return {"posted": str(moment)[:10]}
        t = t.astimezone(dt.timezone.utc)
    if (t.hour, t.minute, t.second) == (0, 0, 0):   # exactly midnight UTC means "only the day is known"
        return {"posted": t.strftime("%Y-%m-%d")}
    return {"posted": t.astimezone(ET).strftime("%Y-%m-%d"), "at": t.strftime("%Y-%m-%dT%H:%MZ")}


def seen_at(commit_time, posted):
    """at for a list that shows only the day: when the row first appeared, if that was on the same Eastern day."""
    t = dt.datetime.fromisoformat(commit_time)
    if t.astimezone(ET).date().isoformat() != posted:
        return {}
    return {"at": t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "at_approx": True}


# -------------------------------------------------------- GitHub sources ---
# The lists carry a year in their names. When a new season's list appears under the next year, it is read as well,
# so nothing here has to be edited in January. A list that was only renamed answers with the same newest commit and is read once.
SIMPLIFY = {
    "simplify-intern":  "https://github.com/SimplifyJobs/Summer2027-Internships",
    "simplify-newgrad": "https://github.com/SimplifyJobs/New-Grad-Positions",
}
YEAR = re.compile(r"20\d\d")

def head_of(url):
    """The newest commit of a public repository, or None when there is no such repository."""
    r = subprocess.run(["git", "ls-remote", url, "HEAD"], capture_output=True, text=True, timeout=60,
                       env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    return r.stdout.split()[0] if r.returncode == 0 and r.stdout else None

def editions(lists, today, head=head_of):
    """The lists plus any newer year of them: {name: url}. Looks up to the year after next, which is how far ahead they are named."""
    out = {}
    for name, url in lists.items():
        out[name] = url
        m = YEAR.search(url)
        if not m:
            continue
        seen = {head(url)}
        for year in range(int(m.group()) + 1, today.year + 3):
            newer = YEAR.sub(str(year), url, count=1)
            commit = head(newer)
            if commit and commit not in seen:
                seen.add(commit)
                out[f"{name}-{year}"] = newer
    return out

def src_simplify(stats):
    for name, page in editions(SIMPLIFY, dt.date.today()).items():
        url = page.replace("github.com", "raw.githubusercontent.com") + "/dev/.github/scripts/listings.json"
        f = CACHE / (name + ".json")
        if not f.exists() or time.time() - f.stat().st_mtime > 3600:
            try:
                f.write_bytes(http(url, timeout=120))
            except Exception as e:                       # one list being down must not stop the others
                print(f"  {name}: {e}", file=sys.stderr)
                stats[name] = "unavailable"
                if not f.exists():
                    continue
        data = json.loads(f.read_text())
        stats[name] = len(data)
        for x in data:
            yield row(name, x.get("company_name"), x.get("title"), "; ".join(x.get("locations") or []),
                      x.get("url"), **when(x["date_posted"]), active=bool(x.get("active")), category=x.get("category") or "",
                      hint="internship" if "intern" in name else "job")


JOBRIGHT = {
    "jobright-intern":  "https://github.com/jobright-ai/2026-Engineer-Internship.git",
    "jobright-newgrad": "https://github.com/jobright-ai/2026-Engineering-New-Grad.git",
    "jobright-sw-intern":  "https://github.com/jobright-ai/2026-Software-Engineer-Internship.git",
    "jobright-sw-newgrad": "https://github.com/jobright-ai/2026-Software-Engineer-New-Grad.git",
}
ROW = re.compile(r"^\|\s*(.+?)\s*\|\s*\*\*\[(.+?)\]\((.+?)\)\*\*\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*([A-Z][a-z]{2} \d{1,2})\s*\|\s*$")
CO = re.compile(r"\*\*\[(.+?)\]\(")

def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout

def src_jobright(stats, since):
    """The README shows only the newest ~100 rows, so read every commit since
    `since`. One `git log -p` per repo: added lines are new postings."""
    for name, url in editions(JOBRIGHT, dt.date.today()).items():
        repo = CACHE / name
        if not repo.exists():
            try:
                subprocess.run(["git", "clone", "-q", "--single-branch", f"--shallow-since={since}", url, str(repo)], check=True)
            except subprocess.CalledProcessError:        # for example a new list with nothing in it yet
                print(f"  {name}: could not clone", file=sys.stderr)
                stats[name] = "unavailable"
                continue
        else:
            subprocess.run(["git", "-C", str(repo), "pull", "-q", f"--shallow-since={since}"], check=False)
        # streamed: the full history diff is hundreds of MB
        proc = subprocess.Popen(["git", "-C", str(repo), "log", "--reverse", "-p", "--unified=5000",   # the whole list, so every "↳" row has its company above it
                                 "--format=@@C %cI", "--", "README.md"],
                                stdout=subprocess.PIPE, text=True, errors="replace")
        commit_day, commit_time, company, n, seen, first = None, None, "", 0, set(), {}
        for line in proc.stdout:
            line = line.rstrip("\n")
            if line.startswith("@@C "):
                commit_time = line[4:]; commit_day = commit_time[:10]; n += 1; continue
            if not line or line[0] not in "+ ":      # skip removed lines and headers
                continue
            if line[0] == " ":                       # an unchanged row: only its company is needed
                if line.startswith(" | **["):
                    c = CO.search(line)
                    company = c.group(1) if c else company
                continue
            m = ROW.match(line[1:])
            if not m:
                continue
            c = CO.search(m.group(1))
            company = c.group(1) if c else company   # "↳" rows reuse the company above
            url_ = m.group(3).split("?")[0]
            seen.add(url_)                           # a row listed again later comes back with its newer date
            d = dt.datetime.strptime(f"{m.group(6)} {commit_day[:4]}", "%b %d %Y").date()
            if d > dt.date.fromisoformat(commit_day) + dt.timedelta(days=2):   # Dec row seen in a Jan commit
                d = d.replace(year=d.year - 1)
            # The oldest commit in the clone adds rows that were already there, so its time says nothing.
            time_ = first.setdefault((url_, d), {} if n == 1 else seen_at(commit_time, d.isoformat()))
            yield row(name, company, m.group(2), m.group(4), url_, d.isoformat(), **time_,
                      active=None, hint="internship" if "intern" in name else "job")
        proc.wait()
        stats[name] = len(seen); stats[name + " commits"] = n


# ----------------------------------------------------------- live sources ---
def src_greenhouse(co):
    d = json.loads(http(f"https://boards-api.greenhouse.io/v1/boards/{co['id']}/jobs"))
    for j in d["jobs"]:
        yield row("greenhouse", co["name"], j["title"], (j.get("location") or {}).get("name"),
                  j["absolute_url"], **(when(j["first_published"]) if j.get("first_published") else {"posted": (j.get("updated_at") or "")[:10]}), active=True)

def src_lever(co):
    for j in json.loads(http(f"https://api.lever.co/v0/postings/{co['id']}?mode=json")):
        yield row("lever", co["name"], j["text"], (j.get("categories") or {}).get("location"),
                  j["hostedUrl"], **when(j["createdAt"] / 1000), active=True)

def src_ashby(co):
    for j in json.loads(http(f"https://api.ashbyhq.com/posting-api/job-board/{co['id']}")).get("jobs", []):
        if j.get("isListed") is False:
            continue
        # Every place the job is offered, so one with a US office is not lost because London is listed first.
        places = [j.get("location")] + [s.get("location") for s in j.get("secondaryLocations") or []]
        country = ((j.get("address") or {}).get("postalAddress") or {}).get("addressCountry") or ""
        yield row("ashby", co["name"], j["title"], "; ".join(p for p in places + [country] if p),
                  j["jobUrl"], **when(j.get("publishedAt")), active=True)

def src_smartrecruiters(co):
    off = 0
    while True:
        d = json.loads(http(f"https://api.smartrecruiters.com/v1/companies/{co['id']}/postings?limit=100&offset={off}&country=us"))
        for j in d["content"]:
            loc = j.get("location") or {}
            yield row("smartrecruiters", co["name"], j["name"], f"{loc.get('city','')}, {loc.get('region','')}",
                      f"https://jobs.smartrecruiters.com/{co['id']}/{j['id']}", **when(j.get("releasedDate")), active=True)
        off += 100
        if off >= d.get("totalFound", 0):
            break
        time.sleep(0.5)

REL = re.compile(r"posted (today|yesterday|(\d+)\+? days? ago)", re.I)
def src_workday(co, today):
    """co['id'] = 'tenant|wdN|site', e.g. 'kiewit|wd1|Kiewit'. Searches a few
    civil terms instead of paging every job the company has."""
    tenant, wd, site = co["id"].split("|")
    base = f"https://{tenant}.{wd}.myworkdayjobs.com"
    seen = set()
    for term in ("civil", "structural", "geotechnical", "transportation", "water resources", "construction intern"):
        off = 0
        while off < 200:
            d = json.loads(http(f"{base}/wday/cxs/{tenant}/{site}/jobs",
                                data={"appliedFacets": {}, "limit": 20, "offset": off, "searchText": term}))
            posts = d.get("jobPostings") or []
            for j in posts:
                p = j.get("externalPath", "")
                if p in seen:
                    continue
                seen.add(p)
                m = REL.search(j.get("postedOn", "") or "")
                ago = 0 if not m or m.group(1).lower() == "today" else 1 if m.group(1).lower() == "yesterday" else int(m.group(2))
                # Workday lists only say "Posted 30+ Days Ago"; that date is a floor, flagged below.
                yield row("workday", co["name"], j.get("title"), j.get("locationsText"), f"{base}/{site}{p}",
                          (today - dt.timedelta(days=ago)).isoformat(), active=True,
                          date_approx="30+" in (j.get("postedOn") or ""))
            off += 20
            if off >= d.get("total", 0) or not posts:
                break
            time.sleep(0.5)

def src_usajobs(today, since):
    key, email = os.environ.get("USAJOBS_KEY"), os.environ.get("USAJOBS_EMAIL")
    if not key:
        print("  usajobs: skipped (set USAJOBS_KEY and USAJOBS_EMAIL; free at developer.usajobs.gov)", file=sys.stderr)
        return
    days = min(60, (today - since).days)        # API accepts DatePosted 0-60
    # 0810 civil engineering, 0819 environmental engineering, 0899 engineering student trainee
    for series in ("0810", "0819", "0899"):
        page = 1
        while True:
            q = urllib.parse.urlencode({"JobCategoryCode": series, "DatePosted": days, "ResultsPerPage": 500, "Page": page})
            d = json.loads(http("https://data.usajobs.gov/api/search?" + q,
                                headers={"Host": "data.usajobs.gov", "User-Agent": email, "Authorization-Key": key}))
            res = d["SearchResult"]
            for it in res["SearchResultItems"]:
                o = it["MatchedObjectDescriptor"]
                title = o["PositionTitle"] if series != "0810" or "civil" in o["PositionTitle"].lower() else o["PositionTitle"] + " (Civil Engineering series)"
                yield row("usajobs", o["OrganizationName"], title, o.get("PositionLocationDisplay"),
                          o["PositionURI"], o["PublicationStartDate"][:10], active=True,
                          closes=o.get("ApplicationCloseDate", "")[:10])
            if page >= int(res.get("UserArea", {}).get("NumberOfPages", 1) or 1):
                break
            page += 1

LIVE = {"greenhouse": src_greenhouse, "ashby": src_ashby, "lever": src_lever, "smartrecruiters": src_smartrecruiters}

def src_live(stats, today, since):
    cfg = json.loads((HERE / "sources.json").read_text())
    ai = json.loads((HERE / "ai_companies.json").read_text())["companies"]      # AI companies keep their board in their own file
    for co in cfg["companies"] + [{"name": c["name"], **c["board"]} for c in ai if c.get("board")]:
        try:
            rows = list(src_workday(co, today) if co["ats"] == "workday" else LIVE[co["ats"]](co))
            stats[f"{co['ats']}:{co['name']}"] = len(rows)
            yield from rows
        except Exception as e:                    # one dead board must not stop the run
            stats[f"{co['ats']}:{co['name']}"] = f"FAILED {type(e).__name__}: {e}"
        time.sleep(1)
    rows = list(src_usajobs(today, since)); stats["usajobs"] = len(rows); yield from rows


# ------------------------------------------------------------------- main ---
def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()

def run(since, live=False, today=None, include_senior=False, all_countries=False, majors=("civil",), keep_rejected=False):
    """One pass over every source; each posting is tested against every requested major."""
    today = today or dt.date.today()
    CACHE.mkdir(exist_ok=True)
    stats, raw = {}, 0
    kept = {m: [] for m in majors}; seen = {m: {} for m in majors}; rejected = {m: [] for m in majors}
    sources = [src_simplify(stats), src_jobright(stats, since.isoformat())]
    if live:
        sources.append(src_live(stats, today, since))
    for src in sources:
        for r0 in src:
            raw += 1
            if not r0["posted"] or r0["posted"] < since.isoformat():
                continue
            if not all_countries and (NON_US.search(r0["location"]) or (r0["location"] and not US.search(r0["location"]))):
                continue
            k = (norm(r0["company"]), norm(r0["title"]), norm(r0["location"])[:40])
            for major in majors:
                c = classify(r0["title"], r0["company"], major, r0.get("category", ""))
                if not c or (c[1] == "job" and r0.get("hint") != "internship" and not include_senior and not entry_level(r0["title"], major)):
                    if keep_rejected:
                        rejected[major].append(r0)
                    continue
                r = dict(r0); r["subfield"], r["kind"] = c
                if r["kind"] == "job" and r.get("hint") == "internship":
                    r["kind"] = "internship"          # the list it came from is internships only
                # 'check' = the title alone does not prove the field
                r["confidence"] = "check" if (r["subfield"].startswith(("engineering role at", "hardware (Simplify", "software (Simplify"))
                                              or (major == "chemical" and r["subfield"] == "process engineering"
                                                  and not CHEM_EMPLOYERS.search(r["company"]))) else "high"
                if k in seen[major]:                  # same posting from two sources
                    o = seen[major][k]
                    o["also_in"] = sorted(set(o.get("also_in", [])) | {r["source"]})
                    if r.get("active") is not None and o.get("active") is None:
                        o["active"] = r["active"]
                    if r["posted"] > o["posted"]:        # listed again later: still open, so keep the newer date
                        o["posted"] = r["posted"]; o["url"] = r["url"]
                        for key in ("at", "at_approx"):              # the time belongs to that date
                            o.pop(key, None)
                            if key in r:
                                o[key] = r[key]
                    elif r["posted"] == o["posted"] and "at" in r and ("at" not in o or (o.get("at_approx") and not r.get("at_approx"))):
                        o["at"] = r["at"]                            # same day, and this source knows the time better
                        o.pop("at_approx", None)
                        if r.get("at_approx"):
                            o["at_approx"] = True
                    continue
                seen[major][k] = r; kept[major].append(r)
    for m in majors:
        kept[m].sort(key=lambda r: (r["posted"], r.get("at", ""), r["company"]), reverse=True)
    return kept, rejected, raw, stats

def main():
    from collections import Counter
    ap = argparse.ArgumentParser()
    ap.add_argument("--major", default="civil", help="one major, a comma list, or 'all': " + ", ".join(sorted(MAJORS)))
    ap.add_argument("--since", default=(dt.date.today() - dt.timedelta(days=92)).isoformat())
    ap.add_argument("--live", action="store_true", help="also query company boards in sources.json and USAJOBS")
    ap.add_argument("--include-senior", action="store_true")
    ap.add_argument("--all-countries", action="store_true", help="default keeps US postings only")
    ap.add_argument("--out", default="out")
    a = ap.parse_args()
    majors = sorted(MAJORS) if a.major == "all" else a.major.split(",")
    t0 = time.time()
    kept, rejected, raw, stats = run(dt.date.fromisoformat(a.since), a.live, include_senior=a.include_senior,
                                     all_countries=a.all_countries, majors=majors, keep_rejected=len(majors) == 1)
    out = HERE / a.out; out.mkdir(exist_ok=True)
    cols = ["posted", "at", "at_approx", "kind", "subfield", "confidence", "company", "title", "location", "url", "source", "active", "also_in", "closes", "date_approx"]
    print(f"scanned {raw:,} postings in {time.time()-t0:.1f}s since {a.since}")
    for k, v in stats.items():
        print(f"  {k}: {v}")
    for m in majors:
        rows = kept[m]
        with open(out / f"{m}_listings.csv", "w", newline="") as f:
            w = csv.DictWriter(f, cols, extrasaction="ignore"); w.writeheader(); w.writerows(rows)
        (out / f"{m}_listings.json").write_text(json.dumps(rows))
        if len(majors) == 1:
            (out / f"{m}_rejected.json").write_text(json.dumps(rejected[m]))
        print(f"{m}: kept {len(rows):,}  kind={dict(Counter(r['kind'] for r in rows))}  confidence={dict(Counter(r['confidence'] for r in rows))}")
        print("   subfields:", dict(Counter(r["subfield"] for r in rows).most_common()))

if __name__ == "__main__":
    main()
