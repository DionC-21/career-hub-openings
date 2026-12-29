"""Decides which year's openings are on show. Every builder asks this file, so they all agree.

The rule: openings from a past year are archived on January 1, except December's, which stay up through January 15.
  January 1 to 15   openings from December 1 on are shown; January to November sit in archive/<year>/
  January 16 on     only this year's openings are shown; the whole past year sits in archive/<year>/

Dates are Eastern. HUB_TODAY=2027-01-16 in the environment pretends it is that day, for testing.
"""
import datetime as dt
import os
import re
from zoneinfo import ZoneInfo

GRACE_DAYS = 15        # how many days of January still show December
STARTS = {"spring": 1, "summer": 6, "fall": 9, "autumn": 9, "winter": 13}      # winter of a year can run into the next one
SEASON = re.compile(r"\b(winter|spring|summer|fall|autumn)(?:\s+of)?[\s,'-]+(20\d\d)\b|\b(20\d\d)\s+(winter|spring|summer|fall|autumn)\b", re.I)


def today():
    fake = os.environ.get("HUB_TODAY")
    return dt.date.fromisoformat(fake) if fake else dt.datetime.now(ZoneInfo("America/New_York")).date()


def floor(day):
    """The oldest posting date that may be on show."""
    if day.month == 1 and day.day <= GRACE_DAYS:
        return dt.date(day.year - 1, 12, 1)
    return dt.date(day.year, 1, 1)


def since(day, days):
    """The start of a window of so many days, cut at the year rule. ISO text."""
    return max(day - dt.timedelta(days=days), floor(day)).isoformat()


def archive_through(day):
    """The last date that belongs in the past year's archive by now: November 30 or December 31 of last year."""
    return floor(day) - dt.timedelta(days=1)


def season_over(title, day):
    """True for "Summer 2026" once that season started more than a month ago. With several seasons, the last one counts."""
    begins = []
    for a, b, c, d in SEASON.findall(title or ""):
        month, year = STARTS[(a or d).lower()], int(b or c)
        begins.append(dt.date(year + (month > 12), month if month <= 12 else 1, 1))
    return bool(begins) and max(begins) + dt.timedelta(days=31) < day
