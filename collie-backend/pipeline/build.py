"""Build data/colleges.json, the file the server reads during requests.

Run from collie-backend/ after pipeline.scorecard (and, optionally, pipeline.gpas):

    python -m pipeline.build

Inputs:
    pipeline/collegedata_urls.json    the app's college list (CollegeData keys)
    pipeline/output/scorecard_schools.json   from `python -m pipeline.scorecard`
    pipeline/overrides.json           hand-checked matches: {"<key>": <id or null>}
    pipeline/gpas.json                from `python -m pipeline.gpas` (optional)

Outputs:
    data/colleges.json                one entry per CollegeData key
    pipeline/match_review.csv         matches a person should check
"""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from pipeline.match import Matcher, ScorecardSchool, split_aliases

HERE = Path(__file__).parent
URLS = HERE / "collegedata_urls.json"
SCORECARD = HERE / "output" / "scorecard_schools.json"
OVERRIDES = HERE / "overrides.json"
GPAS = HERE / "gpas.json"
REVIEW = HERE / "match_review.csv"
OUTPUT = HERE.parent / "data" / "colleges.json"


def load_schools(raw: list[dict]) -> list[ScorecardSchool]:
    return [
        ScorecardSchool(
            id=row["id"],
            name=row["name"],
            city=row.get("city"),
            state=row.get("state"),
            aliases=split_aliases(row.get("alias")),
            size=row.get("size"),
        )
        for row in raw
    ]


def build(urls: dict, scorecard: dict, overrides: dict, gpas: dict) -> tuple[dict, list]:
    raw_by_id = {row["id"]: row for row in scorecard["schools"]}
    matcher = Matcher(load_schools(scorecard["schools"]), overrides)

    colleges, review = [], []
    for key in urls:
        m = matcher.match(key)
        row = raw_by_id.get(m.school_id, {})
        gpa = gpas.get(key, {})
        colleges.append({
            "key": key,
            "id": m.school_id,
            "name": row.get("name"),
            "city": row.get("city"),
            "state": row.get("state"),
            "admission_rate": row.get("admission_rate"),
            "sat_avg": row.get("sat_avg"),
            "act_mid": row.get("act_mid"),
            "avg_gpa": gpa.get("gpa"),
            "gpa_fetched_at": gpa.get("fetched_at"),
            "match": m.method,
        })
        if m.needs_review:
            review.append([key, m.method, m.school_id or "", row.get("name") or "", row.get("state") or "", m.note])

    data = {
        "built_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "scorecard_fetched_at": scorecard.get("fetched_at"),
        "colleges": colleges,
    }
    return data, review


def main() -> None:
    if not SCORECARD.exists():
        sys.exit(f"Missing {SCORECARD}. Run `python -m pipeline.scorecard` first.")
    urls = json.loads(URLS.read_text())
    scorecard = json.loads(SCORECARD.read_text())
    overrides = json.loads(OVERRIDES.read_text()) if OVERRIDES.exists() else {}
    gpas = json.loads(GPAS.read_text()) if GPAS.exists() else {}

    data, review = build(urls, scorecard, overrides, gpas)

    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps(data, indent=1))
    with REVIEW.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["collegedata_key", "method", "scorecard_id", "scorecard_name", "state", "note"])
        writer.writerows(sorted(review, key=lambda r: (r[1], r[0])))

    methods = Counter(c["match"] for c in data["colleges"])
    with_gpa = sum(1 for c in data["colleges"] if c["avg_gpa"] is not None)
    print(f"Wrote {len(data['colleges'])} colleges to {OUTPUT}", file=sys.stderr)
    print(f"  matches: {dict(methods)}", file=sys.stderr)
    print(f"  with a collected GPA: {with_gpa}", file=sys.stderr)
    print(f"  {len(review)} to check in {REVIEW}", file=sys.stderr)


if __name__ == "__main__":
    main()
