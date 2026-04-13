"""
Resume Tailor — Stage 4
AI rewrites resume per job: reorders experience, emphasizes relevant skills,
incorporates keywords. NEVER fabricates experience or skills.
"""

import json
import asyncio
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent.parent / "data"
ASSETS_DIR = Path(__file__).parent.parent / "assets"
OUTPUT_DIR = DATA_DIR / "tailored_resumes"


def load_resume() -> dict:
    """Load structured resume from assets/resume.json."""
    resume_path = ASSETS_DIR / "resume.json"
    if not resume_path.exists():
        raise FileNotFoundError(
            "assets/resume.json not found. Run 'python scripts/setup.py' first."
        )
    return json.loads(resume_path.read_text(encoding="utf-8"))


async def tailor_resume(ai_provider, job: dict, resume: dict) -> dict:
    """Tailor resume for a specific job. Returns modified resume dict."""
    description = job.get("full_description", job.get("description_snippet", ""))

    prompt = f"""You are an expert resume writer. Tailor this resume for the specific job below.

RULES:
1. NEVER fabricate experience, skills, projects, or metrics
2. NEVER add companies, roles, or achievements that don't exist in the original resume
3. You MAY reorder sections to emphasize relevant experience first
4. You MAY rephrase bullet points to use keywords from the job description
5. You MAY expand on existing experience that's relevant to the job
6. Preserve all dates, company names, and degree names exactly
7. The resume should be 1-2 pages when rendered

JOB:
- Title: {job.get('title', 'N/A')}
- Company: {job.get('company', 'N/A')}
- Description: {description[:3000]}
- Matching skills: {', '.join(job.get('matching_skills', []))}
- Missing skills: {', '.join(job.get('missing_skills', []))}

ORIGINAL RESUME:
{json.dumps(resume, indent=2)}

Return the tailored resume as JSON with the SAME structure as the original.
Add a field "tailoring_notes" explaining what you changed and why."""

    try:
        tailored = await ai_provider.generate_json(prompt)
        tailored["_tailored_for"] = {
            "job_id": job.get("id", ""),
            "title": job.get("title", ""),
            "company": job.get("company", ""),
        }
        return tailored
    except Exception as e:
        logger.error(f"Resume tailoring failed for {job.get('title', 'Unknown')}: {e}")
        resume["tailoring_notes"] = f"Tailoring failed: {e}. Using original resume."
        resume["_tailored_for"] = {
            "job_id": job.get("id", ""),
            "title": job.get("title", ""),
            "company": job.get("company", ""),
        }
        return resume


def resume_to_text(resume: dict) -> str:
    """Convert structured resume to clean text format for PDF/DOCX generation."""
    lines = []

    contact = resume.get("contact", {})
    lines.append(contact.get("name", ""))
    parts = [contact.get("email", ""), contact.get("phone", ""), contact.get("location", "")]
    lines.append(" | ".join(p for p in parts if p))
    if contact.get("linkedin"):
        lines.append(contact["linkedin"])
    lines.append("")

    if resume.get("summary"):
        lines.append("PROFESSIONAL SUMMARY")
        lines.append(resume["summary"])
        lines.append("")

    if resume.get("skills"):
        lines.append("SKILLS")
        if isinstance(resume["skills"], list):
            lines.append(", ".join(resume["skills"]))
        elif isinstance(resume["skills"], dict):
            for category, skills in resume["skills"].items():
                if isinstance(skills, list):
                    lines.append(f"{category}: {', '.join(skills)}")
                else:
                    lines.append(f"{category}: {skills}")
        lines.append("")

    if resume.get("experience"):
        lines.append("EXPERIENCE")
        for exp in resume["experience"]:
            title_line = f"{exp.get('title', '')} — {exp.get('company', '')}"
            if exp.get("dates"):
                title_line += f" ({exp['dates']})"
            lines.append(title_line)
            for bullet in exp.get("bullets", []):
                lines.append(f"  • {bullet}")
            lines.append("")

    if resume.get("education"):
        lines.append("EDUCATION")
        for edu in resume["education"]:
            edu_line = f"{edu.get('degree', '')} — {edu.get('school', '')}"
            if edu.get("year"):
                edu_line += f" ({edu['year']})"
            lines.append(edu_line)
        lines.append("")

    if resume.get("certifications"):
        lines.append("CERTIFICATIONS")
        for cert in resume["certifications"]:
            lines.append(f"  • {cert}")

    return "\n".join(lines)


async def tailor_all(
    jobs: list[dict] | None = None,
    output_format: str = "json",
) -> list[dict]:
    """
    Tailor resumes for all qualified jobs.

    Args:
        jobs: List of qualified job dicts. If None, loads from data/qualified_jobs.json.
        output_format: "json", "txt", or "both".
    """
    from ai_provider import get_provider

    if jobs is None:
        jobs_path = DATA_DIR / "qualified_jobs.json"
        if not jobs_path.exists():
            logger.error("No qualified_jobs.json found. Run job_scorer.py first.")
            return []
        jobs = json.loads(jobs_path.read_text(encoding="utf-8"))

    resume = load_resume()
    ai = get_provider()
    tailored_resumes = []

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    for i, job in enumerate(jobs):
        logger.info(
            f"Tailoring [{i+1}/{len(jobs)}]: {job.get('title', 'Unknown')} at {job.get('company', 'Unknown')}"
        )

        tailored = await tailor_resume(ai, job, resume)
        tailored_resumes.append(tailored)

        job_id = job.get("id", f"job_{i+1:04d}")
        company = job.get("company", "unknown").replace(" ", "_").replace("/", "_")[:30]

        if output_format in ("json", "both"):
            json_path = OUTPUT_DIR / f"resume_{job_id}_{company}.json"
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(tailored, f, indent=2)

        if output_format in ("txt", "both"):
            txt_path = OUTPUT_DIR / f"resume_{job_id}_{company}.txt"
            txt_path.write_text(resume_to_text(tailored), encoding="utf-8")

    logger.info(f"Tailored {len(tailored_resumes)} resumes. Saved to {OUTPUT_DIR}")
    return tailored_resumes


def run():
    """CLI entry point."""
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    parser = argparse.ArgumentParser(description="Resume Tailor — Stage 4")
    parser.add_argument("--format", choices=["json", "txt", "both"], default="both", help="Output format")
    args = parser.parse_args()

    asyncio.run(tailor_all(output_format=args.format))


if __name__ == "__main__":
    run()
