"""
LinkedIn Outreach — Bonus Stage
Automates LinkedIn connection requests and HR messaging.
WARNING: Violates LinkedIn ToS — use at your own risk.
"""

import json
import asyncio
import logging
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent.parent / "data"
ASSETS_DIR = Path(__file__).parent.parent / "assets"


async def linkedin_login(page, email: str, password: str):
    """Log into LinkedIn."""
    await page.goto("https://www.linkedin.com/login", wait_until="domcontentloaded")
    await page.fill("#username", email)
    await page.fill("#password", password)
    await page.click('button[type="submit"]')
    await page.wait_for_timeout(5000)

    if "feed" in page.url or "mynetwork" in page.url:
        logger.info("LinkedIn login successful")
        return True
    
    logger.error("LinkedIn login failed — check credentials or CAPTCHA")
    return False


async def search_people(page, company: str, role: str = "recruiter") -> list[dict]:
    """Search for hiring managers / recruiters at a company."""
    query = f"{role} {company}"
    search_url = f"https://www.linkedin.com/search/results/people/?keywords={query.replace(' ', '%20')}"

    await page.goto(search_url, wait_until="domcontentloaded")
    await page.wait_for_timeout(3000)

    people = []
    cards = await page.query_selector_all(".entity-result__item")

    for card in cards[:5]:
        try:
            name_el = await card.query_selector(".entity-result__title-text a span[aria-hidden='true']")
            title_el = await card.query_selector(".entity-result__primary-subtitle")
            profile_el = await card.query_selector(".entity-result__title-text a")

            name = await name_el.inner_text() if name_el else "Unknown"
            title = await title_el.inner_text() if title_el else ""
            profile_url = await profile_el.get_attribute("href") if profile_el else ""

            people.append({
                "name": name.strip(),
                "title": title.strip(),
                "profile_url": profile_url,
                "company": company,
            })
        except Exception:
            continue

    logger.info(f"Found {len(people)} people at {company}")
    return people


async def send_connection_request(page, person: dict, message: str = "") -> bool:
    """Send a connection request to a person."""
    if not person.get("profile_url"):
        return False

    try:
        await page.goto(person["profile_url"], wait_until="domcontentloaded")
        await page.wait_for_timeout(2000)

        connect_btn = await page.query_selector('button:has-text("Connect")')
        if not connect_btn:
            more_btn = await page.query_selector('button:has-text("More")')
            if more_btn:
                await more_btn.click()
                await page.wait_for_timeout(1000)
                connect_btn = await page.query_selector('button:has-text("Connect")')

        if not connect_btn:
            logger.warning(f"No Connect button for {person['name']}")
            return False

        await connect_btn.click()
        await page.wait_for_timeout(1000)

        if message:
            add_note_btn = await page.query_selector('button:has-text("Add a note")')
            if add_note_btn:
                await add_note_btn.click()
                await page.wait_for_timeout(500)
                note_input = await page.query_selector('textarea[name="message"]')
                if note_input:
                    await note_input.fill(message[:300])

        send_btn = await page.query_selector('button:has-text("Send")')
        if send_btn:
            await send_btn.click()
            await page.wait_for_timeout(2000)
            logger.info(f"Connection request sent to {person['name']}")
            return True

    except Exception as e:
        logger.error(f"Failed to connect with {person['name']}: {e}")

    return False


async def generate_connection_message(ai_provider, person: dict, job: dict, profile: dict) -> str:
    """Generate a personalized connection message."""
    prompt = f"""Write a short LinkedIn connection request message (max 300 chars).

CONTEXT:
- Sender: {profile.get('name', 'N/A')}, {profile.get('current_title', 'N/A')}
- Recipient: {person.get('name', 'N/A')}, {person.get('title', 'N/A')} at {person.get('company', 'N/A')}
- Job interested in: {job.get('title', 'N/A')} at {job.get('company', 'N/A')}

RULES:
1. Be professional but warm, not robotic
2. Mention the specific role you're interested in
3. Keep under 300 characters
4. Don't be pushy — this is a connection request, not a pitch

Return ONLY the message text, nothing else."""

    try:
        msg = await ai_provider.generate(prompt, temperature=0.7)
        return msg.strip()[:300]
    except Exception as e:
        logger.error(f"Message generation failed: {e}")
        return f"Hi {person.get('name', '')}, I'm interested in the {job.get('title', '')} role at {job.get('company', '')}. Would love to connect!"


async def outreach_for_jobs(
    jobs: list[dict] | None = None,
    max_connections: int = 10,
    headless: bool = False,
) -> list[dict]:
    """
    Run LinkedIn outreach for qualified jobs.

    Args:
        jobs: Qualified job list. If None, loads from data/qualified_jobs.json.
        max_connections: Max connection requests per run.
        headless: Run browser headless (not recommended for LinkedIn).
    """
    from playwright.async_api import async_playwright
    from ai_provider import get_provider

    if jobs is None:
        jobs_path = DATA_DIR / "qualified_jobs.json"
        if not jobs_path.exists():
            logger.error("No qualified_jobs.json found.")
            return []
        jobs = json.loads(jobs_path.read_text(encoding="utf-8"))

    profile_path = ASSETS_DIR / "profile.json"
    profile = json.loads(profile_path.read_text(encoding="utf-8"))

    linkedin_email = profile.get("linkedin_email", "")
    linkedin_password = profile.get("linkedin_password", "")

    if not linkedin_email or not linkedin_password:
        logger.error(
            "LinkedIn credentials not found in profile.json. "
            "Add 'linkedin_email' and 'linkedin_password' fields."
        )
        return []

    ai = get_provider()
    results = []
    connections_sent = 0

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        )
        page = await context.new_page()

        if not await linkedin_login(page, linkedin_email, linkedin_password):
            await browser.close()
            return []

        for job in jobs:
            if connections_sent >= max_connections:
                break

            company = job.get("company", "")
            if not company:
                continue

            people = await search_people(page, company, role="recruiter")

            for person in people:
                if connections_sent >= max_connections:
                    break

                message = await generate_connection_message(ai, person, job, profile)
                success = await send_connection_request(page, person, message)

                results.append({
                    "person": person["name"],
                    "company": company,
                    "job_title": job.get("title", ""),
                    "message_sent": message if success else "",
                    "status": "sent" if success else "failed",
                    "timestamp": datetime.now().isoformat(),
                })

                if success:
                    connections_sent += 1
                    await page.wait_for_timeout(10000)

        await browser.close()

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(DATA_DIR / "outreach_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    sent = sum(1 for r in results if r["status"] == "sent")
    logger.info(f"Outreach complete: {sent} connection requests sent")
    return results


def run():
    """CLI entry point."""
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    parser = argparse.ArgumentParser(description="LinkedIn Outreach — Bonus Stage")
    parser.add_argument("--max", type=int, default=10, help="Max connection requests")
    parser.add_argument("--headless", action="store_true", help="Run headless (not recommended)")
    args = parser.parse_args()

    print("⚠️  WARNING: LinkedIn automation violates their Terms of Service.")
    print("Use at your own risk. Your account may be restricted.")
    print()

    asyncio.run(outreach_for_jobs(max_connections=args.max, headless=args.headless))


if __name__ == "__main__":
    run()
