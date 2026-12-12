"""Resolve the existing Actions schedule or a date-bound manual recovery."""
import datetime as dt
import os
import re
import sys
from pathlib import Path


def resolve(kind, requested, digest, today):
    if kind not in ("daily", "weekly"):
        raise ValueError("unknown report type")
    if requested:
        day = dt.date.fromisoformat(requested)
        if day.isoformat() != requested or day > today or day.weekday() >= 5:
            raise ValueError("expected a past or current scheduled weekday")
        if kind == "weekly" and day.weekday() != 4:
            raise ValueError("weekly recovery requires its scheduled Friday")
        if kind == "daily" and not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("daily recovery requires the original ordered ID digest")
    else:
        day = today
    if digest and not (requested and kind == "daily"):
        raise ValueError("a batch digest requires a daily recovery date")
    if kind == "daily":
        report = f"reports/spatial-daily/{day}.md"
    else:
        year, week, _ = day.isocalendar()
        report = f"reports/weekly/{year}-W{week:02d}.md"
    return day, report


if __name__ == "__main__":
    day, report = resolve(sys.argv[1], os.getenv("REQUESTED_DATE", ""),
                          os.getenv("SPATIAL_BATCH_SHA256", ""),
                          dt.datetime.now(dt.timezone.utc).date())
    if sys.argv[1] == "weekly" and os.getenv("REQUESTED_DATE") and not Path(report).exists():
        source = Path(f"reports/spatial-daily/{day}.md")
        if not source.is_file() or "https://arxiv.org/abs/" not in source.read_text(encoding="utf-8"):
            raise SystemExit("Missing requested Friday's daily evidence")
    with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as target:
        print(f"SPATIAL_DATE={day}", file=target)
        print(f"REPORT={report}", file=target)
