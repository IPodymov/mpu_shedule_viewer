import argparse
import json
import os
from bisect import bisect_left
from collections import defaultdict
from datetime import date, datetime
from http.client import HTTPException
from pathlib import Path
from threading import Condition, Thread
from time import monotonic
from typing import Annotated
from zoneinfo import ZoneInfo

import uvicorn
from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse
from import_schedule import DEFAULT_OUTPUT, refresh_schedule, run


REFRESH_INTERVAL = 300
RETRY_INTERVAL = 30


class ScheduleIndex:
    def __init__(self, snapshot):
        self.lessons = defaultdict(list)
        dates = defaultdict(set)
        for week in snapshot["weeks"]:
            if week["status"] == "published":
                for lesson in week["lessons"]:
                    group, day = lesson["group"], lesson["date"]
                    self.lessons[group, day].append(lesson)
                    dates[group].add(day)

        for lessons in self.lessons.values():
            lessons.sort(
                key=lambda lesson: (
                    lesson["start"],
                    lesson["end"],
                    lesson["subgroup"] or 0,
                )
            )
        self.dates_by_group = [
            (group, sorted(days)) for group, days in sorted(dates.items())
        ]

    def groups(self, today):
        return [
            {
                "group": group,
                "suggested_date": days[min(bisect_left(days, today), len(days) - 1)],
            }
            for group, days in self.dates_by_group
        ]


def create_app(schedule_path, *, offline=False):
    app = FastAPI(title="Расписание занятий")
    condition = Condition()
    snapshot = None
    saved_index = None
    current_index = None
    freshness = "offline" if offline else "cached"
    file_version = None
    refreshing = False
    next_refresh = 0

    def load_saved_schedule():
        nonlocal snapshot, saved_index, current_index, file_version
        try:
            stat = schedule_path.stat()
            version = (stat.st_ino, stat.st_mtime_ns, stat.st_size)
            if version == file_version:
                return
            data = json.loads(schedule_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data, version = None, None
        snapshot = data
        saved_index = current_index = ScheduleIndex(data) if data is not None else None
        file_version = version

    def update_schedule():
        nonlocal snapshot, saved_index, current_index, freshness, refreshing, next_refresh
        index = saved_index
        result = "stale"
        try:
            current = refresh_schedule(schedule_path, snapshot)
            index = saved_index if current == snapshot else ScheduleIndex(current)
            result = (
                "partial"
                if any(week["status"] == "error" for week in current["weeks"])
                else "fresh"
            )
        except (OSError, HTTPException, ValueError):
            pass
        finally:
            with condition:
                if result == "fresh":
                    snapshot, saved_index = current, index
                current_index = index
                freshness = result
                interval = REFRESH_INTERVAL if result == "fresh" else RETRY_INTERVAL
                next_refresh = monotonic() + interval
                refreshing = False
                condition.notify_all()

    def load_schedule():
        nonlocal refreshing
        with condition:
            if offline:
                load_saved_schedule()
                return current_index, freshness
            if not refreshing and monotonic() >= next_refresh:
                if current_index is None:
                    load_saved_schedule()
                refreshing = True
                Thread(target=update_schedule, daemon=True).start()
            if current_index is None and refreshing:
                condition.wait_for(lambda: not refreshing)
            return current_index, freshness

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/groups")
    def groups():
        index, _ = load_schedule()
        if index is None:
            return JSONResponse({"error": "Список групп недоступен"}, status_code=503)

        today = datetime.now(ZoneInfo("Europe/Moscow")).date().isoformat()
        return JSONResponse(
            {"groups": index.groups(today)}, headers={"Cache-Control": "no-store"}
        )

    @app.get("/api/schedule")
    def schedule(
        group: Annotated[list[str] | None, Query()] = None,
        date: Annotated[list[str] | None, Query()] = None,
    ):
        status, payload = schedule_response(load_schedule, group or [], date or [])
        return JSONResponse(
            payload, status_code=status, headers={"Cache-Control": "no-store"}
        )

    return app


def schedule_response(load_schedule, groups, dates):
    try:
        if len(groups) != 1 or not groups[0] or len(dates) != 1:
            raise ValueError
        day = date.fromisoformat(dates[0]).isoformat()
        if day != dates[0]:
            raise ValueError
    except ValueError:
        return 400, {"error": "Укажите group и date в формате YYYY-MM-DD"}

    index, freshness = load_schedule()
    if index is None:
        return 503, {
            "error": "Расписание недоступно",
            "freshness": freshness,
        }
    group = groups[0]
    return 200, {
        "group": group,
        "date": day,
        "lessons": index.lessons.get((group, day), []),
        "freshness": freshness,
    }


def main():
    parser = argparse.ArgumentParser(description="API расписания")
    parser.add_argument("--data", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument(
        "--offline", action="store_true", help="Читать локальный снимок"
    )
    args = parser.parse_args()
    offline = args.offline or os.getenv("SCHEDULE_OFFLINE") == "1"
    if offline and not args.data.exists():
        run(args.data, Path(__file__).resolve().parent / "fixtures")
    uvicorn.run(create_app(args.data, offline=offline), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
