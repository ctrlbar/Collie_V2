"""Collect average GPAs from CollegeData, slowly, ahead of time.

Run from collie-backend/ (needs Chrome):

    python -m pipeline.gpas --limit 20       # try a few first
    python -m pipeline.gpas                  # all colleges; takes a few hours
    python -m pipeline.gpas --refresh-days 180

Results are saved to pipeline/gpas.json after every college, so the job can be
stopped and started again. Colleges fetched within --refresh-days are skipped.
Check CollegeData's terms of use before running it.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).parent
URLS = HERE / "collegedata_urls.json"
CACHE = HERE / "gpas.json"
DELAY_SECONDS = 2  # pause between pages, to be gentle with the site


def load_cache() -> dict:
    return json.loads(CACHE.read_text()) if CACHE.exists() else {}


def save_cache(cache: dict) -> None:
    tmp = CACHE.with_suffix(".tmp")
    tmp.write_text(json.dumps(cache, indent=1, sort_keys=True))
    tmp.replace(CACHE)  # never leave a half-written file


def is_fresh(entry: dict | None, refresh_days: int) -> bool:
    if not entry:
        return False
    fetched = datetime.fromisoformat(entry["fetched_at"])
    return datetime.now(UTC) - fetched < timedelta(days=refresh_days)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--limit", type=int, help="stop after this many colleges")
    parser.add_argument("--refresh-days", type=int, default=365, help="re-fetch entries older than this")
    args = parser.parse_args()

    from pipeline.gpa_scraper import make_driver, read_gpa  # needs selenium; imported only when run

    urls: dict[str, str] = json.loads(URLS.read_text())
    cache = load_cache()
    todo = [k for k in urls if not is_fresh(cache.get(k), args.refresh_days)]
    if args.limit:
        todo = todo[: args.limit]
    print(f"{len(todo)} colleges to fetch ({len(urls) - len(todo)} already fresh)", file=sys.stderr)

    driver = make_driver()
    try:
        for i, key in enumerate(todo, 1):
            try:
                gpa = read_gpa(driver, urls[key])
                error = None
            except Exception as e:  # one bad page must not stop the run
                gpa, error = None, type(e).__name__
            cache[key] = {"gpa": gpa, "fetched_at": datetime.now(UTC).isoformat(timespec="seconds")}
            if error:
                cache[key]["error"] = error
            save_cache(cache)
            print(f"[{i}/{len(todo)}] {key}: {gpa if gpa is not None else error or 'not listed'}", file=sys.stderr)
            time.sleep(DELAY_SECONDS)
    finally:
        driver.quit()


if __name__ == "__main__":
    main()
