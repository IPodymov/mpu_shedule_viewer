import argparse
import json
import re
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, time, timedelta
from hashlib import sha256
from http.client import HTTPException
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import unquote, urljoin, urlsplit
from urllib.request import Request, urlopen

import pdfplumber
from bs4 import BeautifulSoup
from pdfplumber.utils.exceptions import MalformedPDFException, PdfminerException

SOURCE = "https://ivanteevka.mospolytech.ru/students/timetable/"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "data" / "schedule.json"
DASHES = str.maketrans("‐‑–—−", "-----")
PERIOD = re.compile(
    r"(\d{1,2})\.(\d{1,2})(?:\.(\d{4}|\d{2}))?\s*(?:-|по)\s*"
    r"(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})(?!\d)",
    re.IGNORECASE,
)
DAY = re.compile(r"(?<!\d)(\d{1,2})\s*/\s*(\d{1,2})(?!\d)")
SLOT = re.compile(r"(\d{1,2})[.:](\d{2})-(\d{1,2})[.:](\d{2})")
GROUP = re.compile(r"\d{3}-\d{2}(?:/\d{2})*")
SUBGROUP = re.compile(
    r"(?<!\d)([1-9])\s*(?:подгрупп[аы]?|п\s*г|п(?![а-яё]))\.?", re.IGNORECASE
)
ROOM = re.compile(r"(?<![\d.])(\d{3}[А-Яа-я]?|СЗ|АЗ)\s*$", re.IGNORECASE)
TEACHER = re.compile(r"[А-ЯЁ][а-яё-]+\s+[А-ЯЁ]\.\s*[А-ЯЁ]\.?")


def clean(text):
    return " ".join(text.translate(DASHES).split())


def period(text):
    match = PERIOD.search(clean(text))
    if not match:
        return None
    d1, m1, y1, d2, m2, y2 = match.groups()
    end_year = int(y2) + (2000 if len(y2) == 2 else 0)
    start_year = int(y1) + (2000 if len(y1) == 2 else 0) if y1 else end_year
    if y1 is None and (int(m1), int(d1)) > (int(m2), int(d2)):
        start_year -= 1
    try:
        start = date(start_year, int(m1), int(d1))
        end = date(end_year, int(m2), int(d2))
    except ValueError:
        return None
    return (start, end) if start <= end else None


def as_period(value):
    return (
        dict(zip(("start", "end"), (day.isoformat() for day in value)))
        if value
        else None
    )


def discover(html, page_url=SOURCE):
    soup = BeautifulSoup(html, "html.parser")
    weeks = []
    for heading in soup.find_all(["td", "th"]):
        if clean(heading.get_text(" ", strip=True)).casefold() != "расписания занятий":
            continue
        table = heading.find_parent("table")
        if not any(
            clean(cell.get_text(" ", strip=True)).casefold() == "очная форма обучения"
            for cell in table.find_all(["td", "th"])
            if cell.find_parent("table") is table
        ):
            continue
        row = heading.find_parent("tr")
        column = sum(
            int(cell.get("colspan", 1))
            for cell in heading.previous_siblings
            if getattr(cell, "name", None) in ("td", "th")
        )
        next_row = row.find_next_sibling("tr")
        if next_row is None:
            continue
        offset = 0
        for cell in next_row.find_all(["td", "th"], recursive=False):
            offset += int(cell.get("colspan", 1))
            if offset > column:
                break
        else:
            continue
        labels = defaultdict(list)
        for link in cell.select("a[href]"):
            url = urljoin(page_url, link["href"])
            if urlsplit(url).scheme == "https" and urlsplit(url).path.lower().endswith(
                ".pdf"
            ):
                labels[url].append(link.get_text(" ", strip=True))
        for url, parts in labels.items():
            label = clean(" ".join(parts))
            match = re.match(r"(\d+)\s+неделя\b", label, re.IGNORECASE)
            if match:
                weeks.append((int(match[1]), url, label))
    if not weeks:
        raise ValueError("В блоке очного расписания не найдены ссылки на недели")
    return weeks


