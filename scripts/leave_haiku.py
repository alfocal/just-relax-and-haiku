#!/usr/bin/env python3
"""The bot that leaves a haiku: reads the issue of the form and places its file under `haikus/`.

It never talks to GitHub. The workflow `leave-haiku.yml` brings the issue, and commits, answers,
closes and deploys with what comes out of here.
"""

from __future__ import annotations

import argparse
import itertools
import json
import re
import subprocess
import unicodedata
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from build_site import ROOT, has_text
from seasons import CUTS, Season

SITE_URL = "https://alfocal.github.io/just-relax-and-haiku/"

# The `label` of each field in .github/ISSUE_TEMPLATE/dejar-haiku.yml, in its order.
VERSES = ("Primer verso", "Segundo verso", "Tercer verso")
SEASON = "Estación"
# What GitHub writes in a field left empty.
NO_RESPONSE = "_No response_"

# How GitHub calls whoever can write in the repository.
COLLABORATORS = {"OWNER", "MEMBER", "COLLABORATOR"}
# The permissions that let someone approve the haiku of whoever is not one of them.
WRITERS = {"admin", "write"}

# Goes unseen in the answer. With it leave-haiku.yml knows that the author has been told already.
PENDING_MARK = "<!-- pending -->"

# How the commit of every haiku starts. It ends with the number of its issue.
COMMIT = "Deja un haiku de"

# Long enough for a verse, and far from the 255 bytes a file system takes.
NAME_LENGTH = 60

SHAPE = "\n\n".join(f"### {label}\n\n…" for label in (*VERSES, SEASON))
WRONG_SHAPE = (
    "No encuentro los campos del formulario. Cada uno es su título y, debajo, una sola línea:\n\n"
    f"```text\n{SHAPE}\n```"
)
UNKNOWN_SEASON = (
    "No conozco esa estación. Escríbela como «Otoño 2026» o «Invierno 2026–27», "
    "o deja el campo vacío si es la del día en que abriste esta issue."
)


@dataclass(frozen=True)
class Issue:
    number: int
    state: str
    body: str
    login: str
    association: str
    opened_at: datetime
    # The permission of whoever has just put the label that approves it. Empty if nobody has.
    approver_permission: str = ""


@dataclass(frozen=True)
class Haiku:
    verses: list[str]
    season: Season


@dataclass(frozen=True)
class Result:
    """What to do with the issue, and the answer to its author in Spanish.

    The status is `published`, `needs-fix`, `pending` (its author is not a collaborator),
    `ignored` (whoever put the label cannot approve it) or `closed` (there is nothing left to do).
    """

    status: str
    message: str = ""
    path: str = ""
    commit: str = ""


def read_fields(body: str) -> list[str] | None:
    """The line under the heading of each field, or None if the issue lost the shape of the form.

    That line can be anything, also something that looks like the heading of the next field.
    """
    lines = [line for line in re.split("\r\n?|\n", body) if line.strip()]
    headings = [f"### {label}" for label in (*VERSES, SEASON)]
    values = []
    for heading, following in itertools.zip_longest(headings, headings[1:]):
        if not lines or lines.pop(0).rstrip() != heading:
            return None
        upcoming = [line.rstrip() for line in lines[:2]]
        if upcoming[:1] in ([], [following]) and upcoming != [following, following]:
            values.append("")
        else:
            value = lines.pop(0)
            values.append("" if value.strip() == NO_RESPONSE else value)
    return None if lines else values


def slug(text: str) -> str:
    """Lowercase ASCII letters and digits joined by hyphens; empty if there are none."""
    plain = "".join(char for char in unicodedata.normalize("NFKD", text) if not unicodedata.combining(char))
    return "-".join(re.findall("[a-z0-9]+", plain.lower()))


def season_named(text: str) -> Season | None:
    """The season with that visible name, give or take capitals, accents and signs."""
    year = re.search("[0-9]{4}", text)
    for cut in CUTS if year else ():
        season = Season.from_folders(year[0], cut.season)
        if season and slug(season.name) == slug(text):
            return season
    return None


def free_file(folder: Path, first_verse: str) -> Path:
    """A file of that folder named after the first verse, with a number if the name is taken."""
    name = slug(first_verse)[:NAME_LENGTH].strip("-") or "haiku"
    file = folder / f"{name}.txt"
    for number in itertools.count(2):
        if not file.exists():
            return file
        file = folder / f"{name}-{number}.txt"


