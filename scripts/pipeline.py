"""
Pipeline Orchestrator
Runs all stages sequentially or selectively.
"""

import json
import asyncio
import logging
import argparse
from pathlib import Path

logger = logging.getLogger(__name__)

ROOT_DIR = Path(__file__).parent.parent
DATA_DIR = ROOT_DIR / "data"


async def run_pipeline(stages: list[int] | None = None, **kwargs):
    """
    Run the job application pipeline.

    Args:
        stages: List of stage numbers to run (1-6). None = all.
        **kwargs: Override settings (min_score, dry_run, headless, etc.)
    """
    if stages is None:
        stages = [1, 2, 3, 4, 5]

    min_score = kwargs.get("min_score", 7)
    dry_run = kwargs.get("dry_run", False)
    headless = kwargs.get("headless", True)
    keyword = kwargs.get("keyword")
    location = kwargs.get("location")
    hours_old = kwargs.get("hours_old", 72)

    print("\n" + "=" * 60)
    print("  Job Apply Agent — Pipeline")
    print(f"  Stages: {stages}")
    print("=" * 60 + "\n")

    # Stage 1: Discovery
    if 1 in stages:
        print("\n--- Stage 1: Job Discovery ---")
        from job_discovery import discover_jobs

        searches = None
        if keyword:
            searches = [{"keyword": keyword, "location": location or "Remote", "results": 25}]

        jobs = discover_jobs(searches=searches, hours_old=hours_old)
        print(f"  Discovered {len(jobs)} jobs\n")

    # Stage 2: Enrichment
    if 2 in stages:
        print("\n--- Stage 2: Job Enrichment ---")
        from job_enricher import enrich_all

        enriched = await enrich_all()
        enriched_count = sum(1 for j in enriched if j.get("status") == "enriched")
        print(f"  Enriched {enriched_count}/{len(enriched)} jobs\n")

    # Stage 3: Scoring
    if 3 in stages:
        print("\n--- Stage 3: AI Scoring ---")
        from job_scorer import score_all

        scored = await score_all(min_score=min_score)
        passing = sum(1 for j in scored if j.get("score", 0) >= min_score)
        print(f"  {passing} jobs scored >= {min_score}\n")

    # Stage 4: Resume Tailoring
    if 4 in stages:
        print("\n--- Stage 4: Resume Tailoring ---")
        from resume_tailor import tailor_all

        tailored = await tailor_all(output_format="both")
        print(f"  Tailored {len(tailored)} resumes\n")

    # Stage 5: Cover Letters
    if 5 in stages:
        print("\n--- Stage 5: Cover Letter Generation ---")
        from cover_letter_gen import generate_all

        covers = await generate_all()
        generated = sum(1 for c in covers if c["status"] == "generated")
        print(f"  Generated {generated} cover letters\n")

    # Stage 6: Auto-Apply
    if 6 in stages:
        print("\n--- Stage 6: Auto-Apply ---")
        from form_filler import apply_all

        results = await apply_all(dry_run=dry_run, headless=headless)
        submitted = sum(1 for r in results if r["status"] == "submitted")
        print(f"  Submitted {submitted} applications\n")

    print("\n" + "=" * 60)
    print("  Pipeline Complete!")
    print("=" * 60)

    # Print summary
    if DATA_DIR.exists():
        print("\nOutput files:")
        for f in sorted(DATA_DIR.glob("*.json")):
            print(f"  {f.name}")
    print()


def show_status():
    """Show pipeline statistics."""
    print("\n--- Pipeline Status ---\n")

    files = {
        "Discovered jobs": "jobs.json",
        "Enriched jobs": "enriched_jobs.json",
        "Scored jobs": "scored_jobs.json",
        "Qualified jobs": "qualified_jobs.json",
        "Application results": "application_results.json",
        "Outreach results": "outreach_results.json",
    }

    for label, filename in files.items():
        path = DATA_DIR / filename
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            print(f"  {label}: {len(data)} entries")
        else:
            print(f"  {label}: not yet generated")

    tailored_dir = DATA_DIR / "tailored_resumes"
    if tailored_dir.exists():
        count = len(list(tailored_dir.glob("*.json")))
        print(f"  Tailored resumes: {count}")

    cover_dir = DATA_DIR / "cover_letters"
    if cover_dir.exists():
        count = len(list(cover_dir.glob("*.txt")))
        print(f"  Cover letters: {count}")

    print()


def main():
    """CLI entry point."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    parser = argparse.ArgumentParser(
        description="Job Apply Agent — Autonomous Job Application Pipeline"
    )
    subparsers = parser.add_subparsers(dest="command")

    # Setup
    subparsers.add_parser("setup", help="First-time configuration")

    # Run pipeline
    run_parser = subparsers.add_parser("run", help="Run pipeline stages")
    run_parser.add_argument("--stages", type=str, help="Comma-separated stage numbers (e.g., 1,2,3)")
    run_parser.add_argument("--min-score", type=int, default=7, help="Minimum AI score threshold")
    run_parser.add_argument("--keyword", type=str, help="Override search keyword")
    run_parser.add_argument("--location", type=str, help="Override location")
    run_parser.add_argument("--hours", type=int, default=72, help="Max posting age in hours")

    # Apply
    apply_parser = subparsers.add_parser("apply", help="Auto-apply to qualified jobs")
    apply_parser.add_argument("--dry-run", action="store_true", help="Fill forms without submitting")
    apply_parser.add_argument("--no-headless", action="store_true", help="Show browser")
    apply_parser.add_argument("--url", type=str, help="Apply to specific URL")
    apply_parser.add_argument("--max", type=int, default=50, help="Max applications")

    # Outreach
    outreach_parser = subparsers.add_parser("outreach", help="LinkedIn outreach")
    outreach_parser.add_argument("--max", type=int, default=10, help="Max connections")

    # Status
    subparsers.add_parser("status", help="Show pipeline statistics")

    args = parser.parse_args()

    if args.command == "setup":
        from setup import setup
        setup()
    elif args.command == "run":
        stages = None
        if args.stages:
            stages = [int(s) for s in args.stages.split(",")]
        asyncio.run(run_pipeline(
            stages=stages,
            min_score=args.min_score,
            keyword=args.keyword,
            location=args.location,
            hours_old=args.hours,
        ))
    elif args.command == "apply":
        if args.url:
            from form_filler import apply_to_job, load_profile
            profile = load_profile()
            result = asyncio.run(apply_to_job(
                job={"url": args.url, "id": "manual", "title": "Manual", "company": "Manual"},
                profile=profile,
                dry_run=args.dry_run,
                headless=not args.no_headless,
            ))
            print(f"Result: {result['status']}")
        else:
            asyncio.run(run_pipeline(
                stages=[6],
                dry_run=args.dry_run,
                headless=not args.no_headless,
            ))
    elif args.command == "outreach":
        from linkedin_outreach import outreach_for_jobs
        asyncio.run(outreach_for_jobs(max_connections=args.max))
    elif args.command == "status":
        show_status()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
