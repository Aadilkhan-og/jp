"""
Apply to Indeed jobs — navigates to each, follows redirect to ATS form, fills and submits.
Handles: Ashby, Greenhouse, Lever, and Indeed Easy Apply.
"""
import json
import asyncio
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

def mark_applied(targets, job_id, status):
    for t in targets:
        if t["id"] == job_id:
            t["apply_status"] = status
            t["applied_at"] = datetime.now().isoformat()
    with open(DATA_DIR / "apply_targets.json", "w", encoding="utf-8") as f:
        json.dump(targets, f, ensure_ascii=False, indent=2)

PROFILE = {
    "name": "Aadil Khan",
    "email": "aadilmalik96672@gmail.com",
    "phone": "+919667267416",
    "linkedin": "https://www.linkedin.com/in/aadilkhan0/",
    "location": "India",
    "first_name": "Aadil",
    "last_name": "Khan",
}

async def fill_ashby_form(page, profile):
    """Fill standard Ashby application form."""
    try:
        # Name
        for label in ["Full Name", "Name"]:
            f = page.get_by_role("textbox", name=label)
            if await f.is_visible():
                await f.fill(profile["name"])
                break
        # First/Last name fields
        first = page.get_by_role("textbox", name="First Name")
        if await first.is_visible():
            await first.fill(profile["first_name"])
        last = page.get_by_role("textbox", name="Last Name")
        if await last.is_visible():
            await last.fill(profile["last_name"])
        # Email
        email = page.get_by_role("textbox", name="Email")
        if await email.is_visible():
            await email.fill(profile["email"])
        # Phone
        phone = page.get_by_role("textbox", name="Phone")
        if await phone.is_visible():
            await phone.fill(profile["phone"])
        # LinkedIn
        li = page.get_by_role("textbox", name="LinkedIn")
        if await li.is_visible():
            await li.fill(profile["linkedin"])
        # Resume
        rf = page.locator("input[type='file']")
        if await rf.is_visible():
            await rf.set_input_files(RESUME_PATH)
            await page.wait_for_timeout(1500)
        # Location
        loc = page.locator("input[role='combobox']").first
        if await loc.is_visible():
            await loc.fill(profile["location"])
            await page.wait_for_timeout(1000)
            opt = page.locator("[role='option']").first
            if await opt.is_visible():
                await opt.click()
        # Submit
        await page.wait_for_timeout(1000)
        submit = page.get_by_role("button", name="Submit Application")
        if await submit.is_visible():
            await submit.click()
            await page.wait_for_timeout(3000)
            return "submitted"
        return "form_filled_no_submit"
    except Exception as e:
        return "error_ashby:%s" % str(e)[:60]

async def fill_greenhouse_form(page, profile):
    """Fill Greenhouse ATS form."""
    try:
        first = page.locator("#first_name")
        if await first.is_visible():
            await first.fill(profile["first_name"])
        last = page.locator("#last_name")
        if await last.is_visible():
            await last.fill(profile["last_name"])
        email = page.locator("#email")
        if await email.is_visible():
            await email.fill(profile["email"])
        phone = page.locator("#phone")
        if await phone.is_visible():
            await phone.fill(profile["phone"])
        resume = page.locator("input[type='file'][name*='resume'], input[type='file'][id*='resume'], input.js-resume-filename")
        if await resume.is_visible():
            await resume.set_input_files(RESUME_PATH)
            await page.wait_for_timeout(1500)
        submit = page.locator("input[type='submit'], button[type='submit']").first
        if await submit.is_visible():
            await submit.click()
            await page.wait_for_timeout(3000)
            return "submitted"
        return "form_filled_no_submit"
    except Exception as e:
        return "error_greenhouse:%s" % str(e)[:60]

