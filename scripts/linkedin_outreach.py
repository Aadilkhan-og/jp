"""
LinkedIn Outreach Agent — AI Startup Founder & Hiring Manager Connector
Uses browser-use AI vision agent to:
1. Search LinkedIn for founders/CTOs/hiring managers at AI startups
2. Send personalized connection requests
3. Follow up with hiring-focused chat messages

Reuses the persistent Chrome profile (already logged into LinkedIn).
"""

import json
import asyncio
import logging
import os
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent.parent / "data"
ASSETS_DIR = Path(__file__).parent.parent / "assets"
OUTREACH_DIR = DATA_DIR / "outreach"
PROFILE_DIR = DATA_DIR / "chrome_profile"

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


def _get_llm():
    """Get Gemini vision LLM for browser-use."""
    from browser_use import ChatGoogle

    api_key = os.environ.get("GEMINI_API_KEY", "")
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    if not api_key:
        raise ValueError("GEMINI_API_KEY not set in .env")
    os.environ["GOOGLE_API_KEY"] = api_key
    return ChatGoogle(model=model)


def _get_profile_dir() -> str:
    """Get persistent Chrome profile directory."""
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    return str(PROFILE_DIR)


def load_profile() -> dict:
    """Load candidate profile."""
    path = ASSETS_DIR / "profile.json"
    return json.loads(path.read_text(encoding="utf-8"))


def load_resume() -> dict:
    """Load resume for context."""
    path = ASSETS_DIR / "resume.json"
    return json.loads(path.read_text(encoding="utf-8"))


async def generate_search_queries(ai_provider, profile: dict) -> list[str]:
    """Use AI to generate LinkedIn search queries for finding AI startup founders/hiring managers."""
    prompt = f"""Generate 8 LinkedIn People search queries to find founders, CTOs, and hiring managers
at AI startups who might be hiring for roles like: {', '.join(profile.get('preferred_roles', []))}.

Focus on:
- AI startup founders who are actively hiring
- CTOs/VPs of Engineering at AI companies
- Hiring managers at companies building AI products
- People who recently posted about hiring AI engineers

Return a JSON array of search query strings. Each query should be what you'd type into LinkedIn's People search bar.
Examples: "AI startup founder hiring engineer", "CTO machine learning startup"

Return ONLY a JSON array, nothing else."""

    try:
        queries = await ai_provider.generate_json(prompt)
        if isinstance(queries, list):
            return queries[:8]
    except Exception as e:
        logger.error(f"Query generation failed: {e}")

    return [
        "AI startup founder hiring engineer",
        "CTO AI startup remote",
        "hiring manager AI ML engineer",
        "founder generative AI company hiring",
        "VP engineering AI startup",
        "AI startup CTO hiring remote",
    ]


