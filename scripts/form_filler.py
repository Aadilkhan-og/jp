"""
Form Filler — Stage 6
Playwright browser automation for auto-filling job application forms.
Detects ATS type (Greenhouse, Lever, Workday, generic) and fills accordingly.
"""

import json
import asyncio
import logging
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent.parent / "data"
ASSETS_DIR = Path(__file__).parent.parent / "assets"
SCREENSHOTS_DIR = DATA_DIR / "screenshots"


def load_profile() -> dict:
    """Load user profile for form filling."""
    profile_path = ASSETS_DIR / "profile.json"
    if not profile_path.exists():
        raise FileNotFoundError("assets/profile.json not found. Run setup.py first.")
    return json.loads(profile_path.read_text(encoding="utf-8"))


def detect_ats(url: str, page_content: str = "") -> str:
    """Detect the ATS type from URL patterns and page content."""
    url_lower = url.lower()
    content_lower = page_content.lower()

    if "greenhouse.io" in url_lower or "boards.greenhouse" in url_lower:
        return "greenhouse"
    if "lever.co" in url_lower or "jobs.lever" in url_lower:
        return "lever"
    if "myworkdayjobs.com" in url_lower or "workday" in url_lower:
        return "workday"
    if "icims" in url_lower:
        return "icims"
    if "ashbyhq.com" in url_lower:
        return "ashby"
    if "smartrecruiters" in url_lower:
        return "smartrecruiters"
    if "bamboohr" in url_lower:
        return "bamboohr"

    if "greenhouse" in content_lower:
        return "greenhouse"
    if "lever" in content_lower:
        return "lever"

    return "generic"


async def fill_greenhouse(page, profile: dict, resume_path: str | None, cover_path: str | None):
    """Fill a Greenhouse application form."""
    p = profile

    field_map = {
        "#first_name": p.get("first_name", ""),
        "#last_name": p.get("last_name", ""),
        "#email": p.get("email", ""),
        "#phone": p.get("phone", ""),
        'input[name*="first_name"]': p.get("first_name", ""),
        'input[name*="last_name"]': p.get("last_name", ""),
        'input[name*="email"]': p.get("email", ""),
        'input[name*="phone"]': p.get("phone", ""),
    }

    for selector, value in field_map.items():
        if value:
            try:
                el = await page.query_selector(selector)
                if el:
                    await el.fill(value)
                    logger.debug(f"Filled {selector}")
            except Exception:
                continue

    if resume_path:
        try:
            resume_input = await page.query_selector('input[type="file"][name*="resume"]')
            if not resume_input:
                resume_input = await page.query_selector('input[type="file"]')
            if resume_input:
                await resume_input.set_input_files(resume_path)
                logger.info("Uploaded resume")
        except Exception as e:
            logger.warning(f"Resume upload failed: {e}")

    if cover_path:
        try:
            cover_input = await page.query_selector('input[type="file"][name*="cover"]')
            if cover_input:
                await cover_input.set_input_files(cover_path)
                logger.info("Uploaded cover letter")
        except Exception as e:
            logger.warning(f"Cover letter upload failed: {e}")

    if p.get("linkedin"):
        try:
            linkedin_input = await page.query_selector('input[name*="linkedin"], input[name*="LinkedIn"]')
            if linkedin_input:
                await linkedin_input.fill(p["linkedin"])
        except Exception:
            pass


