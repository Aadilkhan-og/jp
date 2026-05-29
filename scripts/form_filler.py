"""
Form Filler — Stage 6 (AI Vision)
Uses browser-use Agent + Gemini vision to auto-fill job application forms.
The AI sees the page as screenshots and acts like a human — no CSS selectors needed.
Supports persistent sessions (cookies) so you only log in once.
"""

import json
import asyncio
import logging
import os
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)

# Lazy import to avoid circular — loaded when needed
def _get_learner():
    from agent_learner import build_learning_context, save_lesson
    return build_learning_context, save_lesson

DATA_DIR = Path(__file__).parent.parent / "data"
ASSETS_DIR = Path(__file__).parent.parent / "assets"
SCREENSHOTS_DIR = DATA_DIR / "screenshots"
SESSION_DIR = DATA_DIR / "browser_session"
PROFILE_DIR = DATA_DIR / "chrome_profile"  # persistent Chrome profile (keeps Google Auth, cookies, etc.)

# Load .env
ENV_PATH = Path(__file__).parent.parent / ".env"
if ENV_PATH.exists():
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and value:
            os.environ.setdefault(key, value)


def load_profile() -> dict:
    """Load user profile for form filling."""
    profile_path = ASSETS_DIR / "profile.json"
    if not profile_path.exists():
        raise FileNotFoundError("assets/profile.json not found. Run setup.py first.")
    return json.loads(profile_path.read_text(encoding="utf-8"))


def get_profile_dir() -> str:
    """Get persistent Chrome profile directory. Created on first use."""
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    return str(PROFILE_DIR)


async def export_session_from_profile() -> str | None:
    """
    Export cookies/storage_state from the persistent Chrome profile to a JSON file.
    Used for parallel mode — each browser gets a copy of the login cookies
    without locking the same user_data_dir.
    """
    from playwright.async_api import async_playwright

    profile_dir = get_profile_dir()
    session_file = SESSION_DIR / "parallel_session.json"
    SESSION_DIR.mkdir(parents=True, exist_ok=True)

    try:
        pw = await async_playwright().start()
        context = await pw.chromium.launch_persistent_context(
            user_data_dir=profile_dir,
            headless=True,
        )
        state = await context.storage_state()
        with open(session_file, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2)
        await context.close()
        await pw.stop()
        logger.info(f"Exported session cookies for parallel mode: {session_file}")
        return str(session_file)
    except Exception as e:
        logger.error(f"Failed to export session: {e}")
        return None


def _clone_profile_for_parallel(index: int) -> str:
    """
    Clone the persistent Chrome profile for a parallel browser instance.
    Each parallel browser needs its own user_data_dir copy (full profile, not just cookies).
    This preserves LinkedIn/Indeed full auth (localStorage, CSRF tokens, etc.).
    """
    import shutil

    source = Path(get_profile_dir())
    clone_dir = DATA_DIR / "parallel_profiles" / f"profile_{index}"

    if clone_dir.exists():
        shutil.rmtree(clone_dir, ignore_errors=True)

    clone_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, clone_dir, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("SingletonLock", "SingletonCookie", "SingletonSocket"))
    logger.info(f"Cloned Chrome profile for parallel browser {index}: {clone_dir}")
    return str(clone_dir)


# Track which API key to use (rotate between two keys to double rate limit)
_api_key_index = 0


def _get_llm():
    """Get the LLM for browser-use Agent (Gemini vision via ChatGoogle).
    Rotates between two API keys to double the rate limit.
    Configures max_retries for automatic 429 handling."""
    from browser_use import ChatGoogle
    global _api_key_index

    keys = []
    key1 = os.environ.get("GEMINI_API_KEY", "")
    key2 = os.environ.get("GEMINI_API_KEY_2", "")
    if key1:
        keys.append(key1)
    if key2 and key2 != key1:
        keys.append(key2)
    if not keys:
        raise ValueError("GEMINI_API_KEY not set. Add it to .env")

    # Round-robin between available keys
    api_key = keys[_api_key_index % len(keys)]
    _api_key_index += 1
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")

    logger.info(f"Using Gemini key #{(_api_key_index - 1) % len(keys) + 1}/{len(keys)} with model {model}")

    # ChatGoogle uses GOOGLE_API_KEY env var
    os.environ["GOOGLE_API_KEY"] = api_key

    return ChatGoogle(model=model, max_retries=5)


