import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from unittest.mock import patch

from fastapi.testclient import TestClient
from import_schedule import SOURCE, run, split_lesson
from server import REFRESH_INTERVAL, RETRY_INTERVAL, create_app

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


class ScheduleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        data = Path(directory.name) / "schedule.json"
        cls.reports = run(data, FIXTURES)
        cls.app = staticmethod(create_app(data, offline=True))

    def schedule(self, group, day):
        with TestClient(self.app) as client:
            response = client.get(
                "/api/schedule", params={"group": group, "date": str(day)}
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        return response.json()["lessons"]

    def test_group_catalog_uses_published_lessons(self):
        with TestClient(self.app) as client:
            response = client.get("/api/groups")
        self.assertEqual(response.status_code, 200)
        groups = {
            option["group"]: option["suggested_date"]
            for option in response.json()["groups"]
        }
        self.assertIn("261-31/81", groups)
        self.assertNotIn("261-31", groups)
        self.assertTrue(self.schedule("261-12", groups["261-12"]))
        self.assertLess(groups["261-12"], "2026-11-16")

    def test_exact_column_and_empty_cell_on_first_page(self):
        day = "2026-09-28"
        first_group = self.schedule("261-11", day)
        self.assertTrue(first_group)
        self.assertEqual(first_group[0]["subject"], "Литература")
        self.assertEqual(first_group[0]["start"], "10:20")
        self.assertTrue(all(lesson["group"] == "261-11" for lesson in first_group))
        self.assertFalse(any(lesson["start"] == "08:30" for lesson in first_group))

        second_group = self.schedule("261-12", day)
        self.assertEqual(
            [
                second_group[0][field]
                for field in ("group", "start", "end", "subject", "room")
            ],
            ["261-12", "08:30", "10:10", "География", "214"],
        )
        self.assertEqual(second_group[0]["source_url"], SOURCE + "5.1.pdf")

    def test_compound_group_remains_intact(self):
        self.assertTrue(self.schedule("261-31/81", date(2026, 9, 28)))
        self.assertEqual(self.schedule("261-31", date(2026, 9, 28)), [])

    def test_discovery_and_period_mismatch_hold(self):
        self.assertEqual([report["week"] for report in self.reports], [5, 12])
        week = self.reports[1]
        self.assertEqual(week["status"], "review")
        self.assertEqual(
            week["link_period"], {"start": "2025-11-16", "end": "2025-11-21"}
        )
        self.assertEqual(
            week["pdf_period"], {"start": "2026-11-16", "end": "2026-11-21"}
        )
        self.assertIn({"code": "period_mismatch"}, week["warnings"])
        self.assertTrue(week["lessons"])
        lesson = week["lessons"][0]
        self.assertEqual(self.schedule(lesson["group"], lesson["date"]), [])

    def test_online_refresh_uses_snapshot_while_source_is_checked(self):
        html = (FIXTURES / "index.html").read_bytes()
        updated_html = html.replace(b"28.09-03.10.2026", b"28.09-03.10.2025")

        with TemporaryDirectory() as directory:
            app = create_app(Path(directory) / "schedule.json")

            def request():
                with TestClient(app) as client:
                    response = client.get(
                        "/api/schedule",
                        params={"group": "261-12", "date": "2026-09-28"},
                    )
                self.assertEqual(response.status_code, 200)
                return response.json()

            def source(url):
                return pages[url], url

            pages = {
                SOURCE: html,
                SOURCE + "5.1.pdf": (FIXTURES / "5.1.pdf").read_bytes(),
                SOURCE + "12.1.pdf": (FIXTURES / "12.1.pdf").read_bytes(),
            }
            now = 0
            started = Event()
            release = Event()
            threads = []

            def create_thread(**kwargs):
                thread = Thread(**kwargs)
                threads.append(thread)
                return thread

            def finish_refresh():
                threads[-1].join(timeout=5)
                self.assertFalse(threads[-1].is_alive())

            with (
                patch("server.monotonic", side_effect=lambda: now),
                patch("server.Thread", side_effect=create_thread),
                patch("import_schedule.fetch", side_effect=source) as fetch,
            ):
                first = request()
                self.assertEqual(first["freshness"], "fresh")
                self.assertEqual(first["lessons"][0]["subject"], "География")
                self.assertEqual(request(), first)
                self.assertEqual(fetch.call_count, 3)

                pages[SOURCE] = updated_html
                now += REFRESH_INTERVAL

                def blocked_source(url):
                    if url == SOURCE:
                        started.set()
                        if not release.wait(timeout=5):
                            raise OSError("Timed out waiting to release source")
                    return source(url)

                fetch.side_effect = blocked_source
                try:
                    self.assertEqual(request(), first)
                    self.assertTrue(started.wait(timeout=5))
                    with TestClient(app) as client:
                        self.assertEqual(client.get("/api/groups").status_code, 200)
                    self.assertEqual(request(), first)
                    self.assertEqual(len(threads), 2)
                finally:
                    release.set()
                    finish_refresh()

                second = request()
                self.assertEqual(second["freshness"], "fresh")
                self.assertEqual(second["lessons"], [])
                self.assertEqual(fetch.call_count, 6)

                del pages[SOURCE + "12.1.pdf"]
                pages[SOURCE] = html

                def partially_available(url):
                    if url not in pages:
                        raise OSError("PDF unavailable")
                    return source(url)

                now += REFRESH_INTERVAL
                fetch.side_effect = partially_available
                self.assertEqual(request(), second)
                finish_refresh()
                partial = request()
                self.assertEqual(partial["freshness"], "partial")
                self.assertEqual(partial["lessons"][0]["subject"], "География")

                now += RETRY_INTERVAL
                fetch.side_effect = OSError("Site unavailable")
                self.assertEqual(request(), partial)
                finish_refresh()
                stale = request()
                self.assertEqual(stale["freshness"], "stale")
                self.assertEqual(stale["lessons"], [])
                self.assertEqual(fetch.call_count, 10)

    def test_subgroups_and_ambiguous_cells(self):
        lessons = split_lesson(
            "Информ.-2пг.Щербакова Е.Н. 222\nИн.язык-1пг.Егорычева А.А. 319"
        )
        self.assertEqual(
            [(lesson["subgroup"], lesson["room"]) for lesson in lessons],
            [(2, "222"), (1, "319")],
        )
        self.assertTrue(
            any("Маковкина" in issue["raw"] for issue in self.reports[0]["issues"])
        )


if __name__ == "__main__":
    unittest.main()