async def fill_lever(page, profile: dict, resume_path: str | None, cover_path: str | None):
    """Fill a Lever application form."""
    p = profile

    field_map = {
        'input[name="name"]': f"{p.get('first_name', '')} {p.get('last_name', '')}".strip(),
        'input[name="email"]': p.get("email", ""),
        'input[name="phone"]': p.get("phone", ""),
        'input[name="org"]': p.get("current_company", ""),
        'input[name="urls[LinkedIn]"]': p.get("linkedin", ""),
        'input[name="urls[GitHub]"]': p.get("github", ""),
        'input[name="urls[Portfolio]"]': p.get("portfolio", ""),
    }

    for selector, value in field_map.items():
        if value:
            try:
                el = await page.query_selector(selector)
                if el:
                    await el.fill(value)
            except Exception:
                continue

    if resume_path:
        try:
            file_input = await page.query_selector('input[type="file"][name="resume"]')
            if not file_input:
                file_input = await page.query_selector('input[type="file"]')
            if file_input:
                await file_input.set_input_files(resume_path)
                logger.info("Uploaded resume")
        except Exception as e:
            logger.warning(f"Resume upload failed: {e}")


async def fill_generic(page, profile: dict, resume_path: str | None, cover_path: str | None):
    """Fill a generic application form using common field patterns."""
    p = profile
    full_name = f"{p.get('first_name', '')} {p.get('last_name', '')}".strip()

    name_selectors = [
        'input[name*="name" i]', 'input[id*="name" i]',
        'input[placeholder*="name" i]', 'input[aria-label*="name" i]',
    ]
    first_name_selectors = [
        'input[name*="first" i]', 'input[id*="first" i]',
        'input[placeholder*="first" i]',
    ]
    last_name_selectors = [
        'input[name*="last" i]', 'input[id*="last" i]',
        'input[placeholder*="last" i]',
    ]
    email_selectors = [
        'input[type="email"]', 'input[name*="email" i]',
        'input[id*="email" i]', 'input[placeholder*="email" i]',
    ]
    phone_selectors = [
        'input[type="tel"]', 'input[name*="phone" i]',
        'input[id*="phone" i]', 'input[placeholder*="phone" i]',
    ]

    async def try_fill(selectors, value):
        if not value:
            return
        for sel in selectors:
            try:
                el = await page.query_selector(sel)
                if el:
                    current = await el.get_attribute("value") or ""
                    if not current:
                        await el.fill(value)
                        return
            except Exception:
                continue

    await try_fill(first_name_selectors, p.get("first_name", ""))
    await try_fill(last_name_selectors, p.get("last_name", ""))
    await try_fill(email_selectors, p.get("email", ""))
    await try_fill(phone_selectors, p.get("phone", ""))

    has_first = await page.query_selector('input[name*="first" i]')
    if not has_first:
        await try_fill(name_selectors, full_name)

    if resume_path:
        try:
            file_inputs = await page.query_selector_all('input[type="file"]')
            if file_inputs:
                await file_inputs[0].set_input_files(resume_path)
                logger.info("Uploaded resume")
        except Exception as e:
            logger.warning(f"Resume upload failed: {e}")


async def answer_screening_questions(page, ai_provider, profile: dict):
    """Use AI to answer screening questions on the form."""
    try:
        questions = await page.query_selector_all(
            'div[class*="question"], div[class*="field"], label'
        )

        for q_el in questions:
            question_text = await q_el.inner_text()
            if len(question_text) < 10 or len(question_text) > 500:
                continue

            input_el = await q_el.query_selector(
                'input[type="text"], textarea, select'
            )
            if not input_el:
                continue

            tag = await input_el.evaluate("el => el.tagName.toLowerCase()")
            current_value = ""
            if tag in ("input", "textarea"):
                current_value = await input_el.get_attribute("value") or ""
            if current_value:
                continue

            prompt = f"""Answer this job application screening question based on the candidate profile.
Keep the answer concise (1-2 sentences max). If it's a yes/no question, answer just yes or no.
If unsure, give a reasonable professional answer.

Question: {question_text}

Candidate Profile:
- Name: {profile.get('name', 'N/A')}
- Experience: {profile.get('years_experience', 'N/A')} years
- Skills: {', '.join(profile.get('skills', [])[:10])}
- Work authorization: {profile.get('work_authorization', 'Authorized')}
- Willing to relocate: {profile.get('willing_to_relocate', 'Yes')}

Answer (plain text only, no JSON):"""

            try:
                answer = await ai_provider.generate(prompt, temperature=0.3)
                answer = answer.strip().strip('"')

                if tag == "select":
                    options = await input_el.query_selector_all("option")
                    best_option = None
                    for opt in options:
                        opt_text = await opt.inner_text()
                        opt_val = await opt.get_attribute("value")
                        if answer.lower() in opt_text.lower():
                            best_option = opt_val
                            break
                    if best_option:
                        await input_el.select_option(value=best_option)
                else:
                    await input_el.fill(answer)

                logger.debug(f"Answered: '{question_text[:50]}' -> '{answer[:50]}'")
            except Exception as e:
                logger.warning(f"Failed to answer question: {e}")

    except Exception as e:
        logger.warning(f"Screening question handling error: {e}")