async def search_and_connect(
    queries: list[str] | None = None,
    max_connections: int = 15,
    headless: bool = False,
) -> list[dict]:
    """
    Main outreach workflow:
    1. Search LinkedIn for AI startup founders/hiring managers
    2. Send connection requests with personalized messages
    3. Save results

    Uses browser-use AI vision agent — no CSS selectors.
    """
    from browser_use import Agent, Browser

    profile = load_profile()
    resume = load_resume()
    OUTREACH_DIR.mkdir(parents=True, exist_ok=True)

    from ai_provider import get_provider
    ai = get_provider()

    if not queries:
        logger.info("Generating search queries with AI...")
        queries = await generate_search_queries(ai, profile)
        logger.info(f"Search queries: {queries}")

    # Load already-contacted to avoid duplicates
    results_file = OUTREACH_DIR / "outreach_results.json"
    already_contacted = set()
    prev_results = []
    if results_file.exists():
        try:
            prev_results = json.loads(results_file.read_text(encoding="utf-8"))
            already_contacted = {r.get("profile_url", "") for r in prev_results if r.get("profile_url")}
        except Exception:
            pass

    profile_dir = _get_profile_dir()
    results = []
    connections_sent = 0

    for qi, query in enumerate(queries):
        if connections_sent >= max_connections:
            break

        logger.info(f"[Query {qi+1}/{len(queries)}] Searching: {query}")

        remaining = max_connections - connections_sent
        already_list = ", ".join(list(already_contacted)[:20]) if already_contacted else "none"

        task = f"""You are a LinkedIn networking assistant helping an AI Automation Engineer find and connect with people at AI startups.

STEP 1 - SEARCH:
Navigate to this LinkedIn People search URL:
https://www.linkedin.com/search/results/people/?keywords={query.replace(' ', '%20')}

STEP 2 - IDENTIFY TARGETS (scan the search results):
Look for people who are:
- Founders, Co-founders, CEOs of AI/ML startups or small AI companies
- CTOs, VP Engineering, Engineering Leads at AI companies
- Hiring managers at companies building AI products
- People whose headline mentions "hiring" or "we're building"

SKIP these people:
- Recruiters at staffing/recruitment agencies
- People at massive companies (Google, Amazon, Microsoft, Meta)
- Already contacted URLs: {already_list}

STEP 3 - CONNECT (send up to {remaining} connection requests):
For each good target person you find:
a) Click on their name OR directly click the "Connect" button next to their name in search results
b) If on their profile, click "Connect" (check "More" dropdown if not visible)
c) When the "Add a note?" dialog appears:
   - If "Add a note" works and lets you type, write a short message (under 280 chars)
   - If LinkedIn shows a "Premium" popup/paywall when you click "Add a note", DISMISS that popup and click "Send without a note" instead — do NOT get stuck trying to add notes
d) Click "Send"
e) Go BACK to the search results and repeat for next person

CONNECTION MESSAGES (only if Add a note works — skip if Premium required):
- "Hi [name]! I build AI agents with Langgraph & OpenAI — built a chatbot platform and autonomous browser agent. Your work at [company] looks exciting!"
- "Hey [name], AI Automation Engineer here — shipped production AI agent systems. Curious about what you're building at [company]."

RULES:
- SPEED over personalization — send connections FAST, don't waste steps
- If "Add a note" triggers Premium paywall, just "Send without a note" — it's fine
- If Connect button isn't visible, try "More" dropdown first
- If someone only has "Follow" (not Connect), skip them immediately
- If LinkedIn shows a rate limit warning or CAPTCHA, STOP immediately
- Do NOT navigate to more than 3 pages of search results per query

WHEN DONE, report ALL people using this exact format (one per line):
CONNECTED: [Full Name] | [Their Title] | [Their Company] | [Their Profile URL]
SKIPPED: [Full Name] | [Reason]
TOTAL: [number] connections sent"""

        try:
            browser = Browser(
                headless=headless,
                disable_security=True,
                user_data_dir=profile_dir,
            )

            llm = _get_llm()
            agent = Agent(
                task=task,
                llm=llm,
                browser=browser,
                use_vision=True,
                max_actions_per_step=3,
                max_failures=2,
                max_steps=60,
                generate_gif=str(OUTREACH_DIR / f"outreach_q{qi}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.gif"),
            )

            logger.info(f"AI Agent starting outreach for: {query}")
            history = await agent.run()

            final = history.final_result() or ""
            n_steps = history.number_of_steps()
            logger.info(f"Agent finished in {n_steps} steps")

            # Parse connections from agent report
            for line in final.split("\n"):
                line = line.strip()
                if line.startswith("CONNECTED:"):
                    parts = line.replace("CONNECTED:", "").strip().split("|")
                    if len(parts) >= 3:
                        result = {
                            "name": parts[0].strip(),
                            "title": parts[1].strip() if len(parts) > 1 else "",
                            "company": parts[2].strip() if len(parts) > 2 else "",
                            "profile_url": parts[3].strip() if len(parts) > 3 else "",
                            "query": query,
                            "status": "connection_sent",
                            "timestamp": datetime.now().isoformat(),
                        }
                        results.append(result)
                        already_contacted.add(result.get("profile_url", ""))
                        connections_sent += 1

            _save_results(results, prev_results)
            logger.info(f"Connections sent so far: {connections_sent}/{max_connections}")

        except Exception as e:
            logger.error(f"Outreach failed for query '{query}': {e}")
        finally:
            try:
                await browser.stop()
            except Exception:
                pass

    _save_results(results, prev_results)
    logger.info(f"Outreach complete: {connections_sent} connections sent")
    return results