async def try_indeed_easy_apply(page, profile):
    """Try Indeed Easy Apply if available."""
    try:
        await page.wait_for_timeout(2000)
        easy_apply = page.locator("button[aria-label='Apply now'], a[aria-label='Apply now'], button").filter(has_text="Apply now")
        if await easy_apply.first.is_visible():
            await easy_apply.first.click()
            await page.wait_for_timeout(2000)
            # Look for external redirect
            if "indeed.com" not in page.url:
                return await detect_and_fill(page, profile)
            # Fill Indeed form steps
            for _ in range(6):
                await page.wait_for_timeout(1500)
                # Fill required fields
                for input_el in await page.locator("input[required]:not([type='hidden'])").all():
                    val = await input_el.input_value()
                    if not val:
                        placeholder = await input_el.get_attribute("placeholder") or ""
                        aria = await input_el.get_attribute("aria-label") or ""
                        label_text = (placeholder + aria).lower()
                        if "name" in label_text:
                            await input_el.fill(profile["name"])
                        elif "email" in label_text:
                            await input_el.fill(profile["email"])
                        elif "phone" in label_text:
                            await input_el.fill(profile["phone"])
                # Continue / Next
                cont = page.locator("button[data-testid='ia-continueButton'], button").filter(has_text="Continue")
                sub = page.locator("button[data-testid='ia-submitButton'], button").filter(has_text="Submit your application")
                if await sub.first.is_visible():
                    await sub.first.click()
                    await page.wait_for_timeout(2000)
                    return "submitted"
                elif await cont.first.is_visible():
                    await cont.first.click()
                else:
                    break
            return "form_incomplete"
        return "no_apply_button"
    except Exception as e:
        return "error_indeed:%s" % str(e)[:60]

async def detect_and_fill(page, profile):
    """Detect ATS from current URL and fill."""
    url = page.url
    if "ashbyhq.com" in url:
        return await fill_ashby_form(page, profile)
    elif "greenhouse.io" in url or "greenhouse" in url:
        return await fill_greenhouse_form(page, profile)
    elif "lever.co" in url:
        # Lever form
        try:
            await page.locator("#name").fill(profile["name"])
            await page.locator("#email").fill(profile["email"])
            await page.locator("#phone").fill(profile["phone"])
            rf = page.locator("input[type='file']")
            if await rf.is_visible():
                await rf.set_input_files(RESUME_PATH)
                await page.wait_for_timeout(1500)
            submit = page.locator("button[type='submit']").first
            if await submit.is_visible():
                await submit.click()
                await page.wait_for_timeout(3000)
                return "submitted"
        except:
            pass
        return "lever_form_issue"
    return "unknown_ats_%s" % url[:50]

async def apply_indeed_job(page, url, title, profile):
    """Navigate to Indeed job and attempt to apply."""
    try:
        await page.goto(url, timeout=30000)
        await page.wait_for_timeout(3000)
        # Check if redirected to ATS directly
        cur = page.url
        if "indeed.com" not in cur:
            return await detect_and_fill(page, profile)
        return await try_indeed_easy_apply(page, profile)
    except Exception as e:
        return "error:%s" % str(e)[:80]

async def main():
    from playwright.async_api import async_playwright

    targets = load_targets()
    results = load_results()
    applied_ids = {r["job_id"] for r in results if r.get("status") == "submitted"}

    pending = [t for t in targets
               if t.get("apply_status", "pending") == "pending"
               and t["id"] not in applied_ids
               and "indeed.com" in t.get("url", "")]

    print("\nIndeed Apply Pipeline")
    print("=" * 60)
    print("Indeed pending:", len(pending))

    if not pending:
        print("No pending Indeed jobs.")
        return

    applied = skipped = failed = 0

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=False,
            args=["--no-sandbox"],
        )
        context = await browser.new_context(viewport={"width": 1280, "height": 900})
        page = await context.new_page()

        for t in pending:
            job_id = t["id"]
            title = t["title"]
            url = t["url"]
            score = t["score"]

            print("\n  [%s/10] %s" % (score, title[:50]))

            status = await apply_indeed_job(page, url, title, PROFILE)

            result = {
                "job_id": job_id,
                "title": title,
                "company": t.get("company", ""),
                "url": url,
                "score": score,
                "status": status,
                "applied_at": datetime.now().isoformat(),
                "method": "indeed_playwright"
            }
            results.append(result)
            save_results(results)
            mark_applied(targets, job_id, status)

            if status == "submitted":
                applied += 1
                print("         -> APPLIED")
            elif "no_apply" in status or "no_easy" in status:
                skipped += 1
                print("         -> skipped (%s)" % status)
            else:
                failed += 1
                print("         -> %s" % status)

            print("  Progress: %d applied | %d skipped | %d failed" % (applied, skipped, failed))
            await page.wait_for_timeout(3000)

        await context.close()
    await browser.close()

    print("\n" + "=" * 60)
    print("DONE: %d applied, %d skipped, %d failed" % (applied, skipped, failed))

if __name__ == "__main__":
    asyncio.run(main())