def _build_task(job: dict, profile: dict, resume_path: str | None,
                cover_path: str | None, dry_run: bool) -> str:
    """Build the natural language task prompt for the AI agent."""
    p = profile
    full_name = f"{p.get('first_name', '')} {p.get('last_name', '')}".strip()

    info_block = f"""Candidate Information (use EXACTLY these values):
- Full Name: {full_name}
- First Name: {p.get('first_name', '')}
- Last Name: {p.get('last_name', '')}
- Email: {p.get('email', '')}
- Phone: {p.get('phone', '')}
- Location Preference: {p.get('location', 'Remote')}
- City: {p.get('city', 'New Delhi')}
- State/Province: {p.get('state', 'Delhi')}
- Country: {p.get('country', 'India')}
- Zip/Postal Code: {p.get('zip_code', '110001')}
- Current Title: {p.get('current_title', '')}
- Current Company: {p.get('current_company', '')}
- Years of Experience: {p.get('years_experience', '')}
- LinkedIn: {p.get('linkedin', '')}
- GitHub: {p.get('github', '')}
- Work Authorization: {p.get('work_authorization', 'Authorized to work')}
- Willing to Relocate: {p.get('willing_to_relocate', 'Yes')}
- Skills: {', '.join(p.get('skills', [])[:15])}"""

    if p.get("eeo_defaults"):
        eeo = p["eeo_defaults"]
        info_block += f"""
- Gender: {eeo.get('gender', '')}
- Ethnicity: {eeo.get('ethnicity', '')}
- Veteran Status: {eeo.get('veteran_status', 'Not a veteran')}
- Disability Status: {eeo.get('disability_status', 'No disability')}"""

    file_block = ""
    if resume_path:
        file_block += f"\n- Resume file to upload: {resume_path}"
    if cover_path:
        file_block += f"\n- Cover letter file to upload: {cover_path}"

    submit_instruction = (
        "DO NOT click Submit/Apply/Send at the end. Stop after filling all fields."
        if dry_run else
        "After filling all fields, click the Submit/Apply/Send button to submit the application."
    )

    # Login handling — don't spam credentials, rely on saved session
    login_block = "\n   - IMPORTANT: You are already logged in via saved browser session. Do NOT try to log in again."
    login_block += "\n   - If you see a login wall or sign-in popup that won't go away, STOP and report 'login_required' — do NOT attempt to enter credentials."
    login_block += "\n   - Try to close any login modal first (X button, clicking outside). If that doesn't work, report the issue and stop."

    task = f"""Your goal is to fill out and submit a job application form.

1. You are already on the job page: {job.get('url', '')}
   Job Title: {job.get('title', '')}
   Company: {job.get('company', '')}

2. Look for an "Apply" or "Easy Apply" button and click it.
   **LOGIN HANDLING**:{login_block}
   - For external career sites (Greenhouse, Lever, Workday, etc.): These usually don't require login — proceed directly with the form.
   - If redirected to an external application page, continue filling out the form there.

3. Fill out the entire application form with the candidate information below. Go through every page/step of the form.

{info_block}
{file_block}

4. Follow these instructions carefully:
   - If anything pops up that blocks the form (cookie banners, modals), close it.
   - Do NOT skip any fields. If you don't have the info, make a reasonable professional guess.
   - Fill fields from top to bottom, one at a time.
   - For dropdown/select fields, pick the closest matching option.
   - For yes/no questions about work authorization, answer Yes.
   - For screening questions, answer based on the candidate profile above.
   - If asked about salary expectations, enter "Open to discussion" or a reasonable range.
   - Upload the resume file if there's a file upload field.

   **RADIO BUTTONS & CHECKBOXES (CRITICAL):**
   - For Yes/No radio button questions: CLICK directly on the radio button circle or the label text "Yes" or "No".
   - If you see "Please make a selection" validation error, the radio button was NOT clicked — try clicking the actual radio input element, not just nearby text.
   - For "Are you ok with remote/contract role?" → click "Yes"
   - For "Are you ok with independent contractor?" → click "Yes"
   - For "Keep an eye on your email" type questions → click "Yes"
   - For "Do you have prior experience with AI?" → click "Yes"
   - For any screening question where the answer is ambiguous, prefer "Yes" unless it would be dishonest.
   - SCROLL DOWN to see ALL questions — forms often have more questions below the visible area.
   - After clicking all radio buttons, scroll up and down to verify no "Please make a selection" errors remain before clicking Next/Review/Submit.

   **CITY / LOCATION FIELDS (CRITICAL):**
   - For "City" fields: type the CITY name "{p.get('city', 'New Delhi')}" — NEVER type "Remote" in a city field.
   - For "State" fields: use "{p.get('state', 'Delhi')}".
   - For "Country" fields: use "{p.get('country', 'India')}".
   - For "Zip/Postal Code" fields: use "{p.get('zip_code', '110001')}".
   - For "Location" or "Preferred Location" fields: you CAN use "Remote" here.
   - If a city input has autocomplete/dropdown: type the city name, WAIT for suggestions to appear, then click the matching suggestion. Do NOT press Enter before selecting from the dropdown.
   - If "Remote" is an option in a location dropdown, choose it. Otherwise use the real city.

   **VALIDATION ERRORS (CRITICAL):**
   - After filling a field, if you see a red error message or validation warning, READ the error text carefully.
   - Fix the value based on what the error says (e.g., wrong format, invalid option, field required).
   - If a city/location field rejects your input, try: (1) clear the field, (2) type the city name slowly, (3) wait for autocomplete suggestions, (4) click a suggestion from the dropdown.
   - If a phone number is rejected, try without country code: "9667267416" or with different format.
   - Do NOT keep retrying the same invalid value — try a DIFFERENT value or format.
   - If stuck on a field after 3 attempts, skip it and continue with the rest of the form.

5. {submit_instruction}

6. When done, report what you did: which fields were filled, whether the form was submitted successfully, and any issues encountered.

*** IMPORTANT ***:
- You are not done until you have filled out EVERY field of the form.
- Be thorough — check for multiple pages/steps (Next, Continue, Review buttons).
- If redirected to an external site, continue filling out the form there."""

    return task