async def send_followup_messages(
    max_messages: int = 10,
    headless: bool = False,
):
    """
    Send follow-up chat messages to people who accepted connection requests.
    """
    from browser_use import Agent, Browser

    profile = load_profile()
    resume = load_resume()
    from ai_provider import get_provider
    ai = get_provider()

    results_file = OUTREACH_DIR / "outreach_results.json"
    if not results_file.exists():
        logger.error("No outreach_results.json — run --connect first")
        return []

    all_results = json.loads(results_file.read_text(encoding="utf-8"))
    to_message = [
        r for r in all_results
        if r.get("status") == "connection_sent" and not r.get("followup_sent")
    ][:max_messages]

    if not to_message:
        logger.info("No pending follow-up messages to send")
        return []

    logger.info(f"Sending follow-up messages to {len(to_message)} connections")

    profile_dir = _get_profile_dir()
    summary = resume.get("summary", "")[:200]
    projects = ", ".join(p.get("name", "") for p in resume.get("projects", [])[:2])
    messages_sent = 0

    for i, person in enumerate(to_message):
        name = person.get("name", "")
        title = person.get("title", "")
        company = person.get("company", "")

        task = f"""You are on LinkedIn. Send a direct message to {name} ({title} at {company}).

STEP 1: Go to LinkedIn messaging: https://www.linkedin.com/messaging/
STEP 2: Click "New message" or the compose button
STEP 3: In the "To" field, search for and select "{name}"
STEP 4: Type this message:

Hi {name}! Thanks for connecting. I'm an AI Automation Engineer — I've built production AI agent systems including an AI chatbot platform (Langgraph + OpenAI + FastAPI) and an autonomous browser automation agent. I'm actively looking for AI/automation engineering roles. Would your team at {company} have any openings? Happy to share my resume or chat more about my work.

STEP 5: Click Send

If {name} is not found in messaging (not connected yet), report "NOT_CONNECTED: {name}".
If sent successfully, report "SENT: {name}".
If error, report "ERROR: {name} | [reason]"."""

        try:
            browser = Browser(
                headless=headless,
                disable_security=True,
                user_data_dir=profile_dir,
            )

            llm = _get_llm()
            agent = Agent(
                task=task,
                llm=llm,
                browser=browser,
                use_vision=True,
                max_actions_per_step=3,
                max_failures=2,
                max_steps=20,
                generate_gif=str(OUTREACH_DIR / f"msg_{i}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.gif"),
            )

            logger.info(f"[{i+1}/{len(to_message)}] Messaging {name}...")
            history = await agent.run()
            final = history.final_result() or ""

            if "SENT:" in final:
                person["followup_sent"] = True
                person["followup_timestamp"] = datetime.now().isoformat()
                person["status"] = "messaged"
                messages_sent += 1
                logger.info(f"Message sent to {name}")
            elif "NOT_CONNECTED" in final:
                logger.warning(f"{name} hasn't accepted connection yet — skipping")
            else:
                logger.warning(f"Message to {name} uncertain: {final[:200]}")

        except Exception as e:
            logger.error(f"Failed to message {name}: {e}")
        finally:
            try:
                await browser.stop()
            except Exception:
                pass

        await asyncio.sleep(5)

    # Save updated results
    with open(results_file, "w", encoding="utf-8") as f:
        json.dump(all_results, f, indent=2)

    logger.info(f"Follow-up complete: {messages_sent}/{len(to_message)} messages sent")
    return to_message


def _save_results(new_results: list[dict], prev_results: list[dict]):
    """Save outreach results (append to existing)."""
    results_file = OUTREACH_DIR / "outreach_results.json"

    existing_urls = {r.get("profile_url", ""): i for i, r in enumerate(prev_results)}
    combined = list(prev_results)

    for r in new_results:
        url = r.get("profile_url", "")
        if url and url in existing_urls:
            combined[existing_urls[url]] = r
        else:
            combined.append(r)

    with open(results_file, "w", encoding="utf-8") as f:
        json.dump(combined, f, indent=2)


def run():
    """CLI entry point."""
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    parser = argparse.ArgumentParser(description="LinkedIn Outreach Agent — AI Startup Connector")
    parser.add_argument("--connect", action="store_true", help="Search and send connection requests")
    parser.add_argument("--message", action="store_true", help="Send follow-up messages to accepted connections")
    parser.add_argument("--max", type=int, default=15, help="Max connections or messages per run")
    parser.add_argument("--no-headless", action="store_true", help="Show browser window")
    parser.add_argument("--queries", type=str, nargs="+", help="Custom search queries (overrides AI-generated)")
    args = parser.parse_args()

    if args.message:
        asyncio.run(send_followup_messages(
            max_messages=args.max,
            headless=not args.no_headless,
        ))
    else:
        asyncio.run(search_and_connect(
            queries=args.queries,
            max_connections=args.max,
            headless=not args.no_headless,
        ))


if __name__ == "__main__":
    run()
