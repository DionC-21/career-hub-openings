"""Checks for learning.py. Run: python3 test_learning.py"""
import json
import pathlib

from learning import NAMES, by_major, certificates, parse

HERE = pathlib.Path(__file__).parent
SAMPLE = """# Some list
## Contents
- [Courses](#courses)
## Courses
### Embedded Systems
- [EE319K Embedded Systems - UT Austin](http://users.ece.utexas.edu/~valvano/Volume1/)
- [YouTube](https://www.youtube.com/)
- [Lecture Notes](https://example.edu/notes.pdf)
### Machine Learning
- [CS 229](https://cs229.stanford.edu/) **Machine Learning** *Stanford*
| <a href="https://www.open.edu/openlearn/intro-electronics/" target="_blank">Introduction to Electronics</a>| Open University | Intermediate| 10 | x |
***Orbital Mechanics (MIT)*** <br />
[**Watch On YouTube**](https://youtube.com/playlist?list=abc) <br />
## License
- [MIT](https://opensource.org/licenses/MIT)
"""


def test_parse():
    src = {"repo": "someone/some-list", "majors": ["compsci"], "sections": "^Courses",
           "route": {"Embedded": ["computer", "compsci"]}}
    rows = list(parse(SAMPLE, src))
    names = [r["name"] for r in rows]
    assert names == ["EE319K Embedded Systems - UT Austin", "CS 229: Machine Learning", "Introduction to Electronics",
                     "Orbital Mechanics (MIT)"], names
    assert rows[0]["majors"] == ["computer", "compsci"] and rows[1]["majors"] == ["compsci"]
    assert rows[1]["provider"] == "Stanford" and rows[3]["provider"] == "YouTube"
    assert rows[0]["topic"] == "Embedded Systems" and rows[1]["topic"] == "Machine Learning"
    table = list(parse(SAMPLE, dict(src, columns={"provider": 1, "level": 2, "hours": 3})))
    assert table[2]["provider"] == "Open University" and table[2]["hours"] == "10"


def test_no_repeats():
    row = {"name": "A", "url": "https://x.org/a/", "topic": "T", "kind": "course", "majors": ["civil"]}
    again = dict(row, url="http://www.x.org/a")
    assert len(by_major([row, again])["civil"]) == 1


def test_seed():
    certs, checked = certificates()
    assert len(checked) == 10
    for major in NAMES:
        rows = certs[major]
        assert rows, major
        assert any(c["free"] for c in rows), f"{major} has no free certificate"
        names = [c["name"] for c in rows]
        assert len(names) == len(set(names)), major
        assert sum(1 for n in names if n.startswith("OSHA 10")) <= 1 and sum(1 for n in names if n.startswith("FE ")) <= 1, names
        frees = [c["free"] for c in rows]
        assert frees == sorted(frees, reverse=True), f"{major}: free certificates must come first"
        for c in rows:
            assert not c.get("url") or c["url"].startswith("https://"), c["name"]


def test_sources_file():
    lists = json.loads((HERE / "learning_sources.json").read_text())["lists"]
    for s in lists:
        assert s["repo"].count("/") == 1 and set(s["majors"]) <= set(NAMES), s["repo"]
        for target in (s.get("route") or {}).values():
            assert set(target) <= set(NAMES), s["repo"]


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