async def apply_to_job(
    job: dict,
    profile: dict,
    resume_path: str | None = None,
    cover_path: str | None = None,
    dry_run: bool = False,
    headless: bool = True,
    ai_provider=None,
) -> dict:
    """
    Auto-apply to a single job using Playwright.

    Args:
        job: Job dict with 'url' field.
        profile: User profile dict.
        resume_path: Path to tailored resume file.
        cover_path: Path to cover letter file.
        dry_run: Fill forms without submitting.
        headless: Run browser in headless mode.
        ai_provider: For answering screening questions.

    Returns:
        Result dict with status and details.
    """
    from playwright.async_api import async_playwright

    url = job.get("url", "")
    result = {
        "job_id": job.get("id", ""),
        "title": job.get("title", ""),
        "company": job.get("company", ""),
        "url": url,
        "applied_at": datetime.now().isoformat(),
        "status": "pending",
    }

    if not url:
        result["status"] = "no_url"
        return result

    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        )
        page = await context.new_page()

        try:
            await page.goto(url, timeout=30000, wait_until="domcontentloaded")
            await page.wait_for_timeout(3000)

            page_content = await page.content()
            ats_type = detect_ats(url, page_content)

            logger.info(f"Detected ATS: {ats_type} for {job.get('company', '')}")
            result["ats_type"] = ats_type

            if ats_type == "greenhouse":
                await fill_greenhouse(page, profile, resume_path, cover_path)
            elif ats_type == "lever":
                await fill_lever(page, profile, resume_path, cover_path)
            else:
                await fill_generic(page, profile, resume_path, cover_path)

            if ai_provider:
                await answer_screening_questions(page, ai_provider, profile)

            screenshot_name = f"{job.get('id', 'job')}_{ats_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

            if dry_run:
                screenshot_path = SCREENSHOTS_DIR / f"{screenshot_name}_dryrun.png"
                await page.screenshot(path=str(screenshot_path), full_page=True)
                result["status"] = "dry_run_complete"
                result["screenshot"] = str(screenshot_path)
                logger.info(f"DRY RUN complete for {job.get('title', 'Unknown')} — form filled, not submitted")
            else:
                submit_selectors = [
                    'button[type="submit"]',
                    'input[type="submit"]',
                    'button:has-text("Submit")',
                    'button:has-text("Apply")',
                    'button:has-text("Send")',
                ]
                submitted = False
                for sel in submit_selectors:
                    try:
                        btn = await page.query_selector(sel)
                        if btn:
                            await btn.click()
                            await page.wait_for_timeout(3000)
                            submitted = True
                            break
                    except Exception:
                        continue

                screenshot_path = SCREENSHOTS_DIR / f"{screenshot_name}_{'submitted' if submitted else 'nosubmit'}.png"
                await page.screenshot(path=str(screenshot_path), full_page=True)

                result["status"] = "submitted" if submitted else "form_filled_no_submit"
                result["screenshot"] = str(screenshot_path)

                if submitted:
                    logger.info(f"SUBMITTED application for {job.get('title', '')} at {job.get('company', '')}")
                else:
                    logger.warning(f"Could not find submit button for {job.get('company', '')}")

        except Exception as e:
            logger.error(f"Application failed for {job.get('url', '')}: {e}")
            result["status"] = "error"
            result["error"] = str(e)
            try:
                err_path = SCREENSHOTS_DIR / f"{job.get('id', 'job')}_error.png"
                await page.screenshot(path=str(err_path))
                result["screenshot"] = str(err_path)
            except Exception:
                pass

        await browser.close()

    return result


