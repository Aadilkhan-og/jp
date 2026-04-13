"""
Job Enricher — Stage 2
Fetches full job descriptions using Playwright browser automation.
Extracts structured data via JSON-LD, CSS selectors, or AI fallback.
"""

import json
import asyncio
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent.parent / "data"


async def extract_jsonld(page) -> dict | None:
    """Try to extract job posting from JSON-LD structured data."""
    try:
        scripts = await page.query_selector_all('script[type="application/ld+json"]')
        for script in scripts:
            text = await script.inner_text()
            data = json.loads(text)
            if isinstance(data, list):
                for item in data:
                    if item.get("@type") == "JobPosting":
                        return item
            elif isinstance(data, dict):
                if data.get("@type") == "JobPosting":
                    return data
    except Exception as e:
        logger.debug(f"JSON-LD extraction failed: {e}")
    return None


async def extract_css(page) -> dict | None:
    """Try common CSS selectors for job descriptions."""
    selectors = [
        ".job-description",
        "#job-description",
        "[data-testid='jobDescription']",
        ".jobsearch-jobDescriptionText",
        ".description__text",
        ".show-more-less-html__markup",
        ".posting-page",
        "article",
        "[class*='description']",
        "[class*='job-details']",
    ]
    for sel in selectors:
        try:
            el = await page.query_selector(sel)
            if el:
                text = await el.inner_text()
                if len(text) > 100:
                    return {"description": text.strip(), "source": f"css:{sel}"}
        except Exception:
            continue
    return None


async def extract_with_ai(page, ai_provider) -> dict | None:
    """Use AI to extract job details from the page body text."""
    try:
        body_text = await page.inner_text("body")
        body_text = body_text[:8000]

        prompt = f"""Extract the job posting information from this page text.
Return JSON with these fields:
- title: job title
- company: company name
- description: full job description
- requirements: list of requirements
- skills: list of required skills
- experience_level: junior/mid/senior/lead
- salary_range: if mentioned
- location: job location
- remote: true/false/hybrid

Page text:
{body_text}"""

        result = await ai_provider.generate_json(prompt)
        result["source"] = "ai_extraction"
        return result
    except Exception as e:
        logger.error(f"AI extraction failed: {e}")
        return None


async def enrich_job(page, job: dict, ai_provider=None) -> dict:
    """Enrich a single job with full description."""
    url = job.get("url", "")
    if not url:
        job["status"] = "no_url"
        return job

    try:
        await page.goto(url, timeout=30000, wait_until="domcontentloaded")
        await page.wait_for_timeout(2000)

        # Tier 1: JSON-LD
        jsonld = await extract_jsonld(page)
        if jsonld:
            job["full_description"] = jsonld.get("description", "")
            job["requirements"] = jsonld.get("qualifications", "")
            job["extraction_method"] = "json-ld"
            job["status"] = "enriched"
            return job

        # Tier 2: CSS selectors
        css_data = await extract_css(page)
        if css_data:
            job["full_description"] = css_data["description"]
            job["extraction_method"] = css_data["source"]
            job["status"] = "enriched"
            return job

        # Tier 3: AI extraction
        if ai_provider:
            ai_data = await extract_with_ai(page, ai_provider)
            if ai_data:
                job["full_description"] = ai_data.get("description", "")
                job["requirements"] = ai_data.get("requirements", [])
                job["skills_required"] = ai_data.get("skills", [])
                job["experience_level"] = ai_data.get("experience_level", "")
                job["extraction_method"] = "ai"
                job["status"] = "enriched"
                return job

        # Fallback: grab body text
        body = await page.inner_text("body")
        job["full_description"] = body[:5000]
        job["extraction_method"] = "body_fallback"
        job["status"] = "partially_enriched"

    except Exception as e:
        logger.error(f"Failed to enrich {url}: {e}")
        job["status"] = "enrichment_failed"
        job["error"] = str(e)

    return job


async def enrich_all(jobs: list[dict] | None = None, use_ai: bool = True) -> list[dict]:
    """
    Enrich all discovered jobs with full descriptions.

    Args:
        jobs: List of job dicts. If None, loads from data/jobs.json.
        use_ai: Whether to use AI fallback for extraction.
    """
    from playwright.async_api import async_playwright

    if jobs is None:
        jobs_path = DATA_DIR / "jobs.json"
        if not jobs_path.exists():
            logger.error("No jobs.json found. Run job_discovery.py first.")
            return []
        jobs = json.loads(jobs_path.read_text(encoding="utf-8"))

    ai_provider = None
    if use_ai:
        try:
            from ai_provider import get_provider
            ai_provider = get_provider()
        except Exception as e:
            logger.warning(f"AI provider unavailable: {e}")

    enriched = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        )
        page = await context.new_page()

        for i, job in enumerate(jobs):
            logger.info(f"Enriching [{i+1}/{len(jobs)}]: {job.get('title', 'Unknown')} at {job.get('company', 'Unknown')}")
            enriched_job = await enrich_job(page, job, ai_provider)
            enriched.append(enriched_job)

        await browser.close()

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    output_path = DATA_DIR / "enriched_jobs.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(enriched, f, indent=2, default=str)

    enriched_count = sum(1 for j in enriched if j.get("status") == "enriched")
    logger.info(f"Enriched {enriched_count}/{len(enriched)} jobs. Saved to {output_path}")
    return enriched


def run():
    """CLI entry point."""
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    parser = argparse.ArgumentParser(description="Job Enricher — Stage 2")
    parser.add_argument("--no-ai", action="store_true", help="Disable AI fallback extraction")
    args = parser.parse_args()

    asyncio.run(enrich_all(use_ai=not args.no_ai))


if __name__ == "__main__":
    run()
