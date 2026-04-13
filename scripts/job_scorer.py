"""
Job Scorer — Stage 3
Uses AI to score each enriched job against the user's profile (1-10).
Only jobs above the threshold proceed to tailoring.
"""

import json
import asyncio
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent.parent / "data"
ASSETS_DIR = Path(__file__).parent.parent / "assets"


def load_profile() -> dict:
    """Load user profile from assets/profile.json."""
    profile_path = ASSETS_DIR / "profile.json"
    if not profile_path.exists():
        raise FileNotFoundError(
            "assets/profile.json not found. Run 'python scripts/setup.py' first."
        )
    return json.loads(profile_path.read_text(encoding="utf-8"))


async def score_job(ai_provider, job: dict, profile: dict) -> dict:
    """Score a single job against the user profile."""
    description = job.get("full_description", job.get("description_snippet", ""))
    if not description:
        job["score"] = 0
        job["score_reason"] = "No description available"
        return job

    prompt = f"""You are a job-fit scoring expert. Score how well this candidate matches this job on a scale of 1-10.

SCORING CRITERIA:
- 9-10: Strong match — candidate meets 80%+ of requirements, has relevant experience
- 7-8: Good match — candidate meets 60-80% of requirements, transferable skills
- 5-6: Moderate match — candidate meets some requirements, significant gaps
- 1-4: Poor match — candidate lacks most requirements

CANDIDATE PROFILE:
- Name: {profile.get('name', 'N/A')}
- Title: {profile.get('current_title', 'N/A')}
- Experience: {profile.get('years_experience', 'N/A')} years
- Skills: {', '.join(profile.get('skills', []))}
- Preferred roles: {', '.join(profile.get('preferred_roles', []))}
- Preferred locations: {', '.join(profile.get('preferred_locations', []))}

JOB POSTING:
- Title: {job.get('title', 'N/A')}
- Company: {job.get('company', 'N/A')}
- Location: {job.get('location', 'N/A')}
- Description: {description[:3000]}

Return JSON:
{{
    "score": <integer 1-10>,
    "reason": "<1-2 sentence explanation>",
    "matching_skills": ["skill1", "skill2"],
    "missing_skills": ["skill1", "skill2"],
    "recommendation": "apply" | "skip" | "maybe"
}}"""

    try:
        result = await ai_provider.generate_json(prompt)
        job["score"] = int(result.get("score", 0))
        job["score_reason"] = result.get("reason", "")
        job["matching_skills"] = result.get("matching_skills", [])
        job["missing_skills"] = result.get("missing_skills", [])
        job["recommendation"] = result.get("recommendation", "skip")
    except Exception as e:
        logger.error(f"Scoring failed for {job.get('title', 'Unknown')}: {e}")
        job["score"] = 0
        job["score_reason"] = f"Scoring error: {e}"
        job["recommendation"] = "skip"

    return job


async def score_all(
    jobs: list[dict] | None = None,
    min_score: int = 7,
    batch_size: int = 5,
) -> list[dict]:
    """
    Score all enriched jobs against user profile.

    Args:
        jobs: List of enriched job dicts. If None, loads from data/enriched_jobs.json.
        min_score: Minimum score threshold to proceed.
        batch_size: Number of concurrent scoring requests.
    """
    from ai_provider import get_provider

    if jobs is None:
        jobs_path = DATA_DIR / "enriched_jobs.json"
        if not jobs_path.exists():
            logger.error("No enriched_jobs.json found. Run job_enricher.py first.")
            return []
        jobs = json.loads(jobs_path.read_text(encoding="utf-8"))

    profile = load_profile()
    ai = get_provider()
    scored_jobs = []

    for i in range(0, len(jobs), batch_size):
        batch = jobs[i : i + batch_size]
        tasks = [score_job(ai, job, profile) for job in batch]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        for result in results:
            if isinstance(result, Exception):
                logger.error(f"Batch scoring error: {result}")
                continue
            scored_jobs.append(result)

        logger.info(f"Scored {min(i + batch_size, len(jobs))}/{len(jobs)} jobs")

    scored_jobs.sort(key=lambda j: j.get("score", 0), reverse=True)

    passing = [j for j in scored_jobs if j.get("score", 0) >= min_score]
    failing = [j for j in scored_jobs if j.get("score", 0) < min_score]

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    with open(DATA_DIR / "scored_jobs.json", "w", encoding="utf-8") as f:
        json.dump(scored_jobs, f, indent=2, default=str)

    with open(DATA_DIR / "qualified_jobs.json", "w", encoding="utf-8") as f:
        json.dump(passing, f, indent=2, default=str)

    logger.info(
        f"Scoring complete: {len(passing)} passing (>={min_score}), "
        f"{len(failing)} below threshold. Saved to data/scored_jobs.json"
    )

    return scored_jobs


def run():
    """CLI entry point."""
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    parser = argparse.ArgumentParser(description="Job Scorer — Stage 3")
    parser.add_argument("--min-score", type=int, default=7, help="Minimum score threshold")
    parser.add_argument("--batch-size", type=int, default=5, help="Concurrent scoring requests")
    args = parser.parse_args()

    asyncio.run(score_all(min_score=args.min_score, batch_size=args.batch_size))


if __name__ == "__main__":
    run()