def split_lesson(raw):
    lines = [clean(line) for line in raw.splitlines() if clean(line)]
    marked = [index for index, line in enumerate(lines) if SUBGROUP.search(line)]
    segments = [lines]
    if len(marked) > 1:
        if marked[0] != 0:
            return []
        segments = [
            lines[start:end] for start, end in zip(marked, marked[1:] + [len(lines)])
        ]

    lessons = []
    for segment in segments:
        rooms = [match[1] for line in segment if (match := ROOM.search(line))]
        body = clean(" ".join(ROOM.sub("", line) for line in segment))
        markers = list(SUBGROUP.finditer(body))
        if len(rooms) != 1 or len(markers) > 1:
            return []
        subgroup = int(markers[0][1]) if markers else None
        teacher = TEACHER.search(body)
        if teacher and teacher.end() == len(body):
            body = body[: teacher.start()].strip()
        subject = SUBGROUP.sub("", body).strip(" .-")
        if not subject or re.search(r"(?:\b[а-яё]\s+){4}", subject, re.IGNORECASE):
            return []
        if len(segments) > 1 and (
            subgroup is None
            or any(lesson["subgroup"] == subgroup for lesson in lessons)
        ):
            return []
        lessons.append(
            {
                "subject": subject,
                "room": rooms[0],
                "subgroup": subgroup,
                "raw": "\n".join(segment),
            }
        )
    return lessons


def within(value, low, high):
    return low <= value < high


def center(box, axis):
    return (box[axis] + box[axis + 2]) / 2


def parse_table(table, page_number, pdf_period, report):
    values = table.extract()
    header = table.rows[0].cells
    groups = [
        (box, clean(value))
        for box, value in zip(header, values[0])
        if box and value and GROUP.fullmatch(clean(value))
    ]
    if not groups:
        return
    day_column, time_column = header[:2]
    first, last = pdf_period
    calendar = {
        ((first + timedelta(days=n)).day, (first + timedelta(days=n)).month): first
        + timedelta(days=n)
        for n in range((last - first).days + 1)
    }
    cells = [
        (box, value)
        for row, texts in zip(table.rows[1:], values[1:])
        for box, value in zip(row.cells, texts)
        if box and value and value.strip()
    ]
    day_cells = []
    slots = []
    for box, value in cells:
        if within(center(box, 0), day_column[0], day_column[2]):
            match = DAY.search(value)
            if match:
                day_cells.append((box, calendar.get(tuple(map(int, match.groups())))))
        elif within(center(box, 0), time_column[0], time_column[2]):
            match = SLOT.fullmatch(re.sub(r"\s+", "", value.translate(DASHES)))
            if match:
                h1, m1, h2, m2 = map(int, match.groups())
                try:
                    start, end = time(h1, m1), time(h2, m2)
                except ValueError:
                    continue
                if start < end:
                    slots.append(
                        (
                            box,
                            start.isoformat(timespec="minutes"),
                            end.isoformat(timespec="minutes"),
                        )
                    )

    for box, raw in cells:
        if box[0] < time_column[2] - 1:
            continue
        matching_groups = [
            group
            for bounds, group in groups
            if min(box[2], bounds[2]) - max(box[0], bounds[0]) > 1
        ]
        matching_slots = [
            (slot, start, end)
            for slot, start, end in slots
            if within(center(slot, 1), box[1], box[3])
        ]
        context = {
            "page": page_number,
            "groups": matching_groups,
            "raw": raw,
            "bbox": [round(value, 2) for value in box],
        }
        if len(matching_groups) != 1 or len(matching_slots) != 1:
            report["issues"].append({**context, "code": "ambiguous_cell_geometry"})
            continue
        slot, start, end = matching_slots[0]
        day = next(
            (
                day
                for bounds, day in day_cells
                if within(center(slot, 1), bounds[1], bounds[3])
            ),
            None,
        )
        if day is None:
            report["issues"].append({**context, "code": "date_outside_pdf_period"})
            continue
        context.update(date=day.isoformat(), start=start, end=end)
        lessons = split_lesson(raw)
        if not lessons:
            report["issues"].append({**context, "code": "ambiguous_lesson"})
            continue
        for lesson in lessons:
            yield {
                **lesson,
                "group": matching_groups[0],
                "date": day.isoformat(),
                "start": start,
                "end": end,
                "source_page": page_number,
                "source_url": report["source_url"],
            }