def left_before(issue: Issue, root: Path) -> Path | None:
    """The haiku this issue already left, when a run broke between the push and the end."""
    log = subprocess.run(
        ["git", "log", "-1", "--diff-filter=A", "--name-only", "--format=", f"--grep=^{COMMIT} .* (#{issue.number})$"],
        cwd=root,
        capture_output=True,
        encoding="utf-8",
    )
    path = log.stdout.strip()
    return Path(path) if path and (root / path).is_file() else None


def needs_fix(explanation: str, issue: Issue) -> Result:
    # Editing tries again only for collaborators. For the rest nobody finds out, so they have to say it.
    next_step = (
        "Edita esta issue para corregirlo y vuelvo a intentarlo."
        if issue.association in COLLABORATORS
        else "Edita esta issue para corregirlo y deja un comentario: "
        "así quien cuida este lugar sabrá que lo puede aprobar otra vez."
    )
    return Result("needs-fix", f"Todavía no he podido dejar tu haiku.\n\n{explanation}\n\n{next_step}")


def pending(explanation: str) -> Result:
    message = (
        "¡Gracias por tu haiku! Está pendiente: quien cuida este lugar lo leerá antes de que aparezca en la web. "
        "Te aviso aquí cuando esté."
    )
    if explanation:
        message += f"\n\nMientras tanto, hay algo que corregir:\n\n{explanation}\n\nEdita esta issue para corregirlo."
    return Result("pending", f"{message}\n\n{PENDING_MARK}")


def published(path: Path, issue: Issue) -> Result:
    """The answer for a haiku that is already in its place, `haikus/<year>/<season>/<author>/<name>.txt`."""
    year, folder, author, name = path.with_suffix("").parts[1:]
    season = Season.from_folders(year, folder).name
    return Result(
        "published",
        f"Tu haiku ya está en **{season}**. En un par de minutos podrás leerlo en la web:\n\n"
        f"{SITE_URL}#/{year}/{folder}/{author}/{name}",
        path.as_posix(),
        f"{COMMIT} {author} en {season} (#{issue.number})",
    )


def read_haiku(issue: Issue, now: datetime) -> tuple[Haiku | None, str]:
    """The haiku of an issue, or None and what its author has to correct."""
    fields = read_fields(issue.body)
    if fields is None:
        return None, WRONG_SHAPE
    *verses, season_name = fields
    problems = [f"Falta el {label.lower()}." for label, verse in zip(VERSES, verses) if not has_text(verse)]
    season = season_named(season_name) if has_text(season_name) else Season.at(issue.opened_at)
    if season is None:
        problems.append(UNKNOWN_SEASON)
    elif season > Season.at(now):
        problems.append(f"«{season.name}» todavía no ha empezado. Elige la estación en que lo escribiste.")
    if problems:
        return None, "\n".join(f"- {problem}" for problem in problems)
    return Haiku(verses, season), ""


def leave_haiku(issue: Issue, root: Path, *, now: datetime | None = None) -> Result:
    """Place the haiku of an issue in its season, or tell its author what is missing."""
    if issue.state != "open":
        return Result("closed")
    if issue.approver_permission and issue.approver_permission not in WRITERS:
        return Result("ignored")
    trusted = issue.association in COLLABORATORS or bool(issue.approver_permission)
    if trusted and (path := left_before(issue, root)):
        return published(path, issue)
    haiku, explanation = read_haiku(issue, now or datetime.now(timezone.utc))
    if not trusted:
        return pending(explanation)
    if haiku is None:
        return needs_fix(explanation, issue)

    folder = root / "haikus" / str(haiku.season.year) / haiku.season.folder / issue.login
    file = free_file(folder, haiku.verses[0])
    folder.mkdir(parents=True, exist_ok=True)
    file.write_text("\n".join(haiku.verses) + "\n", encoding="utf-8", newline="\n")
    return published(file.relative_to(root), issue)


def main() -> None:
    parser = argparse.ArgumentParser(description="Coloca el haiku de una issue y escribe el resultado en JSON.")
    parser.add_argument("issue", type=Path, help="archivo con la issue, como la da la API de GitHub")
    parser.add_argument("--approver-permission", default="", help="permiso de quien acaba de poner la etiqueta «aceptado»")
    parser.add_argument("--root", type=Path, default=ROOT, help="raíz del repositorio")
    args = parser.parse_args()
    data = json.loads(args.issue.read_text(encoding="utf-8"))
    issue = Issue(
        number=data["number"],
        state=data["state"],
        body=data["body"] or "",
        login=data["user"]["login"],
        association=data["author_association"],
        opened_at=datetime.fromisoformat(data["created_at"]),
        approver_permission=args.approver_permission,
    )
    print(json.dumps(asdict(leave_haiku(issue, args.root))))


if __name__ == "__main__":
    main()
