#!/usr/bin/env python3
"""Build an iCalendar feed from MOM's consolidated public holiday dataset."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

DATASET_ID = "d_8ef23381f9417e4d4254ee8b4dcdb176"
DATASET_URL = f"https://data.gov.sg/datasets/{DATASET_ID}/view"
API_URL = "https://data.gov.sg/api/action/datastore_search"
OUTPUT = Path(__file__).resolve().parent / "singapore-public-holidays.ics"
MINIMUM_ROWS = 100  # The consolidated dataset contained 104 records in Dec 2026.


def fetch_records() -> list[dict]:
    """Read the full dataset with one HTTP request and reject truncated results."""
    query = urlencode({"resource_id": DATASET_ID, "limit": 10000})
    request = Request(f"{API_URL}?{query}", headers={"Accept": "application/json"})
    with urlopen(request, timeout=30) as response:
        payload = json.load(response)
    if not isinstance(payload, dict) or payload.get("success") is not True:
        raise ValueError("data.gov.sg did not return a successful response")
    result = payload.get("result")
    if not isinstance(result, dict) or not isinstance(result.get("records"), list):
        raise ValueError("data.gov.sg response does not contain records")
    records = result["records"]
    total = result.get("total")
    if not isinstance(total, int) or total != len(records):
        raise ValueError(f"Incomplete dataset: received {len(records)} of {total} records")
    return records


def normalise_records(records: list[dict]) -> list[tuple[date, str]]:
    """Validate the source rows without changing holiday dates or names."""
    if len(records) < MINIMUM_ROWS:
        raise ValueError(f"Only {len(records)} rows received; expected at least {MINIMUM_ROWS}")
    result: list[tuple[date, str]] = []
    seen: set[tuple[date, str]] = set()
    for index, row in enumerate(records, start=1):
        if not isinstance(row, dict):
            raise ValueError(f"Invalid row {index}")
        raw_date, raw_name = row.get("date"), row.get("holiday")
        if not isinstance(raw_date, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw_date):
            raise ValueError(f"Invalid date in row {index}: {raw_date!r}")
        if not isinstance(raw_name, str) or not raw_name.strip():
            raise ValueError(f"Missing holiday name in row {index}")
        day = date.fromisoformat(raw_date)
        name = raw_name.strip()
        if (day, name) in seen:
            raise ValueError(f"Duplicate source record: {raw_date} {name}")
        seen.add((day, name))
        result.append((day, name))
    return sorted(result, key=lambda record: (record[0], record[1]))


def rolling_window(records: list[tuple[date, str]], current_year: int) -> list[tuple[date, str]]:
    """Keep the previous, current and next Singapore calendar years."""
    selected = [(day, name) for day, name in records if current_year - 1 <= day.year <= current_year + 1]
    if not any(day.year == current_year for day, _ in selected):
        raise ValueError("Source dataset has no holidays for the current year")
    return selected


def display_name(name: str) -> str:
    """Use local terminology without changing the source name or event UID."""
    return name.removesuffix(" (Observed)") + " (In Lieu)" if name.endswith(" (Observed)") else name


def escape_text(value: str) -> str:
    return value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r\n", "\n").replace("\n", "\\n")


def fold_line(line: str) -> str:
    """Fold at 75 UTF-8 octets, per RFC 5545."""
    parts = []
    current = ""
    for character in line:
        if len((current + character).encode("utf-8")) > 75:
            parts.append(current)
            current = " " + character
        else:
            current += character
    parts.append(current)
    return "\r\n".join(parts)


def source_digest(records: list[tuple[date, str]]) -> str:
    canonical = json.dumps([(day.isoformat(), name) for day, name in records], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def render_calendar(records: list[tuple[date, str]], timestamp: str) -> str:
    digest = source_digest(records)
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Singapore Public Holidays//MOM Calendar//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:Singapore Public Holidays (MOM)",
        "X-WR-CALDESC:" + escape_text("Official MOM public holidays via data.gov.sg. Dates may be revised by MOM."),
        f"X-SOURCE-DATA-SHA256:{digest}",
    ]
    occurrence: defaultdict[tuple[int, str], int] = defaultdict(int)
    for day, name in records:
        occurrence[(day.year, name)] += 1
        sequence = occurrence[(day.year, name)]
        # Date-independent identifiers let calendar clients update moved holidays.
        key = f"{day.year}:{name}:{sequence}"
        uid = hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]
        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{uid}@sg-public-holidays.cpfan.github.io",
            f"DTSTAMP:{timestamp}",
            f"DTSTART;VALUE=DATE:{day:%Y%m%d}",
            f"DTEND;VALUE=DATE:{day + timedelta(days=1):%Y%m%d}",
            "SUMMARY:" + escape_text(display_name(name)),
            "DESCRIPTION:" + escape_text(f"Source: Ministry of Manpower (MOM) via {DATASET_URL}"),
            "STATUS:CONFIRMED",
            "TRANSP:TRANSPARENT",
            "END:VEVENT",
        ])
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold_line(line) for line in lines) + "\r\n"


def main() -> int:
    try:
        records = normalise_records(fetch_records())
        current_year = datetime.now(ZoneInfo("Asia/Singapore")).year
        records = rolling_window(records, current_year)
        digest = source_digest(records)
        if OUTPUT.exists():
            existing = re.sub(r"\n[ \t]", "", OUTPUT.read_text(encoding="utf-8"))
        else:
            existing = ""
        expected_summaries = ["SUMMARY:" + escape_text(display_name(name)) for _, name in records]
        existing_summaries = [line for line in existing.splitlines() if line.startswith("SUMMARY:")]
        if f"X-SOURCE-DATA-SHA256:{digest}" in existing and existing_summaries == expected_summaries:
            print(f"No change ({len(records)} holidays); calendar not rewritten")
            return 0
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        calendar = render_calendar(records, timestamp)
        OUTPUT.write_bytes(calendar.encode("utf-8"))
        print(f"Updated {OUTPUT.name}: {len(records)} holidays, {records[0][0]} to {records[-1][0]}")
        return 0
    except (ValueError, KeyError, OSError, HTTPError, URLError, json.JSONDecodeError) as exc:
        print(f"Calendar update failed; existing feed preserved: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
