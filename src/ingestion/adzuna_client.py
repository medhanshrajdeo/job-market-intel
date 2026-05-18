import os
import json
import time
import logging
import requests
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s — %(message)s")
logger = logging.getLogger(__name__)

APP_ID = os.getenv("ADZUNA_APP_ID")
APP_KEY = os.getenv("ADZUNA_APP_KEY")
BASE_URL = "https://api.adzuna.com/v1/api/jobs/us/search"  # append /{page} before calling
RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"

ROLES = [
    "data engineer",
    "data analyst",
    "analytics engineer",
    "MIS analyst",
]

US_STATES = [
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
    "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
    "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
    "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
    "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
]

MAX_PAGES = 20
PAGE_SIZE = 50


def _get_with_backoff(url: str, params: dict, max_retries: int = 5) -> dict:
    delay = 1
    for attempt in range(max_retries):
        try:
            resp = requests.get(url, params=params, timeout=30)
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code == 429:
                logger.warning("Rate limited (429). Waiting %ds before retry %d/%d", delay, attempt + 1, max_retries)
                time.sleep(delay)
                delay = min(delay * 2, 60)
                continue
            logger.error("Unexpected status %d for %s", resp.status_code, url)
            resp.raise_for_status()
        except requests.RequestException as exc:
            logger.error("Request error on attempt %d: %s", attempt + 1, exc)
            if attempt < max_retries - 1:
                time.sleep(delay)
                delay = min(delay * 2, 60)
            else:
                raise
    raise RuntimeError(f"Failed after {max_retries} retries: {url}")


def _parse_posting(raw: dict) -> dict:
    loc = raw.get("location", {})
    area = loc.get("area", [])
    return {
        "id": raw.get("id", ""),
        "title": raw.get("title", ""),
        "company": (raw.get("company") or {}).get("display_name", ""),
        "location_city": area[-1] if len(area) >= 1 else "",
        "location_state": area[1] if len(area) >= 2 else "",
        "salary_min": raw.get("salary_min"),
        "salary_max": raw.get("salary_max"),
        "description": raw.get("description", ""),
        "created": raw.get("created", ""),
        "redirect_url": raw.get("redirect_url", ""),
        "category": (raw.get("category") or {}).get("label", ""),
    }


def fetch_role_state(role: str, state: str) -> list[dict]:
    logger.info("Fetching role='%s' state='%s'", role, state)
    postings: list[dict] = []
    for page in range(1, MAX_PAGES + 1):
        params = {
            "app_id": APP_ID,
            "app_key": APP_KEY,
            "results_per_page": PAGE_SIZE,
            "what": role,
            "where": state,
        }
        try:
            data = _get_with_backoff(f"{BASE_URL}/{page}", params)
        except Exception as exc:
            logger.error("Giving up on role='%s' state='%s' page=%d: %s", role, state, page, exc)
            break

        results = data.get("results", [])
        if not results:
            logger.debug("No results on page %d for role='%s' state='%s' — stopping", page, role, state)
            break

        for item in results:
            postings.append(_parse_posting(item))

        logger.debug("  page %d: got %d postings (total so far: %d)", page, len(results), len(postings))

        if len(results) < PAGE_SIZE:
            break

        time.sleep(0.3)

    logger.info("Fetched %d postings for role='%s' state='%s'", len(postings), role, state)
    return postings


def fetch_all() -> list[dict]:
    if not APP_ID or not APP_KEY:
        raise EnvironmentError("ADZUNA_APP_ID and ADZUNA_APP_KEY must be set in environment")

    all_postings: list[dict] = []
    seen_ids: set[str] = set()

    for role in ROLES:
        for state in US_STATES:
            for posting in fetch_role_state(role, state):
                if posting["id"] not in seen_ids:
                    seen_ids.add(posting["id"])
                    all_postings.append(posting)

    logger.info("Total unique postings fetched: %d", len(all_postings))
    return all_postings


def save_raw(postings: list[dict]) -> Path:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    out_path = RAW_DIR / f"jobs_{timestamp}.json"
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(postings, fh, ensure_ascii=False, indent=2)
    logger.info("Saved %d postings → %s", len(postings), out_path)
    return out_path


def _test_fetch() -> None:
    """Smoke-test: fetch 10 'data engineer' jobs in Texas, print first 3. No quota impact."""
    if not APP_ID or not APP_KEY:
        raise EnvironmentError("ADZUNA_APP_ID and ADZUNA_APP_KEY must be set in environment")

    params = {
        "app_id": APP_ID,
        "app_key": APP_KEY,
        "results_per_page": 10,
        "what": "data engineer",
        "where": "texas",
    }
    logger.info("TEST MODE — fetching 10 'data engineer' jobs in Texas")
    data = _get_with_backoff(f"{BASE_URL}/1", params)
    results = data.get("results", [])
    logger.info("API returned %d result(s) total (count field: %s)", len(results), data.get("count"))

    parsed = [_parse_posting(r) for r in results]
    print("\n=== First 3 results ===\n")
    for posting in parsed[:3]:
        print(json.dumps(posting, indent=2, ensure_ascii=False))
        print()


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--test":
        _test_fetch()
    else:
        postings = fetch_all()
        save_raw(postings)