async def apply_to_job(
    job: dict,
    profile: dict,
    resume_path: str | None = None,
    cover_path: str | None = None,
    dry_run: bool = False,
    headless: bool = True,
    parallel_session: str | None = None,
    parallel_profile_dir: str | None = None,
) -> dict:
    """
    Auto-apply to a single job using browser-use AI vision agent.

    The agent sees the page as screenshots and interacts like a human.
    No CSS selectors — works on any website/ATS.

    Args:
        parallel_session: Path to exported storage_state JSON (fallback, cookies only).
        parallel_profile_dir: Path to cloned Chrome profile dir for parallel mode.
            Full profile clone preserves LinkedIn/Indeed auth properly.
    """
    from browser_use import Agent, Browser

    url = job.get("url", "")
    history = None  # Will hold agent history for learning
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

    # Build browser — parallel mode uses a CLONED Chrome profile (full auth),
    # sequential mode uses the persistent user_data_dir directly.
    if parallel_profile_dir:
        logger.info(f"Parallel mode: using cloned Chrome profile: {parallel_profile_dir}")
        browser = Browser(
            headless=headless,
            disable_security=True,
            user_data_dir=parallel_profile_dir,
        )
    elif parallel_session:
        logger.info(f"Parallel mode: using exported session cookies (fallback)")
        browser = Browser(
            headless=headless,
            disable_security=True,
            storage_state=parallel_session,
        )
    else:
        profile_dir = get_profile_dir()
        logger.info(f"Using persistent Chrome profile: {profile_dir}")
        browser = Browser(
            headless=headless,
            disable_security=True,
            user_data_dir=profile_dir,
        )

    # Build agent task
    task = _build_task(job, profile, resume_path, cover_path, dry_run)

    # File paths the agent can upload (prefer PDF over TXT)
    available_files = []
    if resume_path:
        # Check for PDF version first
        pdf_version = Path(resume_path).with_suffix(".pdf")
        if pdf_version.exists():
            resume_path = str(pdf_version)
            logger.info(f"Using PDF resume: {resume_path}")
        elif not Path(resume_path).exists():
            # Fallback to base resume PDF
            base_pdf = ASSETS_DIR / "resume.pdf"
            if base_pdf.exists():
                resume_path = str(base_pdf)
                logger.info(f"Using base resume PDF: {resume_path}")
        if Path(resume_path).exists():
            available_files.append(resume_path)
    else:
        # No resume_path given at all — use base resume PDF
        base_pdf = ASSETS_DIR / "resume.pdf"
        if base_pdf.exists():
            resume_path = str(base_pdf)
            available_files.append(resume_path)
            logger.info(f"Using base resume PDF: {resume_path}")
    if cover_path and Path(cover_path).exists():
        available_files.append(cover_path)

    try:
        llm = _get_llm()

        # Load learnings from past applications
        learning_context = ""
        try:
            build_learning_context, _save_lesson_fn = _get_learner()
            learning_context = build_learning_context(job_url=url)
            if learning_context:
                logger.info(f"📚 Injecting learnings from past applications into agent")
        except Exception as e:
            logger.debug(f"Could not load learnings: {e}")

        agent = Agent(
            task=task,
            llm=llm,
            browser=browser,
            use_vision=True,
            available_file_paths=available_files if available_files else None,
            max_actions_per_step=3,
            max_failures=3,
            max_steps=50,
            extend_system_message=learning_context if learning_context else None,
            generate_gif=str(SCREENSHOTS_DIR / f"{job.get('id', 'job')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.gif"),
        )

        logger.info(f"AI Agent starting for: {job.get('title', '')} at {job.get('company', '')}")
        history = await agent.run()

        # Extract results
        final = history.final_result() or ""
        is_done = history.is_done()
        is_successful = history.is_successful()
        n_steps = history.number_of_steps()
        has_errors = history.has_errors()

        logger.info(f"Agent finished in {n_steps} steps. Success: {is_successful}")

        if dry_run:
            result["status"] = "dry_run_complete"
        elif is_successful and not dry_run:
            result["status"] = "submitted"
        elif is_done and not has_errors:
            result["status"] = "form_filled_no_submit"
        else:
            result["status"] = "error" if has_errors else "form_filled_no_submit"

        # Detect login wall failures
        final_lower = final.lower()
        if any(kw in final_lower for kw in ("login_required", "login wall", "sign-in", "sign in required", "authentication")):
            result["status"] = "login_required"

        result["agent_result"] = final[:2000]
        result["steps"] = n_steps
        result["errors"] = [str(e) for e in (history.errors() or [])]

        # Save screenshots from history
        screenshots = history.screenshot_paths()
        if screenshots:
            result["screenshot"] = str(screenshots[-1])

        if is_successful:
            if dry_run:
                logger.info(f"DRY RUN complete for {job.get('title', '')} — form filled, not submitted")
            else:
                logger.info(f"SUBMITTED application for {job.get('title', '')} at {job.get('company', '')}")
        else:
            logger.warning(f"Agent finished with issues for {job.get('company', '')}: {final[:200]}")

    except Exception as e:
        logger.error(f"Application failed for {job.get('url', '')}: {e}")
        result["status"] = "error"
        result["error"] = str(e)
        history = None  # No history on crash

    finally:
        # Persistent profile auto-saves cookies/auth — no manual export needed
        try:
            await browser.stop()
        except Exception:
            pass

    # Save lesson learned from this application (runs after every attempt)
    try:
        _build_ctx, save_lesson = _get_learner()
        await save_lesson(job, result, history=history)
    except Exception as e:
        logger.debug(f"Could not save lesson: {e}")

    return result