def parse_week(payload, number, url, label):
    label_period = period(label)
    report = {
        "week": number,
        "source_url": url,
        "label": label,
        "link_period": as_period(label_period),
        "pdf_period": None,
        "pages": [],
        "status": "review",
        "warnings": [],
        "issues": [],
        "lessons": [],
    }
    with pdfplumber.open(BytesIO(payload)) as document:
        page_periods = set()
        for page in document.pages:
            table = page.find_table()
            if table is None:
                report["warnings"].append(
                    {"code": "missing_table", "page": page.page_number}
                )
                continue
            left, top, right, _ = page.bbox
            title = clean(page.crop((left, top, right, table.bbox[1])).extract_text())
            pdf_period = period(title)
            report["pages"].append(
                {
                    "page": page.page_number,
                    "header": title,
                    "period": as_period(pdf_period),
                }
            )
            if pdf_period is None:
                report["warnings"].append(
                    {"code": "missing_pdf_period", "page": page.page_number}
                )
                continue
            page_periods.add(pdf_period)
            report["lessons"].extend(
                parse_table(table, page.page_number, pdf_period, report)
            )
    if len(page_periods) == 1:
        report["pdf_period"] = as_period(next(iter(page_periods)))
    elif page_periods:
        report["warnings"].append({"code": "inconsistent_pdf_periods"})
    if label_period is None:
        report["warnings"].append({"code": "missing_link_period"})
    if any(value != label_period for value in page_periods):
        report["warnings"].append({"code": "period_mismatch"})
    if not report["lessons"]:
        report["warnings"].append({"code": "no_parsed_lessons"})
    if not report["warnings"]:
        report["status"] = "published"
    return report


def fetch(url):
    request = Request(url, headers={"Cache-Control": "no-cache"})
    with urlopen(request, timeout=10) as response:
        return response.read(), response.geturl()


def import_weeks(weeks, load_pdf, cached=None):
    def load_week(week):
        number, url, label = week
        try:
            payload = load_pdf(url)
            digest = sha256(payload).hexdigest()
            previous = cached.get(week) if cached is not None else None
            if previous is not None and previous.get("pdf_sha256") == digest:
                return previous
            report = parse_week(payload, number, url, label)
            report["pdf_sha256"] = digest
            return report
        except (
            OSError,
            HTTPException,
            ValueError,
            MalformedPDFException,
            PdfminerException,
        ) as exc:
            report = {
                "week": number,
                "source_url": url,
                "label": label,
                "link_period": as_period(period(label)),
                "pdf_period": None,
                "status": "error",
                "warnings": [{"code": "import_error", "detail": str(exc)}],
                "pages": [],
                "issues": [],
                "lessons": [],
            }
        return report

    if cached is None:
        return [load_week(week) for week in weeks]
    with ThreadPoolExecutor(max_workers=8) as executor:
        return list(executor.map(load_week, weeks))


def save_snapshot(output, snapshot):
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        "w", encoding="utf-8", dir=output.parent, delete=False
    ) as temp:
        temp_path = Path(temp.name)
        try:
            json.dump(
                snapshot,
                temp,
                ensure_ascii=False,
                indent=2,
            )
            temp.close()
            temp_path.replace(output)
        finally:
            temp_path.unlink(missing_ok=True)


def refresh_schedule(output, previous=None):
    html, page_url = fetch(SOURCE)
    cached = {
        (week["week"], week["source_url"], week["label"]): week
        for week in (previous or {}).get("weeks", [])
        if week["status"] != "error"
    }
    weeks = import_weeks(discover(html, page_url), lambda url: fetch(url)[0], cached)
    snapshot = {"source": page_url, "weeks": weeks}
    if all(week["status"] != "error" for week in weeks):
        if snapshot != previous:
            save_snapshot(output, snapshot)
    return snapshot


def run(output, local=None):
    if local is None:
        html, page_url = fetch(SOURCE)
        reports = import_weeks(discover(html, page_url), lambda url: fetch(url)[0], {})
    else:
        html, page_url = (local / "index.html").read_bytes(), SOURCE
        reports = import_weeks(
            discover(html, page_url),
            lambda url: (local / unquote(Path(urlsplit(url).path).name)).read_bytes(),
        )
    for report in reports:
        warning_codes = ", ".join(warning["code"] for warning in report["warnings"])
        print(
            f"{report['week']:2}  {report['status']:9} {len(report['lessons']):4} lessons "
            f"{len(report['issues']):3} cells for review {warning_codes}"
        )
    save_snapshot(output, {"source": page_url, "weeks": reports})
    return reports


def main():
    parser = argparse.ArgumentParser(description="Импорт очного расписания")
    parser.add_argument("--local", type=Path, help="Каталог с index.html и PDF")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    reports = run(args.output, args.local)
    return int(any(report["status"] == "error" for report in reports))


if __name__ == "__main__":
    raise SystemExit(main())
