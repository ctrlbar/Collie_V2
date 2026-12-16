"""Download every operating school from College Scorecard.

Run from collie-backend/ with your own API key (free: https://api.data.gov/signup):

    COLLEGE_SCORECARD_API_KEY=... python -m pipeline.scorecard

Writes pipeline/output/scorecard_schools.json. About 70 requests; the public
DEMO_KEY is too rate-limited for this.
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import requests

API_URL = "https://api.data.gov/ed/collegescorecard/v1/schools"
OUTPUT = Path(__file__).parent / "output" / "scorecard_schools.json"

FIELDS = {
    "id": "id",
    "school.name": "name",
    "school.alias": "alias",
    "school.city": "city",
    "school.state": "state",
    "latest.student.size": "size",
    "latest.admissions.admission_rate.overall": "admission_rate",
    "latest.admissions.sat_scores.average.overall": "sat_avg",
    "latest.admissions.act_scores.midpoint.cumulative": "act_mid",
}
PER_PAGE = 100


def fetch_page(api_key: str, page: int, session: requests.Session) -> dict:
    params = {
        "api_key": api_key,
        "school.operating": 1,
        "fields": ",".join(FIELDS),
        "per_page": PER_PAGE,
        "page": page,
    }
    for attempt in range(4):
        resp = session.get(API_URL, params=params, timeout=30)
        if resp.status_code == 200:
            return resp.json()
        if resp.status_code in (429, 500, 502, 503, 504) and attempt < 3:
            time.sleep(2 ** attempt * 5)
            continue
        break
    # Never print resp.url or raise_for_status(): the URL contains the API key.
    if resp.status_code == 403:
        sys.exit("College Scorecard rejected the API key (403). Check COLLEGE_SCORECARD_API_KEY.")
    sys.exit(f"College Scorecard request failed on page {page} (HTTP {resp.status_code}). Try again later.")


def fetch_all(api_key: str) -> list[dict]:
    schools: list[dict] = []
    with requests.Session() as session:
        first = fetch_page(api_key, 0, session)
        total = first["metadata"]["total"]
        pages = (total + PER_PAGE - 1) // PER_PAGE
        batch = first["results"]
        for page in range(pages):
            if page > 0:
                batch = fetch_page(api_key, page, session)["results"]
                time.sleep(0.2)
            schools.extend({FIELDS[k]: row.get(k) for k in FIELDS} for row in batch)
            print(f"page {page + 1}/{pages}: {len(schools)} schools", file=sys.stderr)
    return schools


def main() -> None:
    api_key = os.environ.get("COLLEGE_SCORECARD_API_KEY")
    if not api_key:
        sys.exit("Set COLLEGE_SCORECARD_API_KEY first (free key: https://api.data.gov/signup).")
    schools = fetch_all(api_key)
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps({
        "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "schools": schools,
    }, indent=1))
    print(f"Wrote {len(schools)} schools to {OUTPUT}", file=sys.stderr)


if __name__ == "__main__":
    main()