async def login_and_save(platform: str = "linkedin", headless: bool = False):
    """
    Open a browser for manual login using the PERSISTENT Chrome profile.
    No AI agent needed — zero API cost. You log in yourself (Google OAuth, OTP, etc.)
    and the session is saved in the Chrome profile automatically.
    Run this ONCE per platform before applying to jobs.
    """
    from playwright.async_api import async_playwright

    urls = {
        "linkedin": "https://www.linkedin.com/login",
        "indeed": "https://secure.indeed.com/auth",
    }
    login_url = urls.get(platform, urls["linkedin"])
    profile_dir = get_profile_dir()

    print(f"\n{'='*60}")
    print(f"  Manual Login — {platform.title()}")
    print(f"{'='*60}")
    print(f"\n  1. A browser window will open to: {login_url}")
    print(f"  2. Log in manually (Google OAuth, OTP, etc. all work)")
    print(f"  3. After you're logged in, CLOSE the browser window")
    print(f"  4. Your session is saved automatically to: {profile_dir}")
    print(f"\n  This is a one-time setup. Future runs reuse your login.\n")

    try:
        pw = await async_playwright().start()
        context = await pw.chromium.launch_persistent_context(
            user_data_dir=profile_dir,
            headless=False,  # Must be visible for manual login
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
            ],
            ignore_default_args=["--enable-automation"],
        )

        page = context.pages[0] if context.pages else await context.new_page()
        await page.goto(login_url, wait_until="domcontentloaded")

        print(f"  Browser opened. Log in now...")
        print(f"  (Close the browser when done)\n")

        # Wait for browser to be closed by user
        try:
            await context.wait_for_event("close", timeout=300_000)  # 5 min max
        except Exception:
            pass

        await context.close()
        await pw.stop()

        print(f"\n  {platform.title()} login saved! Session persisted in Chrome profile.")
        print(f"  You can now run: python form_filler.py --no-headless\n")

    except Exception as e:
        print(f"\n  Login error: {e}")
        print(f"  Try again with: python form_filler.py --login {platform}\n")


