"""Tests of the generator, from the outside: a folder and a moment go in, the catalog and the errors come out."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from build_site import build_site  # noqa: E402

WINTER_2026 = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)
FROST = ["Primera helada.", "El gato busca el sol", "en otra silla."]


class GeneratorTestCase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, path: str, content: str | bytes | list[str]) -> Path:
        """Write a file under `haikus/`; a list is written as one line per verse."""
        file = self.root / "haikus" / path
        file.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, list):
            content = "\n".join(content) + "\n"
        file.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
        return file

    def build(self, now: datetime = WINTER_2026) -> tuple[dict, list[str]]:
        errors = build_site(self.root, now=now)
        catalog = json.loads((self.root / "web" / "data.json").read_text(encoding="utf-8"))
        return catalog, [str(error) for error in errors]


class CatalogTest(GeneratorTestCase):
    def test_a_haiku_appears_in_its_year_and_season_with_its_author(self) -> None:
        self.write("2026/invierno/ana/primera-helada.txt", FROST)

        catalog, errors = self.build()

        self.assertEqual(errors, [])
        self.assertEqual(
            catalog["seasons"],
            [{"year": 2026, "season": "invierno", "haikus": [{"author": "ana", "verses": FROST}]}],
        )

    def test_verses_come_out_exactly_as_written(self) -> None:
        verses = ["  <b>nieve</b> &amp; *sal*", "--- ¿ya?  # sí", "雪が降る ❄️"]
        self.write("2026/invierno/ana/signos.txt", verses)

        catalog, errors = self.build()

        self.assertEqual(errors, [])
        self.assertEqual(catalog["seasons"][0]["haikus"][0]["verses"], verses)

    def test_windows_files_and_blank_lines_around_the_verses_are_fine(self) -> None:
        text = "\r\n  \r\n" + "\r\n".join(FROST) + "\r\n\r\n \r\n"
        self.write("2026/invierno/ana/windows.txt", b"\xef\xbb\xbf" + text.encode("utf-8"))

        catalog, errors = self.build()

        self.assertEqual(errors, [])
        self.assertEqual(catalog["seasons"][0]["haikus"][0]["verses"], FROST)


class ValidationTest(GeneratorTestCase):
    def assert_rejected(self, path: str, content: str | bytes | list[str], *expected: str) -> None:
        """The file is left out, the error names it and the valid haiku next to it still appears."""
        self.write("2026/invierno/leo/valido.txt", ["uno", "dos", "tres"])
        self.write(path, content)

        catalog, errors = self.build()

        self.assertEqual(len(errors), 1, errors)
        for text in (f"haikus/{path}", *expected):
            self.assertIn(text, errors[0])
        self.assertEqual(
            catalog["seasons"],
            [{"year": 2026, "season": "invierno", "haikus": [{"author": "leo", "verses": ["uno", "dos", "tres"]}]}],
        )

    def test_two_verses_are_not_a_haiku(self) -> None:
        self.assert_rejected("2026/invierno/ana/corto.txt", ["uno", "dos"], "tres versos", "tiene 2")

    def test_four_verses_are_not_a_haiku(self) -> None:
        self.assert_rejected("2026/invierno/ana/largo.txt", ["a", "b", "c", "d"], "tres versos", "tiene 4")

    def test_a_verse_without_text_is_not_a_verse(self) -> None:
        self.assert_rejected("2026/invierno/ana/hueco.txt", ["uno", "  ", "tres"], "tres versos", "en blanco")

    def test_invisible_characters_are_not_text(self) -> None:
        self.assert_rejected("2026/invierno/ana/invisible.txt", ["uno", "\u200b\u2060", "tres"], "tres versos", "en blanco")

    def test_an_empty_file_is_not_a_haiku(self) -> None:
        self.assert_rejected("2026/invierno/ana/vacio.txt", "\n\n", "tres versos", "vacío")

    def test_a_file_that_is_not_utf8_is_rejected(self) -> None:
        self.assert_rejected("2026/invierno/ana/latin1.txt", "otoño\nuno\ndos\n".encode("latin-1"), "UTF-8")

    def test_a_season_that_does_not_exist_is_rejected(self) -> None:
        for folder in ("2026/otoño", "2026/Invierno", "2026/navidad", "26/invierno", "año/invierno"):
            with self.subTest(folder=folder):
                path = self.write(f"{folder}/ana/perdido.txt", FROST)
                _, errors = self.build()
                self.assertEqual(len(errors), 1, errors)
                self.assertIn(f"haikus/{folder}/ana/perdido.txt", errors[0])
                self.assertIn("primavera, verano, otono o invierno", errors[0])
                path.unlink()

    def test_a_future_season_is_rejected_by_its_visible_name(self) -> None:
        autumn = datetime(2026, 11, 2, 12, 0, tzinfo=timezone.utc)
        for folder, name in (("2026/invierno", "Invierno 2026–27"), ("2027/otono", "Otoño 2027"), ("2099/invierno", "Invierno 2099–00")):
            with self.subTest(folder=folder):
                path = self.write(f"{folder}/ana/pronto.txt", FROST)
                catalog, errors = self.build(autumn)
                self.assertEqual(len(errors), 1, errors)
                self.assertIn(f"«{name}» todavía no ha empezado", errors[0])
                self.assertEqual(catalog["seasons"], [])
                path.unlink()


class SeasonBoundaryTest(GeneratorTestCase):
    """ADR 0001: fixed boundaries in Madrid time, and a winter that keeps the year of its spring."""

    def assert_current(self, now: str, current: str, following: str) -> None:
        """At `now`, `current` accepts haikus and the season right after it does not yet."""
        self.write(f"{current}/ana/actual.txt", FROST)
        self.write(f"{following}/ana/futuro.txt", FROST)

        catalog, errors = self.build(datetime.fromisoformat(now))

        self.assertEqual([f"{s['year']}/{s['season']}" for s in catalog["seasons"]], [current])
        self.assertEqual(len(errors), 1, errors)
        self.assertIn(f"haikus/{following}/", errors[0])

    def test_19_march_is_still_the_winter_of_the_previous_year(self) -> None:
        self.assert_current("2027-03-19T12:00:00+01:00", "2026/invierno", "2027/primavera")

    def test_20_march_starts_the_year(self) -> None:
        self.assert_current("2027-03-20T12:00:00+01:00", "2027/primavera", "2027/verano")

    def test_21_june_starts_summer(self) -> None:
        self.assert_current("2027-06-21T12:00:00+02:00", "2027/verano", "2027/otono")

    def test_22_september_starts_autumn(self) -> None:
        self.assert_current("2027-09-22T12:00:00+02:00", "2027/otono", "2027/invierno")

    def test_20_december_is_still_autumn(self) -> None:
        self.assert_current("2026-12-20T12:00:00+01:00", "2026/otono", "2026/invierno")

    def test_21_december_starts_winter(self) -> None:
        self.assert_current("2026-12-21T12:00:00+01:00", "2026/invierno", "2027/primavera")

    def test_31_december_and_1_january_share_the_same_winter(self) -> None:
        self.assert_current("2026-12-31T23:59:59+01:00", "2026/invierno", "2027/primavera")
        self.assert_current("2027-01-01T00:00:00+01:00", "2026/invierno", "2027/primavera")

    def test_the_day_changes_at_midnight_in_madrid_not_in_utc(self) -> None:
        self.assert_current("2027-03-19T22:59:59+00:00", "2026/invierno", "2027/primavera")

    def test_spring_starts_while_it_is_still_19_march_in_utc(self) -> None:
        self.assert_current("2027-03-19T23:00:00+00:00", "2027/primavera", "2027/verano")

    def test_summer_time_moves_midnight_two_hours_from_utc(self) -> None:
        self.assert_current("2027-06-20T22:00:00+00:00", "2027/verano", "2027/otono")


class SeasonOrderTest(GeneratorTestCase):
    def test_seasons_go_from_the_newest_to_the_oldest(self) -> None:
        for folder in ("2026/primavera", "2019/invierno", "2026/invierno", "2026/otono", "2025/invierno"):
            self.write(f"{folder}/ana/uno.txt", FROST)

        catalog, _ = self.build()

        self.assertEqual(
            [f"{s['year']}/{s['season']}" for s in catalog["seasons"]],
            ["2026/invierno", "2026/otono", "2026/primavera", "2025/invierno", "2019/invierno"],
        )

    def test_the_catalog_tells_the_web_when_each_season_starts(self) -> None:
        catalog, errors = self.build()

        self.assertEqual(errors, [])
        self.assertEqual(catalog["seasons"], [])
        self.assertEqual(catalog["timeZone"], "Europe/Madrid")
        self.assertEqual(
            [(c["season"], c["month"], c["day"]) for c in catalog["cuts"]],
            [("primavera", 3, 20), ("verano", 6, 21), ("otono", 9, 22), ("invierno", 12, 21)],
        )
        self.assertEqual(catalog["cuts"][2]["name"], "Otoño {year}")
        self.assertEqual(catalog["cuts"][3]["name"], "Invierno {year}–{next}")


class ArrivalOrderTest(GeneratorTestCase):
    """Inside a season, the last haiku to reach the main branch goes first."""

    def setUp(self) -> None:
        super().setUp()
        self.git("init", "-q", "-b", "main")

    def git(self, *args: str) -> None:
        who = {"NAME": "Prueba", "EMAIL": "prueba@example.com", "DATE": "2026-12-22T10:00:00Z"}
        env = {f"GIT_{role}_{key}": value for role in ("AUTHOR", "COMMITTER") for key, value in who.items()}
        env |= {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull, "PATH": os.environ["PATH"]}
        subprocess.run(["git", *args], cwd=self.root, env=env, check=True, capture_output=True)

    def commit(self) -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "cambio")

    def leave(self, name: str, *, author: str = "ana", last: str = "tres") -> None:
        self.write(f"2026/invierno/{author}/{name}.txt", ["uno", "dos", last])
        self.commit()

    def last_verses(self) -> list[str]:
        catalog, errors = self.build()
        self.assertEqual(errors, [])
        return [haiku["verses"][2] for haiku in catalog["seasons"][0]["haikus"]]

    def test_the_last_to_arrive_goes_first_whatever_its_author_or_name(self) -> None:
        self.leave("m", author="leo", last="primero")
        self.leave("z", author="ana", last="segundo")
        self.leave("a", author="zoe", last="tercero")

        self.assertEqual(self.last_verses(), ["tercero", "segundo", "primero"])

    def test_correcting_or_renaming_a_haiku_does_not_move_it(self) -> None:
        self.leave("primero", last="primero")
        self.leave("segundo", last="segundo")
        self.write("2026/invierno/ana/primero.txt", ["uno", "dos", "corregido"])
        self.commit()
        self.git("mv", "haikus/2026/invierno/ana/primero.txt", "haikus/2026/invierno/ana/año «nuevo».txt")
        self.commit()

        self.assertEqual(self.last_verses(), ["segundo", "corregido"])

    def test_a_haiku_left_again_after_being_withdrawn_arrives_again(self) -> None:
        self.leave("primero", last="primero")
        self.leave("segundo", last="segundo")
        self.git("rm", "-q", "haikus/2026/invierno/ana/primero.txt")
        self.commit()
        self.leave("primero", last="primero")

        self.assertEqual(self.last_verses(), ["primero", "segundo"])

    def test_a_pull_request_arrives_when_it_is_merged(self) -> None:
        self.leave("inicio", last="inicio")
        self.git("switch", "-q", "-c", "propuesta")
        self.leave("propuesto", last="propuesto")
        self.git("switch", "-q", "main")
        self.leave("directo", last="directo")
        self.git("merge", "-q", "--no-ff", "-m", "fusiona", "propuesta")

        self.assertEqual(self.last_verses(), ["propuesto", "directo", "inicio"])

    def test_a_pull_that_ends_in_a_merge_keeps_the_order_of_what_it_brings(self) -> None:
        self.leave("inicio", last="inicio")
        self.git("switch", "-q", "-c", "publicado")
        self.leave("m", author="ana", last="primero")
        self.leave("a", author="leo", last="segundo")
        self.leave("m", author="zoe", last="tercero")
        self.git("switch", "-q", "main")
        (self.root / "README.md").write_text("Un cambio local\n", encoding="utf-8")
        self.commit()
        self.git("merge", "-q", "--no-ff", "-m", "trae lo publicado", "publicado")

        self.assertEqual(self.last_verses(), ["tercero", "segundo", "primero", "inicio"])

    def test_a_new_haiku_does_not_take_the_place_of_a_similar_one_withdrawn_with_it(self) -> None:
        self.write("2026/invierno/ana/viejo.txt", [*FROST[:2], "retirado"])
        self.commit()
        self.leave("medio", last="medio")
        self.git("rm", "-q", "haikus/2026/invierno/ana/viejo.txt")
        self.write("2026/invierno/zoe/nuevo.txt", [*FROST[:2], "nuevo"])
        self.commit()

        self.assertEqual(self.last_verses(), ["nuevo", "medio"])

    def test_a_haiku_still_without_commit_goes_first(self) -> None:
        for last in ("una errata", "otra errata", "corregido"):
            self.leave("a", last=last)
        self.leave("m", last="guardado")
        self.write("2026/invierno/zoe/z.txt", ["uno", "dos", "sin guardar"])

        self.assertEqual(self.last_verses(), ["sin guardar", "guardado", "corregido"])


class CommandTest(GeneratorTestCase):
    def run_command(self, *args: str) -> subprocess.CompletedProcess[str]:
        command = [sys.executable, str(ROOT / "scripts" / "build_site.py"), "--root", str(self.root), *args]
        return subprocess.run(command, capture_output=True, encoding="utf-8")

    def test_strict_mode_fails_and_explains_every_problem_in_spanish(self) -> None:
        self.write("2020/verano/ana/corto.txt", ["uno", "dos"])
        self.write("9999/verano/ana/lejano.txt", FROST)

        result = self.run_command("--strict")

        self.assertEqual(result.returncode, 1)
        self.assertIn("haikus/2020/verano/ana/corto.txt: Un haiku son tres versos", result.stderr)
        self.assertIn("haikus/9999/verano/ana/lejano.txt: «Verano 9999» todavía no ha empezado.", result.stderr)

    def test_strict_mode_passes_when_every_haiku_is_valid(self) -> None:
        self.write("2020/verano/ana/primera-helada.txt", FROST)

        result = self.run_command("--strict")

        self.assertEqual((result.returncode, result.stderr), (0, ""))

    def test_without_strict_mode_the_valid_haikus_are_published(self) -> None:
        self.write("2020/verano/ana/corto.txt", ["uno", "dos"])
        self.write("2020/verano/ana/primera-helada.txt", FROST)

        result = self.run_command()

        self.assertEqual(result.returncode, 0)
        self.assertIn("corto.txt", result.stderr)
        self.assertIn(FROST[0], (self.root / "web" / "data.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
