"""Tests of the bot, from the outside: an issue and its context go in, the file, the status and the message come out."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from build_site import build_site  # noqa: E402
from leave_haiku import Issue, Result, leave_haiku  # noqa: E402

FORM = (ROOT / ".github" / "ISSUE_TEMPLATE" / "dejar-haiku.yml").read_text(encoding="utf-8")
LABELS = re.findall(r"^ +label: (.+)$", FORM, flags=re.MULTILINE)
WORKFLOW = (ROOT / ".github" / "workflows" / "leave-haiku.yml").read_text(encoding="utf-8")
WINTER_2026 = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)
FROST = ["Primera helada.", "El gato busca el sol", "en otra silla."]


def issue_body(verses: list[str], season: str = "") -> str:
    """The text GitHub writes in the issue from the real form."""
    values = [*verses, season or "_No response_"]
    return "\n\n".join(f"### {label}\n\n{value}" for label, value in zip(LABELS, values, strict=True))


class BotTestCase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def leave(
        self,
        verses: list[str] = FROST,
        season: str = "",
        *,
        body: str | None = None,
        login: str = "ana",
        association: str = "COLLABORATOR",
        approver_permission: str = "",
        opened_at: datetime = WINTER_2026,
        now: datetime = WINTER_2026,
    ) -> Result:
        issue = Issue(
            number=12,
            state="open",
            body=issue_body(verses, season) if body is None else body,
            login=login,
            association=association,
            opened_at=opened_at,
            approver_permission=approver_permission,
        )
        return leave_haiku(issue, self.root, now=now)

    def files(self) -> dict[str, str]:
        """What there is under `haikus/`, by path."""
        found = sorted(path for path in (self.root / "haikus").rglob("*") if path.is_file())
        return {path.relative_to(self.root).as_posix(): path.read_bytes().decode("utf-8") for path in found}


class PublishedTest(BotTestCase):
    def test_a_haiku_goes_to_its_season_and_the_answer_links_to_it(self) -> None:
        result = self.leave(FROST, "Otoño 2026")

        self.assertEqual(result.status, "published")
        self.assertEqual(result.path, "haikus/2026/otono/ana/primera-helada.txt")
        self.assertEqual(self.files(), {result.path: "Primera helada.\nEl gato busca el sol\nen otra silla.\n"})
        self.assertIn("Otoño 2026", result.message)
        self.assertIn(
            "https://alfocal.github.io/just-relax-and-haiku/#/2026/otono/ana/primera-helada", result.message
        )


class DefaultSeasonTest(BotTestCase):
    """Without a season, the one in progress in Madrid when the issue was opened."""

    def assert_default(self, opened_at: str, folder: str) -> None:
        later = datetime(2027, 7, 1, tzinfo=timezone.utc)
        result = self.leave(opened_at=datetime.fromisoformat(opened_at), now=later)
        self.assertEqual((result.status, result.path), ("published", f"haikus/{folder}/ana/primera-helada.txt"))

    def test_19_march_is_still_winter_although_it_is_processed_later(self) -> None:
        self.assert_default("2027-03-19T12:00:00Z", "2026/invierno")

    def test_20_march_is_spring(self) -> None:
        self.assert_default("2027-03-20T12:00:00Z", "2027/primavera")

    def test_20_december_is_still_autumn(self) -> None:
        self.assert_default("2026-12-20T12:00:00Z", "2026/otono")

    def test_21_december_is_winter(self) -> None:
        self.assert_default("2026-12-21T12:00:00Z", "2026/invierno")

    def test_31_december_belongs_to_the_winter_that_starts(self) -> None:
        self.assert_default("2026-12-31T12:00:00Z", "2026/invierno")

    def test_1_january_belongs_to_the_winter_of_the_previous_year(self) -> None:
        self.assert_default("2027-01-01T12:00:00Z", "2026/invierno")

    def test_the_day_changes_at_midnight_in_madrid_not_in_utc(self) -> None:
        self.assert_default("2027-03-19T23:00:00Z", "2027/primavera")


class FileNameTest(BotTestCase):
    """The file is named after the first verse."""

    def assert_name(self, first: str, name: str) -> None:
        result = self.leave([first, "dos", "tres"])
        self.assertEqual(result.path, f"haikus/2026/invierno/ana/{name}.txt")

    def test_accents_and_signs_do_not_reach_the_name(self) -> None:
        self.assert_name("¿Añoró «ÉL» la pingüina—azul?", "anoro-el-la-pinguina-azul")

    def test_a_first_verse_without_latin_letters_is_named_haiku(self) -> None:
        self.assert_name("雪が降る", "haiku")

    def test_a_very_long_verse_still_makes_a_file(self) -> None:
        self.assert_name("nieve " * 100, "nieve-nieve-nieve-nieve-nieve-nieve-nieve-nieve-nieve-nieve")

    def test_a_first_verse_that_looks_like_a_path_stays_in_the_folder_of_its_author(self) -> None:
        self.assert_name("../../../.github/workflows/x.yml", "github-workflows-x-yml")

    def test_a_name_already_taken_gets_a_number(self) -> None:
        paths = [self.leave(["Nieve", "dos", last]).path for last in ("a", "b", "c")]

        self.assertEqual([Path(path).name for path in paths], ["nieve.txt", "nieve-2.txt", "nieve-3.txt"])
        self.assertEqual(list(self.files().values()), ["Nieve\ndos\nb\n", "Nieve\ndos\nc\n", "Nieve\ndos\na\n"])

    def test_haikus_without_latin_letters_are_numbered_too(self) -> None:
        paths = [self.leave(["雪", "二", "三"]).path for _ in range(2)]

        self.assertEqual([Path(path).name for path in paths], ["haiku.txt", "haiku-2.txt"])


class NeedsFixTest(BotTestCase):
    """Nothing is written and the answer says what to correct."""

    def assert_needs_fix(self, result: Result, *expected: str) -> None:
        self.assertEqual((result.status, result.path), ("needs-fix", ""))
        self.assertEqual(self.files(), {})
        for text in (*expected, "Edita esta issue"):
            self.assertIn(text, result.message)

    def test_a_missing_verse_is_named(self) -> None:
        for position, name in enumerate(("primer", "segundo", "tercer")):
            for empty in ("", "   ", "\u200b", "_No response_"):
                with self.subTest(verse=name, value=empty):
                    verses = [*FROST]
                    verses[position] = empty
                    self.assert_needs_fix(self.leave(verses), f"Falta el {name} verso.")

    def test_a_season_that_does_not_exist_is_explained_with_examples(self) -> None:
        for season in ("Navidad 2026", "Otoño", "2026", "Invierno 2026–28", "Invierno 2026", "Otoño 0026", "Otoño 20266"):
            with self.subTest(season=season):
                self.assert_needs_fix(self.leave(FROST, season), "«Otoño 2026»", "«Invierno 2026–27»")

    def test_an_empty_season_is_offered_as_the_one_when_the_issue_was_opened(self) -> None:
        self.assert_needs_fix(self.leave(FROST, "Navidad"), "deja el campo vacío si es la del día en que abriste esta issue")

    def test_a_future_season_is_rejected_by_its_name(self) -> None:
        for season in ("Primavera 2027", "Invierno 2027–28"):
            with self.subTest(season=season):
                self.assert_needs_fix(self.leave(FROST, season), f"«{season}» todavía no ha empezado")

    def test_every_problem_is_told_at_once(self) -> None:
        result = self.leave(["", "dos", ""], "Verano 2030")

        self.assert_needs_fix(result, "primer verso", "tercer verso", "«Verano 2030»")

    def test_an_issue_without_the_fields_of_the_form_asks_for_them(self) -> None:
        form = issue_body(FROST, "Otoño 2026")
        for body in ("", "hola", form.replace("### Segundo verso", ""), form.replace("gato busca", "gato\nbusca")):
            with self.subTest(body=body):
                self.assert_needs_fix(self.leave(body=body), "### Primer verso", "### Estación", "una sola línea")

    def test_correcting_the_issue_leaves_the_haiku(self) -> None:
        self.assert_needs_fix(self.leave(["Primera helada.", "", "en otra silla."]))

        self.assertEqual(self.leave().status, "published")


class SeasonNameTest(BotTestCase):
    def test_the_season_can_be_typed_without_much_care(self) -> None:
        for season, folder in (
            ("otono 2026", "2026/otono"),
            ("  OTOÑO  2026 ", "2026/otono"),
            ("Oton\u0303o 2026", "2026/otono"),
            ("invierno 2025-26", "2025/invierno"),
            ("Invierno 2025/26", "2025/invierno"),
            ("Invierno 1999–00", "1999/invierno"),
            ("Verano 1987", "1987/verano"),
        ):
            with self.subTest(season=season):
                self.assertIn(f"/{folder}/", f"/{self.leave(FROST, season).path}")

    def test_the_season_in_progress_is_not_a_future_one(self) -> None:
        self.assertEqual(self.leave(FROST, "Invierno 2026–27").path, "haikus/2026/invierno/ana/primera-helada.txt")


class PendingTest(BotTestCase):
    def test_nothing_is_published_for_someone_who_is_not_a_collaborator(self) -> None:
        for association in ("NONE", "CONTRIBUTOR", "FIRST_TIMER", "FIRST_TIME_CONTRIBUTOR", "MANNEQUIN", ""):
            with self.subTest(association=association):
                result = self.leave(association=association)
                self.assertEqual((result.status, result.path), ("pending", ""))
                self.assertEqual(self.files(), {})

    def test_the_answer_thanks_the_author_and_says_it_is_pending(self) -> None:
        result = self.leave(association="NONE")

        self.assertIn("Gracias", result.message)
        self.assertIn("pendiente", result.message)
        self.assertNotIn("corregir", result.message)

    def test_the_answer_says_also_what_to_correct(self) -> None:
        for body, expected in (
            (issue_body(["", "dos", "tres"], "Verano 2030"), ("Falta el primer verso.", "«Verano 2030»")),
            ("hola", ("### Primer verso", "una sola línea")),
        ):
            with self.subTest(body=body):
                result = self.leave(body=body, association="NONE")
                self.assertEqual((result.status, result.path), ("pending", ""))
                for text in ("Gracias", "pendiente", *expected, "Edita esta issue"):
                    self.assertIn(text, result.message)

    def test_the_workflow_recognizes_the_answer_so_as_not_to_repeat_it(self) -> None:
        for verses in (FROST, ["", "", ""]):
            marks = re.findall("<!-- .+? -->", self.leave(verses, association="NONE").message)
            self.assertEqual(len(marks), 1)
            self.assertIn(f'contains("{marks[0]}")', WORKFLOW)

        self.assertNotIn("<!--", self.leave().message)

    def test_the_owner_and_the_members_are_collaborators_too(self) -> None:
        for association in ("OWNER", "MEMBER", "COLLABORATOR"):
            with self.subTest(association=association):
                self.assertEqual(self.leave(association=association).status, "published")


class ApprovalTest(BotTestCase):
    """Someone has just put the label `aceptado` on the issue of `eva`, who is not a collaborator."""

    def approve(self, permission: str = "admin", **context) -> Result:
        return self.leave(**{"login": "eva", "association": "NONE", "approver_permission": permission} | context)

    def test_whoever_can_write_leaves_the_haiku_in_the_name_of_its_author(self) -> None:
        for permission in ("admin", "write"):
            with self.subTest(permission=permission):
                result = self.approve(permission, verses=[permission, "dos", "tres"])
                self.assertEqual(result.status, "published")
                self.assertEqual(result.path, f"haikus/2026/invierno/eva/{permission}.txt")
                self.assertEqual(self.files()[result.path], f"{permission}\ndos\ntres\n")
                self.assertIn(f"#/2026/invierno/eva/{permission}", result.message)

    def test_the_label_does_nothing_from_someone_who_cannot_write(self) -> None:
        for permission in ("read", "none", "triage"):
            for association in ("NONE", "COLLABORATOR"):
                with self.subTest(permission=permission, association=association):
                    result = self.approve(permission, association=association)
                    self.assertEqual(result, Result("ignored"))
                    self.assertEqual(self.files(), {})

    def test_a_haiku_that_is_not_valid_is_explained_and_has_to_be_approved_again(self) -> None:
        result = self.approve(verses=["uno", "", "tres"])

        self.assertEqual((result.status, result.path), ("needs-fix", ""))
        self.assertEqual(self.files(), {})
        for text in ("Falta el segundo verso.", "Edita esta issue", "aprobar"):
            self.assertIn(text, result.message)
        self.assertNotIn("vuelvo a intentarlo", result.message)

    def test_a_late_approval_does_not_change_the_season(self) -> None:
        opened_at = datetime(2027, 3, 19, 12, 0, tzinfo=timezone.utc)
        approved_at = datetime(2027, 3, 22, 12, 0, tzinfo=timezone.utc)

        pending = self.leave(login="eva", association="NONE", opened_at=opened_at, now=opened_at)
        self.assertEqual((pending.status, self.files()), ("pending", {}))

        result = self.approve(opened_at=opened_at, now=approved_at)
        self.assertEqual((result.status, result.path), ("published", "haikus/2026/invierno/eva/primera-helada.txt"))


class AnyTextTest(BotTestCase):
    """The text of an issue is only ever text: it ends up in the file as it was written, and nowhere else."""

    def assert_untouched(self, *verses: str) -> None:
        result = self.leave([*verses])

        self.assertEqual(result.status, "published", result.message)
        self.assertEqual(self.files()[result.path], "".join(f"{verse}\n" for verse in verses))
        self.assertEqual(build_site(self.root, now=WINTER_2026), [])

    def test_verses_that_look_like_markdown(self) -> None:
        self.assert_untouched("# nieve *sal* _mar_", "- [x] ~~frío~~ `luz`", "> 1. <b>fin</b> &amp; ![](x)")
        self.assert_untouched("---", "```", "| a | b |")

    def test_verses_that_look_like_the_form(self) -> None:
        self.assert_untouched("### Segundo verso", "### Tercer verso", "### Estación")
        self.assert_untouched("### Primer verso", "### Primer verso", "### Primer verso")

    def test_verses_that_look_like_code(self) -> None:
        self.assert_untouched("$(touch /tmp/x) `id`", "'; rm -rf / #", '"$GITHUB_TOKEN" ${{ secrets.X }}')
        self.assert_untouched("::set-output name=status::published", "EOF", "\\n %0A \\x00")

    def test_spaces_inside_and_around_the_verses(self) -> None:
        self.assert_untouched("  nieve   y", "\tsal ", "\u3000雪")

    def test_an_issue_edited_on_windows(self) -> None:
        result = self.leave(body=issue_body(FROST, "Otoño 2026").replace("\n", "\r\n") + "\r\n")

        self.assertEqual(self.files(), {result.path: "\n".join(FROST) + "\n"})

    def test_blank_lines_left_while_editing_do_not_matter(self) -> None:
        result = self.leave(body="\n" + issue_body(FROST, "Otoño 2026").replace("\n\n", "\n \n\n") + "\n\n")
        self.assertEqual(self.files(), {result.path: "\n".join(FROST) + "\n"})

        result = self.leave(body=issue_body(FROST, "Verano 2026").replace("\n\n", "\n"))
        self.assertEqual(result.path, "haikus/2026/verano/ana/primera-helada.txt")

    def test_the_answer_never_repeats_what_someone_wrote(self) -> None:
        for result in (self.leave(["@alguien", "dos", "tres"]), self.leave(["@alguien", "", "tres"], "@alguien 2026")):
            self.assertNotIn("@alguien", result.message)


class CommandTest(BotTestCase):
    """What the workflow runs: the issue as the GitHub API gives it, and the result as JSON."""

    def run_command(self, *options: str, **changes: object) -> dict:
        issue = {
            "number": 12,
            "state": "open",
            "body": issue_body(FROST),
            "user": {"login": "ana"},
            "author_association": "COLLABORATOR",
            "created_at": "2020-08-02T10:00:00Z",
        }
        file = self.root / "issue.json"
        file.write_text(json.dumps(issue | changes), encoding="utf-8")
        command = [sys.executable, str(ROOT / "scripts" / "leave_haiku.py"), "--root", str(self.root), str(file), *options]
        return json.loads(subprocess.run(command, check=True, capture_output=True, encoding="utf-8").stdout)

    def test_an_open_issue_leaves_its_haiku_and_describes_the_commit(self) -> None:
        result = self.run_command()

        self.assertEqual(result["status"], "published")
        self.assertEqual(self.files(), {"haikus/2020/verano/ana/primera-helada.txt": "\n".join(FROST) + "\n"})
        self.assertIn("#/2020/verano/ana/primera-helada", result["message"])
        self.assertEqual(result["commit"], "Deja un haiku de ana en Verano 2020 (#12)")

    def commit(self, message: str) -> None:
        who = ["-c", "user.name=Prueba", "-c", "user.email=prueba@example.com", "-c", "commit.gpgsign=false"]
        for args in (["init", "-q"], ["add", "-A", "haikus"], [*who, "commit", "-q", "-m", message]):
            subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def test_a_run_that_broke_after_the_push_can_be_repeated(self) -> None:
        first = self.run_command()
        self.commit(first["commit"])

        self.assertEqual(self.run_command(), first)
        self.assertEqual(list(self.files()), [first["path"]])

    def test_only_the_same_issue_finds_its_haiku_again(self) -> None:
        self.commit(self.run_command()["commit"])

        for number in (1, 2, 112, 121):
            with self.subTest(issue=number):
                self.assertRegex(self.run_command(number=number)["path"], r"/primera-helada-\d\.txt$")

    def test_a_haiku_withdrawn_later_can_be_left_again(self) -> None:
        first = self.run_command()
        self.commit(first["commit"])
        (self.root / first["path"]).unlink()
        self.commit("Retira un haiku")

        self.assertEqual(self.run_command()["path"], first["path"])
        self.assertEqual(list(self.files()), [first["path"]])

    def test_a_closed_issue_is_not_processed_again(self) -> None:
        result = self.run_command(state="closed")

        self.assertEqual((result["status"], result["message"]), ("closed", ""))
        self.assertEqual(self.files(), {})

    def test_an_approval_needs_the_permission_of_whoever_gives_it(self) -> None:
        for permission, status in (("", "pending"), ("read", "ignored"), ("write", "published")):
            with self.subTest(permission=permission):
                result = self.run_command("--approver-permission", permission, author_association="NONE")
                self.assertEqual(result["status"], status)

    def test_an_issue_without_text_needs_a_fix(self) -> None:
        self.assertEqual(self.run_command(body=None)["status"], "needs-fix")


if __name__ == "__main__":
    unittest.main()