def _resolve_resume_cover(job_id: str, company: str) -> tuple[str | None, str | None]:
    """Find resume PDF/TXT and cover letter for a job."""
    resume_path = None
    resume_pdf = DATA_DIR / "tailored_resumes" / f"resume_{job_id}_{company}.pdf"
    resume_txt = DATA_DIR / "tailored_resumes" / f"resume_{job_id}_{company}.txt"
    base_pdf = ASSETS_DIR / "resume.pdf"
    if resume_pdf.exists():
        resume_path = str(resume_pdf)
    elif resume_txt.exists():
        resume_path = str(resume_txt)
    elif base_pdf.exists():
        resume_path = str(base_pdf)

    cover_path = None
    cover_file = DATA_DIR / "cover_letters" / f"cover_{job_id}_{company}.txt"
    if cover_file.exists():
        cover_path = str(cover_file)

    return resume_path, cover_path


async def apply_all(
    jobs: list[dict] | None = None,
    dry_run: bool = False,
    headless: bool = True,
    max_applications: int = 50,
    parallel: int = 1,
    retry_failed: bool = False,
) -> list[dict]:
    """
    Auto-apply to all qualified jobs using AI vision agent.

    Args:
        jobs: List of qualified job dicts. If None, loads from data/qualified_jobs.json.
        dry_run: Fill forms without submitting.
        headless: Run browser in headless mode.
        max_applications: Maximum number of applications per run.
        parallel: Number of parallel browser instances (1 = sequential).
        retry_failed: If True, ONLY retry jobs with error/login_required status.
    """
    if jobs is None:
        jobs_path = DATA_DIR / "qualified_jobs.json"
        if not jobs_path.exists():
            logger.error("No qualified_jobs.json found. Run the pipeline first.")
            return []
        jobs = json.loads(jobs_path.read_text(encoding="utf-8"))

    profile = load_profile()

    # Load previous results
    results_file = DATA_DIR / "application_results.json"
    prev_results = []
    if results_file.exists():
        try:
            prev_results = json.loads(results_file.read_text(encoding="utf-8"))
        except Exception:
            pass

    if retry_failed:
        # ONLY retry jobs that previously failed (error or login_required)
        failed_ids = {
            r["job_id"] for r in prev_results
            if r.get("status") in ("error", "login_required")
        }
        jobs = [j for j in jobs if j.get("id", "") in failed_ids]
        logger.info(f"🔄 Retry mode: {len(failed_ids)} failed jobs found, {len(jobs)} matched in qualified_jobs.json")
    else:
        # Skip already-applied jobs (submitted or dry_run_complete)
        already_applied = {
            r["job_id"] for r in prev_results
            if r.get("status") in ("submitted", "dry_run_complete", "form_filled_no_submit")
        }
        pending_jobs = [j for j in jobs if j.get("id", "") not in already_applied]
        if len(pending_jobs) < len(jobs):
            skipped = len(jobs) - len(pending_jobs)
            logger.info(f"⏭️  Skipping {skipped} already-applied jobs, {len(pending_jobs)} remaining")
        jobs = pending_jobs

    jobs = jobs[:max_applications]

    if not jobs:
        logger.info("✅ All jobs already applied to. Nothing to do.")
        return prev_results

    # --- Sequential mode (default) ---
    if parallel <= 1:
        results = []
        for i, job in enumerate(jobs):
            logger.info(f"Applying [{i+1}/{len(jobs)}]: {job.get('title', '')} at {job.get('company', '')}")
            job_id = job.get("id", f"job_{i+1:04d}")
            company = job.get("company", "unknown").replace(" ", "_").replace("/", "_")[:30]
            resume_path, cover_path = _resolve_resume_cover(job_id, company)

            result = await apply_to_job(
                job=job, profile=profile,
                resume_path=resume_path, cover_path=cover_path,
                dry_run=dry_run, headless=headless,
            )
            results.append(result)

        _save_results(results)
        return results

    # --- Parallel mode ---
    logger.info(f"🚀 Parallel mode: {parallel} browsers applying simultaneously")

    # Clone Chrome profile for each parallel browser slot (full auth preserved)
    logger.info(f"Cloning Chrome profile for {parallel} parallel browsers...")
    profile_dirs = []
    for slot in range(parallel):
        cloned = _clone_profile_for_parallel(slot)
        profile_dirs.append(cloned)

    semaphore = asyncio.Semaphore(parallel)
    results_lock = asyncio.Lock()
    results = []
    total = len(jobs)

    async def _apply_one(i: int, job: dict):
        async with semaphore:
            job_id = job.get("id", f"job_{i+1:04d}")
            company = job.get("company", "unknown").replace(" ", "_").replace("/", "_")[:30]
            resume_path, cover_path = _resolve_resume_cover(job_id, company)

            # Round-robin assign to a profile slot
            slot = i % parallel
            cloned_profile = profile_dirs[slot]

            logger.info(f"[{i+1}/{total}] Starting: {job.get('title', '')} at {job.get('company', '')} (slot {slot})")

            result = await apply_to_job(
                job=job, profile=profile,
                resume_path=resume_path, cover_path=cover_path,
                dry_run=dry_run, headless=headless,
                parallel_profile_dir=cloned_profile,
            )

            async with results_lock:
                results.append(result)
                # Save results incrementally so they survive if process is killed
                _save_results(results)
                logger.info(f"[{i+1}/{total}] Done: {result['status']} — {job.get('title', '')}")

            return result

    # Launch all jobs as concurrent tasks, limited by semaphore
    tasks = [_apply_one(i, job) for i, job in enumerate(jobs)]
    await asyncio.gather(*tasks, return_exceptions=True)

    _save_results(results)

    # Clean up cloned profiles
    import shutil
    parallel_profiles_dir = DATA_DIR / "parallel_profiles"
    if parallel_profiles_dir.exists():
        shutil.rmtree(parallel_profiles_dir, ignore_errors=True)
        logger.info("Cleaned up parallel profile clones")

    return results


