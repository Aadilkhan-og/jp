"""
Job Discovery — Stage 1
Scrapes jobs from multiple boards using python-jobspy.
Deduplicates by URL, filters by recency, stores results.
"""

import json
import logging
import asyncio
from pathlib import Path
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent.parent / "data"
ASSETS_DIR = Path(__file__).parent.parent / "assets"


def load_searches() -> list[dict]:
    """Load search queries from assets/searches.yaml."""
    searches_path = ASSETS_DIR / "searches.yaml"
    if not searches_path.exists():
        return [{"keyword": "Software Engineer", "location": "Remote", "results": 25}]

    try:
        import yaml
        with open(searches_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        return data.get("searches", [])
    except ImportError:
        logger.warning("PyYAML not installed, using default search")
        return [{"keyword": "Software Engineer", "location": "Remote", "results": 25}]


def discover_jobs(
    searches: list[dict] | None = None,
    hours_old: int = 72,
    site_names: list[str] | None = None,
) -> list[dict]:
    """
    Discover jobs from multiple boards.

    Args:
        searches: List of search dicts with keyword, location, results.
        hours_old: Max age of job postings in hours.
        site_names: Job boards to search (default: all supported).

    Returns:
        List of deduplicated job dicts.
    """
    try:
        from jobspy import scrape_jobs
    except ImportError:
        logger.error(
            "python-jobspy not installed. Run: "
            "pip install --no-deps python-jobspy && pip install pydantic tls-client requests markdownify regex"
        )
        return []

    if searches is None:
        searches = load_searches()

    if site_names is None:
        site_names = ["indeed", "linkedin", "zip_recruiter", "glassdoor", "google"]

    all_jobs = []
    seen_urls = set()

    for search in searches:
        keyword = search.get("keyword", "Software Engineer")
        location = search.get("location", "Remote")
        results_wanted = search.get("results", 25)
        country = search.get("country", None)

        logger.info(f"Searching: '{keyword}' in '{location}' ({results_wanted} results)")

        try:
            scrape_kwargs = {
                "site_name": site_names,
                "search_term": keyword,
                "location": location,
                "results_wanted": results_wanted,
                "hours_old": hours_old,
            }
            if country:
                scrape_kwargs["country_indeed"] = country

            jobs_df = scrape_jobs(**scrape_kwargs)

            for _, row in jobs_df.iterrows():
                url = str(row.get("job_url", ""))
                if not url or url in seen_urls:
                    continue
                seen_urls.add(url)

                job = {
                    "id": f"job_{len(all_jobs)+1:04d}",
                    "title": str(row.get("title", "")),
                    "company": str(row.get("company_name", "")),
                    "location": str(row.get("location", "")),
                    "url": url,
                    "source": str(row.get("site", "")),
                    "date_posted": str(row.get("date_posted", "")),
                    "description_snippet": str(row.get("description", ""))[:500],
                    "salary_min": row.get("min_amount"),
                    "salary_max": row.get("max_amount"),
                    "discovered_at": datetime.now().isoformat(),
                    "status": "discovered",
                }
                all_jobs.append(job)

        except Exception as e:
            logger.error(f"Error searching '{keyword}': {e}")
            continue

    logger.info(f"Discovered {len(all_jobs)} unique jobs from {len(searches)} searches")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    output_path = DATA_DIR / "jobs.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(all_jobs, f, indent=2, default=str)

    logger.info(f"Saved to {output_path}")
    return all_jobs


def run():
    """CLI entry point."""
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    parser = argparse.ArgumentParser(description="Job Discovery — Stage 1")
    parser.add_argument("--hours", type=int, default=72, help="Max posting age in hours")
    parser.add_argument("--keyword", type=str, help="Override search keyword")
    parser.add_argument("--location", type=str, help="Override location")
    parser.add_argument("--results", type=int, default=25, help="Results per search")
    args = parser.parse_args()

    if args.keyword:
        searches = [{"keyword": args.keyword, "location": args.location or "Remote", "results": args.results}]
    else:
        searches = None

    jobs = discover_jobs(searches=searches, hours_old=args.hours)
    print(f"\nDiscovered {len(jobs)} jobs. Saved to data/jobs.json")


if __name__ == "__main__":
    run()
