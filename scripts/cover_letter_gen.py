"""
Cover Letter Generator — Stage 5
AI generates a targeted cover letter per job referencing specific company,
role, and how candidate experience maps to requirements.
"""

import json
import asyncio
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent.parent / "data"
ASSETS_DIR = Path(__file__).parent.parent / "assets"
OUTPUT_DIR = DATA_DIR / "cover_letters"


def load_profile() -> dict:
    """Load user profile."""
    profile_path = ASSETS_DIR / "profile.json"
    if not profile_path.exists():
        raise FileNotFoundError("assets/profile.json not found. Run setup.py first.")
    return json.loads(profile_path.read_text(encoding="utf-8"))


async def generate_cover_letter(ai_provider, job: dict, profile: dict) -> str:
    """Generate a cover letter for a specific job."""
    description = job.get("full_description", job.get("description_snippet", ""))

    prompt = f"""Write a professional cover letter for this job application.

RULES:
1. Address the hiring manager (use "Dear Hiring Manager" if name unknown)
2. 3-4 paragraphs maximum
3. Opening: Express enthusiasm for the specific role and company
4. Body: Map candidate's experience directly to job requirements (2-3 specific examples)
5. Closing: Express interest in discussing further, professional sign-off
6. Tone: Professional but not robotic. Show personality.
7. Do NOT include placeholders like [Your Name] — use the actual profile data
8. Do NOT fabricate experiences that aren't in the profile

CANDIDATE PROFILE:
- Name: {profile.get('name', 'N/A')}
- Title: {profile.get('current_title', 'N/A')}
- Experience: {profile.get('years_experience', 'N/A')} years
- Key skills: {', '.join(profile.get('skills', [])[:10])}
- Key achievements: {json.dumps(profile.get('achievements', [])[:5])}
- Email: {profile.get('email', 'N/A')}
- Phone: {profile.get('phone', 'N/A')}

JOB:
- Title: {job.get('title', 'N/A')}
- Company: {job.get('company', 'N/A')}
- Location: {job.get('location', 'N/A')}
- Description: {description[:3000]}
- Matching skills: {', '.join(job.get('matching_skills', []))}

Return ONLY the cover letter text — no JSON, no markdown, no explanation."""

    try:
        letter = await ai_provider.generate(prompt, temperature=0.7)
        return letter.strip()
    except Exception as e:
        logger.error(f"Cover letter generation failed for {job.get('title', 'Unknown')}: {e}")
        return ""


async def generate_all(jobs: list[dict] | None = None) -> list[dict]:
    """
    Generate cover letters for all qualified jobs.

    Args:
        jobs: List of qualified job dicts. If None, loads from data/qualified_jobs.json.
    """
    from ai_provider import get_provider

    if jobs is None:
        jobs_path = DATA_DIR / "qualified_jobs.json"
        if not jobs_path.exists():
            logger.error("No qualified_jobs.json found. Run job_scorer.py first.")
            return []
        jobs = json.loads(jobs_path.read_text(encoding="utf-8"))

    profile = load_profile()
    ai = get_provider()
    results = []

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    for i, job in enumerate(jobs):
        logger.info(
            f"Cover letter [{i+1}/{len(jobs)}]: {job.get('title', 'Unknown')} at {job.get('company', 'Unknown')}"
        )

        letter = await generate_cover_letter(ai, job, profile)

        if letter:
            job_id = job.get("id", f"job_{i+1:04d}")
            company = job.get("company", "unknown").replace(" ", "_").replace("/", "_")[:30]

            txt_path = OUTPUT_DIR / f"cover_{job_id}_{company}.txt"
            txt_path.write_text(letter, encoding="utf-8")

            results.append({
                "job_id": job_id,
                "title": job.get("title", ""),
                "company": job.get("company", ""),
                "cover_letter_path": str(txt_path),
                "status": "generated",
            })
        else:
            results.append({
                "job_id": job.get("id", ""),
                "title": job.get("title", ""),
                "company": job.get("company", ""),
                "status": "failed",
            })

    with open(DATA_DIR / "cover_letters_index.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    generated = sum(1 for r in results if r["status"] == "generated")
    logger.info(f"Generated {generated}/{len(results)} cover letters. Saved to {OUTPUT_DIR}")
    return results


def run():
    """CLI entry point."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    asyncio.run(generate_all())


if __name__ == "__main__":
    run()