def _save_results(results: list[dict]):
    """Save application results (append to existing) and print summary."""
    results_file = DATA_DIR / "application_results.json"
    existing = []
    if results_file.exists():
        try:
            existing = json.loads(results_file.read_text(encoding="utf-8"))
        except Exception:
            pass

    # Merge: update existing entries by job_id, append new ones
    existing_ids = {r["job_id"]: i for i, r in enumerate(existing)}
    for r in results:
        idx = existing_ids.get(r.get("job_id"))
        if idx is not None:
            existing[idx] = r  # Update
        else:
            existing.append(r)  # Append new

    with open(results_file, "w", encoding="utf-8") as f:
        json.dump(existing, f, indent=2)

    submitted = sum(1 for r in results if r.get("status") == "submitted")
    dry_runs = sum(1 for r in results if r.get("status") == "dry_run_complete")
    errors = sum(1 for r in results if r.get("status") == "error")

    logger.info(
        f"Application complete: {submitted} submitted, {dry_runs} dry-run, {errors} errors"
    )


def run():
    """CLI entry point."""
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    parser = argparse.ArgumentParser(description="Form Filler — Stage 6 (AI Vision)")
    parser.add_argument("--dry-run", action="store_true", help="Fill forms without submitting")
    parser.add_argument("--no-headless", action="store_true", help="Show browser window")
    parser.add_argument("--max", type=int, default=50, help="Max applications per run")
    parser.add_argument("--parallel", type=int, default=1, help="Number of parallel browsers (e.g. --parallel 3)")
    parser.add_argument("--url", type=str, help="Apply to a specific URL")
    parser.add_argument("--login", type=str, choices=["linkedin", "indeed"], help="Log in and save session")
    parser.add_argument("--retry-failed", action="store_true", help="Retry only failed (error + login_required) jobs")
    args = parser.parse_args()

    if args.login:
        asyncio.run(login_and_save(platform=args.login, headless=False))
    elif args.url:
        profile = load_profile()
        # Find any available resume file (prefer PDF > TXT > base PDF)
        resume_path = None
        resume_dir = DATA_DIR / "tailored_resumes"
        if resume_dir.exists():
            pdf_files = sorted(resume_dir.glob("resume_*.pdf"))
            if pdf_files:
                resume_path = str(pdf_files[0])
            else:
                txt_files = sorted(resume_dir.glob("resume_*.txt"))
                if txt_files:
                    resume_path = str(txt_files[0])
        if not resume_path:
            base_pdf = ASSETS_DIR / "resume.pdf"
            if base_pdf.exists():
                resume_path = str(base_pdf)
        result = asyncio.run(
            apply_to_job(
                job={"url": args.url, "id": "manual", "title": "Job Application", "company": "Company"},
                profile=profile,
                resume_path=resume_path,
                dry_run=args.dry_run,
                headless=not args.no_headless,
            )
        )
        print(f"Result: {result['status']}")
        if result.get("agent_result"):
            print(f"Agent: {result['agent_result'][:500]}")
    else:
        asyncio.run(
            apply_all(
                dry_run=args.dry_run,
                headless=not args.no_headless,
                max_applications=args.max,
                parallel=args.parallel,
                retry_failed=args.retry_failed,
            )
        )


if __name__ == "__main__":
    run()
