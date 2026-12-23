#!/usr/bin/env python3
"""Generator of Just Relax and Haiku: reads `haikus/` and writes the catalog the web loads."""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from seasons import CUTS, TIME_ZONE, Season

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Problem:
    """Why a file is left out of the web, told to its author in Spanish."""

    path: str
    message: str

    def __str__(self) -> str:
        return f"{self.path}: {self.message}"


class InvalidHaiku(Exception):
    pass


def read_season(year: str, folder: str, current: Season) -> Season:
    season = Season.from_folders(year, folder)
    if season is None:
        folders = [cut.season for cut in CUTS]
        raise InvalidHaiku(
            f"«{year}/{folder}» no es ninguna estación. La carpeta es un año de cuatro cifras "
            f"y, dentro, {', '.join(folders[:-1])} o {folders[-1]}."
        )
    if season > current:
        raise InvalidHaiku(f"«{season.name}» todavía no ha empezado.")
    return season


def has_text(line: str) -> bool:
    """Whether there is something to read, beyond spaces and invisible characters."""
    return any(not char.isspace() and unicodedata.category(char) not in ("Cc", "Cf") for char in line)


def read_verses(path: Path) -> list[str]:
    """The three verses of a file, untouched except for the blank lines around them."""
    try:
        # utf-8-sig drops the BOM that some Windows editors write before the first verse.
        lines = path.read_text(encoding="utf-8-sig").split("\n")
    except UnicodeDecodeError:
        raise InvalidHaiku("El archivo no está en UTF-8. Guárdalo con esa codificación.") from None
    while lines and not has_text(lines[0]):
        lines.pop(0)
    while lines and not has_text(lines[-1]):
        lines.pop()
    if len(lines) == 3 and all(map(has_text, lines)):
        return lines
    if not lines:
        found = "está vacío"
    elif all(map(has_text, lines)):
        found = f"tiene {len(lines)}"
    else:
        found = "tiene líneas en blanco entre ellos"
    raise InvalidHaiku(f"Un haiku son tres versos con texto, uno por línea, y este archivo {found}.")


def positions(root: Path, *options: str) -> dict[str, int]:
    """Position in the history of the commit that added each haiku, from the oldest up.

    A single pass follows the files that only change their name. `git log --follow` on each
    file would not do: it takes a haiku that resembles an older one for a copy of it.
    """
    log = subprocess.run(
        ["git", "log", *options, "--reverse", "-M100%", "-z", "--name-status", "--format=%x1e", "--", "haikus"],
        cwd=root,
        capture_output=True,
        encoding="utf-8",
        errors="surrogateescape",
    )
    found: dict[str, int] = {}
    # Without a repository or commits there is no output, and every haiku ties.
    for position, commit in enumerate(log.stdout.split("\x1e")):
        fields = iter(commit.strip("\0\n").split("\0"))
        for status in fields:
            if status.startswith("R"):
                old, new = next(fields), next(fields)
                found[new] = found.pop(old, position)
            elif status:
                path = next(fields)
                if status == "A":
                    found[path] = position
    return found


def last_arrived_first(root: Path) -> list[Path]:
    """Every file of a haiku, by its arrival to the main branch."""
    # A Pull Request arrives when it is merged. What one merge brings keeps its own order:
    # after a `git pull`, that can be everything the others left in the meantime.
    merged, written = positions(root, "--first-parent", "-m"), positions(root)

    def arrival(path: Path) -> tuple[float, float]:
        name = path.relative_to(root).as_posix()
        # A haiku without a commit is about to be the last to arrive.
        return merged.get(name, math.inf), written.get(name, math.inf)

    return sorted(sorted((root / "haikus").glob("*/*/*/*.txt")), key=arrival, reverse=True)


def build_site(root: Path, *, now: datetime | None = None) -> list[Problem]:
    """Write `web/data.json` with every valid haiku and return why the others are left out."""
    current = Season.at(now or datetime.now(timezone.utc))
    problems: list[Problem] = []
    seasons: dict[Season, list[dict]] = {}
    for path in last_arrived_first(root):
        year, folder, author = path.relative_to(root / "haikus").parts[:3]
        try:
            season = read_season(year, folder, current)
            verses = read_verses(path)
        except InvalidHaiku as error:
            problems.append(Problem(path.relative_to(root).as_posix(), str(error)))
            continue
        seasons.setdefault(season, []).append({"author": author, "verses": verses})
    catalog = {
        "timeZone": TIME_ZONE,
        "cuts": [cut._asdict() for cut in CUTS],
        "seasons": [
            {"year": season.year, "season": season.folder, "haikus": seasons[season]}
            for season in sorted(seasons, reverse=True)
        ],
    }
    web = root / "web"
    web.mkdir(exist_ok=True)
    (web / "data.json").write_text(json.dumps(catalog, ensure_ascii=False) + "\n", encoding="utf-8")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description="Genera web/data.json con los haikus de haikus/.")
    parser.add_argument("--strict", action="store_true", help="termina con error si algún haiku no es válido")
    parser.add_argument("--root", type=Path, default=ROOT, help="raíz del repositorio")
    args = parser.parse_args()
    problems = build_site(args.root)
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if args.strict and problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