async def apply_all(
    jobs: list[dict] | None = None,
    dry_run: bool = False,
    headless: bool = True,
    max_applications: int = 50,
) -> list[dict]:
    """
    Auto-apply to all qualified jobs.

    Args:
        jobs: List of qualified job dicts. If None, loads from data/qualified_jobs.json.
        dry_run: Fill forms without submitting.
        headless: Run browser in headless mode.
        max_applications: Maximum number of applications per run.
    """
    if jobs is None:
        jobs_path = DATA_DIR / "qualified_jobs.json"
        if not jobs_path.exists():
            logger.error("No qualified_jobs.json found. Run the pipeline first.")
            return []
        jobs = json.loads(jobs_path.read_text(encoding="utf-8"))

    profile = load_profile()

    ai_provider = None
    try:
        from ai_provider import get_provider
        ai_provider = get_provider()
    except Exception:
        logger.warning("AI provider unavailable — screening questions won't be answered")

    results = []
    jobs = jobs[:max_applications]

    for i, job in enumerate(jobs):
        logger.info(f"Applying [{i+1}/{len(jobs)}]: {job.get('title', '')} at {job.get('company', '')}")

        job_id = job.get("id", f"job_{i+1:04d}")
        company = job.get("company", "unknown").replace(" ", "_").replace("/", "_")[:30]

        resume_path = None
        resume_file = DATA_DIR / "tailored_resumes" / f"resume_{job_id}_{company}.txt"
        if resume_file.exists():
            resume_path = str(resume_file)

        cover_path = None
        cover_file = DATA_DIR / "cover_letters" / f"cover_{job_id}_{company}.txt"
        if cover_file.exists():
            cover_path = str(cover_file)

        result = await apply_to_job(
            job=job,
            profile=profile,
            resume_path=resume_path,
            cover_path=cover_path,
            dry_run=dry_run,
            headless=headless,
            ai_provider=ai_provider,
        )
        results.append(result)

    with open(DATA_DIR / "application_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    submitted = sum(1 for r in results if r["status"] == "submitted")
    dry_runs = sum(1 for r in results if r["status"] == "dry_run_complete")
    errors = sum(1 for r in results if r["status"] == "error")

    logger.info(
        f"Application complete: {submitted} submitted, {dry_runs} dry-run, {errors} errors"
    )
    return results


def run():
    """CLI entry point."""
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    parser = argparse.ArgumentParser(description="Form Filler — Stage 6")
    parser.add_argument("--dry-run", action="store_true", help="Fill forms without submitting")
    parser.add_argument("--no-headless", action="store_true", help="Show browser window")
    parser.add_argument("--max", type=int, default=50, help="Max applications per run")
    parser.add_argument("--url", type=str, help="Apply to a specific URL")
    args = parser.parse_args()

    if args.url:
        profile = load_profile()
        result = asyncio.run(
            apply_to_job(
                job={"url": args.url, "id": "manual", "title": "Manual", "company": "Manual"},
                profile=profile,
                dry_run=args.dry_run,
                headless=not args.no_headless,
            )
        )
        print(f"Result: {result['status']}")
    else:
        asyncio.run(
            apply_all(
                dry_run=args.dry_run,
                headless=not args.no_headless,
                max_applications=args.max,
            )
        )


if __name__ == "__main__":
    run()
