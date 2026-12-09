import argparse
import json
import os
from collections import defaultdict
from datetime import date, datetime
from http.client import HTTPException
from pathlib import Path
from threading import Lock
from typing import Annotated
from zoneinfo import ZoneInfo

import uvicorn
from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse
from import_schedule import DEFAULT_OUTPUT, refresh_schedule, run


def create_app(schedule_path, *, offline=False):
    app = FastAPI(title="Расписание занятий")
    lock = Lock()
    snapshot = None

    def load_schedule(*, refresh=True):
        nonlocal snapshot
        with lock:
            if snapshot is None or offline:
                try:
                    snapshot = json.loads(schedule_path.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    snapshot = None
            if offline:
                return snapshot, "offline"
            if snapshot is not None and not refresh:
                return snapshot, "cached"
            try:
                current = refresh_schedule(schedule_path, snapshot)
            except (OSError, HTTPException, ValueError):
                return snapshot, "stale"
            if any(week["status"] == "error" for week in current["weeks"]):
                return current, "partial"
            snapshot = current
            return snapshot, "fresh"

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/groups")
    def groups():
        current, _ = load_schedule(refresh=False)
        if current is None:
            return JSONResponse({"error": "Список групп недоступен"}, status_code=503)

        today = datetime.now(ZoneInfo("Europe/Moscow")).date().isoformat()
        dates_by_group = defaultdict(set)
        for week in current["weeks"]:
            if week["status"] == "published":
                for lesson in week["lessons"]:
                    dates_by_group[lesson["group"]].add(lesson["date"])

        options = [
            {
                "group": group,
                "suggested_date": min(
                    (day for day in dates if day >= today), default=max(dates)
                ),
            }
            for group, dates in sorted(dates_by_group.items())
        ]
        return JSONResponse({"groups": options}, headers={"Cache-Control": "no-store"})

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

    snapshot, freshness = load_schedule()
    if snapshot is None:
        return 503, {
            "error": "Расписание недоступно",
            "freshness": freshness,
        }
    group = groups[0]
    lessons = [
        lesson
        for week in snapshot["weeks"]
        if week["status"] == "published"
        for lesson in week["lessons"]
        if lesson["group"] == group and lesson["date"] == day
    ]
    lessons.sort(
        key=lambda lesson: (lesson["start"], lesson["end"], lesson["subgroup"] or 0)
    )
    return 200, {
        "group": group,
        "date": day,
        "lessons": lessons,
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
