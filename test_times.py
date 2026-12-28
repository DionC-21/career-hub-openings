"""Checks for posting times. Run: python3 test_times.py"""
from build_feed import time_keys
from build_pages import posted_text
from scraper import seen_at, when

assert when(1798464780) == {"posted": "2026-12-28", "at": "2026-12-28T13:33Z"}
assert when(1798416000) == {"posted": "2026-12-28"}                                   # midnight UTC: only the day is known
assert when("2026-12-28T20:15:00-05:00") == {"posted": "2026-12-28", "at": "2026-12-29T01:15Z"}   # evening stays on its Eastern day
assert when("2026-07-01T12:00:00Z")["at"] == "2026-07-01T12:00Z"
assert when("2026-12-28") == {"posted": "2026-12-28"} and when(None) == {"posted": ""} and when("soon") == {"posted": "soon"}
assert seen_at("2026-12-28T13:33:10+00:00", "2026-12-28") == {"at": "2026-12-28T13:33Z", "at_approx": True}
assert seen_at("2026-12-28T13:33:10+00:00", "2026-12-26") == {}                       # listed days later: the time would mislead
assert posted_text({"posted": "2026-12-28"}) == "2026-12-28"
assert posted_text({"posted": "2026-12-28", "at": "2026-12-28T13:33Z"}) == "2026-12-28 8:33 AM"
assert posted_text({"posted": "2026-07-01", "at": "2026-07-01T16:05Z", "at_approx": True}) == "2026-07-01 ~12:05 PM"   # summer time
assert time_keys({"at": "2026-12-28T13:33Z", "at_approx": True}) == {"h": "2026-12-28T13:33Z", "ha": 1} and time_keys({}) == {}
print("ok")
