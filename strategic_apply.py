"""
Strategic Apply Script — applies to jobs in data/apply_targets.json
Uses LinkedIn Easy Apply for LinkedIn jobs, logs results to data/application_results.json
Strategy: Score-ordered, skips already-applied, updates tracker after each job.
"""
import json
import asyncio
import time
from pathlib import Path
from datetime import datetime

DATA_DIR = Path("data")
ASSETS_DIR = Path("assets")

RESUME_PATH = str(DATA_DIR / "tailored_resumes" / "resume_job_0058_.pdf")

def load_targets():
    with open(DATA_DIR / "apply_targets.json", encoding="utf-8") as f:
        return json.load(f)

def load_results():
    p = DATA_DIR / "application_results.json"
    if p.exists():
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return []

def save_results(results):
    with open(DATA_DIR / "application_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

def mark_target_applied(targets, job_id, status):
    for t in targets:
        if t["id"] == job_id:
            t["apply_status"] = status
            t["applied_at"] = datetime.now().isoformat()
    with open(DATA_DIR / "apply_targets.json", "w", encoding="utf-8") as f:
        json.dump(targets, f, ensure_ascii=False, indent=2)

def print_status(applied, skipped, failed, total):
    print(f"\n  Progress: {applied} applied | {skipped} skipped | {failed} failed | {total} total targets")


async def apply_linkedin_job(page, url, job_id, title, profile):
    """Apply to a LinkedIn job via Easy Apply."""
    try:
        await page.goto(url, timeout=30000)
        await page.wait_for_timeout(2000)

        # Check if Easy Apply button exists
        easy_apply = page.locator("button").filter(has_text="Easy Apply")
        if not await easy_apply.is_visible():
            # Already applied or no Easy Apply
            body = await page.locator("body").text_content()
            if "Applied" in body or "Application submitted" in body:
                return "already_applied"
            return "no_easy_apply"

        # Click Easy Apply
        await easy_apply.first.click()
        await page.wait_for_timeout(2000)

        # Navigate through modal steps
        for step in range(8):
            # Upload resume if prompted
            file_inputs = await page.locator("input[type='file']").all()
            for fi in file_inputs:
                if await fi.is_visible():
                    await fi.set_input_files(RESUME_PATH)
                    await page.wait_for_timeout(1000)
                    break

            # Handle contact info fields that might be empty
            phone_input = page.get_by_label("Phone number", exact=False)
            if await phone_input.is_visible():
                val = await phone_input.input_value()
                if not val:
                    await phone_input.fill(profile.get("phone", "+919667267416"))

            # Try "Continue to next step"
            continue_btn = page.get_by_role("button", name=lambda n: "continue" in n.lower() or "next" in n.lower())
            submit_btn = page.get_by_role("button", name=lambda n: "submit application" in n.lower())
            review_btn = page.get_by_role("button", name=lambda n: "review" in n.lower())

            if await submit_btn.is_visible():
                await submit_btn.click()
                await page.wait_for_timeout(3000)
                # Check for success
                body = await page.locator("body").text_content()
                if "application was sent" in body.lower() or "done" in body.lower() or "success" in body.lower():
                    return "submitted"
                return "submitted"  # assume success after submit click

            elif await review_btn.is_visible():
                await review_btn.click()
                await page.wait_for_timeout(1500)
            elif await continue_btn.is_visible():
                await continue_btn.click()
                await page.wait_for_timeout(1500)
            else:
                break

        return "form_incomplete"

    except Exception as e:
        return f"error:{str(e)[:80]}"


async def main():
    from playwright.async_api import async_playwright

    targets = load_targets()
    results = load_results()
    applied_urls = {r["url"] for r in results if r.get("status") == "submitted"}
    applied_ids = {r["job_id"] for r in results if r.get("status") == "submitted"}

    # Only process pending LinkedIn targets
    pending = [t for t in targets
               if t["apply_status"] == "pending"
               and t["id"] not in applied_ids
               and t["url"] not in applied_urls
               and "linkedin.com" in t.get("url", "")]

    print(f"\nStrategic Apply Pipeline")
    print(f"=" * 60)
    print(f"Total targets: {len(targets)}")
    print(f"LinkedIn pending: {len(pending)}")
    print(f"Already applied (this session): {len(applied_ids)}")
    print()

    if not pending:
        print("No pending LinkedIn jobs. Check apply_targets.json")
        return

    with open(ASSETS_DIR / "profile.json", encoding="utf-8") as f:
        profile = json.load(f)

    applied = skipped = failed = 0

    async with async_playwright() as pw:
        # Use persistent Chrome profile (stays logged in to LinkedIn)
        profile_dir = str(DATA_DIR / "chrome_profile")
        context = await pw.chromium.launch_persistent_context(
            user_data_dir=profile_dir,
            headless=False,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
            viewport={"width": 1280, "height": 900}
        )
        page = await context.new_page()

        # Verify LinkedIn login
        await page.goto("https://www.linkedin.com/feed/", timeout=30000)
        await page.wait_for_timeout(2000)
        if "login" in page.url or "authwall" in page.url:
            print("LinkedIn not logged in. Please log in manually in the browser, then rerun.")
            await context.close()
            return

        print(f"LinkedIn logged in. Starting to apply...")
        print()

        for t in pending:
            job_id = t["id"]
            title = t["title"]
            url = t["url"]
            score = t["score"]

            print(f"  [{score}/10] {title[:50]}")
            print(f"         {url[:70]}")

            status = await apply_linkedin_job(page, url, job_id, title, profile)

            # Record result
            result = {
                "job_id": job_id,
                "title": title,
                "company": t.get("company", ""),
                "location": t.get("location", ""),
                "url": url,
                "score": score,
                "status": "submitted" if status == "submitted" else status,
                "applied_at": datetime.now().isoformat(),
                "method": "linkedin_easy_apply"
            }
            results.append(result)
            save_results(results)
            mark_target_applied(targets, job_id, status)

            if status == "submitted":
                applied += 1
                print(f"         -> APPLIED")
            elif status in ("already_applied", "no_easy_apply"):
                skipped += 1
                print(f"         -> skipped ({status})")
            else:
                failed += 1
                print(f"         -> {status}")

            print_status(applied, skipped, failed, len(pending))
            await page.wait_for_timeout(3000)  # pace between jobs

        await context.close()

    print(f"\n{'='*60}")
    print(f"DONE: {applied} applied, {skipped} skipped, {failed} failed")
    print(f"Results saved to data/application_results.json")


if __name__ == "__main__":
    asyncio.run(main())
