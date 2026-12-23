"""The only place that turns a date into a Year and a Season (see docs/adr/0001).

A Year goes from spring to winter and is named after the calendar year of its spring, so
the winter of 2026 starts in December 2026 and ends in March 2027.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import NamedTuple
from zoneinfo import ZoneInfo

TIME_ZONE = "Europe/Madrid"


class Cut(NamedTuple):
    """First day of a season, with its folder and the pattern of its visible name."""

    season: str
    month: int
    day: int
    name: str


# In the order of a Year. The web receives them in the catalog and works with the same data.
CUTS = (
    Cut("primavera", 3, 20, "Primavera {year}"),
    Cut("verano", 6, 21, "Verano {year}"),
    Cut("otono", 9, 22, "Otoño {year}"),
    Cut("invierno", 12, 21, "Invierno {year}–{next}"),
)
_ORDER = [cut.season for cut in CUTS]


class Season(NamedTuple):
    """A season of a given Year. Seasons compare in chronological order."""

    year: int
    index: int

    @classmethod
    def at(cls, moment: datetime) -> Season:
        """The season in progress in Madrid at that moment."""
        today = moment.astimezone(ZoneInfo(TIME_ZONE))
        started = [i for i, cut in enumerate(CUTS) if (cut.month, cut.day) <= (today.month, today.day)]
        # Before the first cut the last season of the previous Year is still going on.
        return cls(today.year, started[-1]) if started else cls(today.year - 1, len(CUTS) - 1)

    @classmethod
    def from_folders(cls, year: str, season: str) -> Season | None:
        """The season of `<year>/<season>`, or None if there is no such season."""
        if not re.fullmatch("[1-9][0-9]{3}", year) or season not in _ORDER:
            return None
        return cls(int(year), _ORDER.index(season))

    @property
    def folder(self) -> str:
        return _ORDER[self.index]

    @property
    def name(self) -> str:
        """Visible name: «Otoño 2026», «Invierno 2026–27»."""
        return CUTS[self.index].name.format(year=self.year, next=f"{(self.year + 1) % 100:02d}")
