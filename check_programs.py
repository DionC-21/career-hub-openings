"""Opens every link in company_programs.json and saves what it found in program_links.json.

    python3 check_programs.py

For each link it keeps the status, the page title and the address the site ended on. result is one of:
  ok        the page opened
  moved     the page opened, but the site sent the visitor to its front page or a login, so the program may be gone
  blocked   the site refuses scripts (401, 403, 429) or did not answer; it usually still opens in a browser
  dead      404, 410, or the address does not exist
programs.py leaves out dead links. Python 3.9+, standard library only.
"""
import concurrent.futures
import datetime
import html
import json
import pathlib
import re
import socket
import urllib.error
import urllib.request
from urllib.parse import urlparse

HERE = pathlib.Path(__file__).parent
AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
# sites that answer scripts with 404 although the page opens in a browser (checked by hand)
HIDES_FROM_SCRIPTS = ("fda.gov",)
GONE_TITLE = re.compile(r"\b(404|page not found|not found|page unavailable|no longer available)\b", re.I)


def look(url):
    request = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "text/html,*/*", "Accept-Language": "en-US,en"})
    try:
        with urllib.request.urlopen(request, timeout=25) as answer:
            body = answer.read(400_000).decode("utf-8", "replace")
            final, status = answer.geturl(), answer.status
    except urllib.error.HTTPError as err:
        hides = any(h in url.split("/")[2] for h in HIDES_FROM_SCRIPTS)
        return {"result": "dead" if err.code in (404, 410) and not hides else "blocked", "status": err.code}
    except urllib.error.URLError as err:
        gone = isinstance(err.reason, socket.gaierror)
        return {"result": "dead" if gone else "blocked", "status": str(err.reason)[:80]}
    except Exception as err:  # timeouts and odd answers
        return {"result": "blocked", "status": str(err)[:80]}
    m = re.search(r"<title[^>]*>(.*?)</title>", body, re.I | re.S)
    title = " ".join(html.unescape(m.group(1)).split())[:140] if m else ""
    asked, got = urlparse(url), urlparse(final)
    front = len(asked.path.strip("/")) > 1 and len(got.path.strip("/")) < 2
    login = re.search(r"/(login|signin|sign-in)\b", got.path) and not re.search(r"login|signin", asked.path)
    result = "dead" if GONE_TITLE.search(title) else "moved" if front or login else "ok"
    return {"result": result, "status": status, "title": title, "final": final if final != url else ""}


def main():
    rows = json.loads((HERE / "company_programs.json").read_text())["programs"]
    urls = sorted({r["url"] for r in rows})
    with concurrent.futures.ThreadPoolExecutor(12) as pool:
        found = dict(zip(urls, pool.map(look, urls)))
    (HERE / "program_links.json").write_text(json.dumps(
        {"checked": datetime.date.today().isoformat(), "links": found}, indent=1, ensure_ascii=False) + "\n")
    for want in ("dead", "moved", "blocked", "ok"):
        for url in urls:
            if found[url]["result"] == want:
                print(f"{want:8}{found[url]['status']}  {url}  |  {found[url].get('title', '')}  {found[url].get('final', '')}")


if __name__ == "__main__":
    main()
