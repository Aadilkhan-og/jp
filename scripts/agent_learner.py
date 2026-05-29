"""
Agent Learning System — Extracts lessons from form-filling runs and injects them into future runs.

After each application:
  1. Extract step-by-step thoughts from agent history
  2. Use AI to identify what worked, what failed, and how issues were resolved
  3. Save structured lessons to data/learnings.json

Before each application:
  1. Load accumulated learnings
  2. Build a concise "past experience" prompt
  3. Inject via extend_system_message so agent gets smarter over time
"""

import json
import logging
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent.parent / "data"
LEARNINGS_FILE = DATA_DIR / "learnings.json"
HISTORIES_DIR = DATA_DIR / "agent_histories"


def _load_learnings() -> list[dict]:
    """Load all accumulated learnings from file."""
    if not LEARNINGS_FILE.exists():
        return []
    try:
        return json.loads(LEARNINGS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save_learnings(learnings: list[dict]):
    """Save learnings list to file."""
    LEARNINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(LEARNINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(learnings, f, indent=2, ensure_ascii=False)


def _detect_ats_type(url: str, agent_result: str) -> str:
    """Detect which ATS/platform the application was on."""
    url_lower = url.lower()
    result_lower = agent_result.lower()
    combined = url_lower + " " + result_lower

    if "greenhouse" in combined or "boards.greenhouse.io" in url_lower:
        return "greenhouse"
    if "lever.co" in url_lower or "jobs.lever.co" in combined:
        return "lever"
    if "workday" in combined or "myworkday" in url_lower:
        return "workday"
    if "ashbyhq" in combined:
        return "ashby"
    if "icims" in combined:
        return "icims"
    if "smartrecruiters" in combined:
        return "smartrecruiters"
    if "easy apply" in combined or "linkedin.com/jobs" in url_lower:
        return "linkedin_easy_apply"
    return "other"


def extract_thoughts_summary(history) -> str:
    """Extract a compact summary of agent's step-by-step thoughts from history."""
    try:
        thoughts = history.model_thoughts()
    except Exception:
        return ""

    lines = []
    for i, thought in enumerate(thoughts):
        step_parts = []
        if hasattr(thought, "evaluation_previous_goal") and thought.evaluation_previous_goal:
            step_parts.append(f"eval: {thought.evaluation_previous_goal}")
        if hasattr(thought, "memory") and thought.memory:
            step_parts.append(f"memory: {thought.memory}")
        if hasattr(thought, "next_goal") and thought.next_goal:
            step_parts.append(f"goal: {thought.next_goal}")
        if step_parts:
            lines.append(f"Step {i+1}: {' | '.join(step_parts)}")

    # Cap to avoid huge prompts
    return "\n".join(lines[:30])


async def extract_lesson(job: dict, result: dict, history=None) -> dict | None:
    """
    Extract a structured lesson from a completed application.
    Uses AI to analyze what happened and extract actionable tips.
    """
    from ai_provider import get_provider

    job_id = job.get("id", "")
    status = result.get("status", "")
    agent_result = result.get("agent_result", "")
    steps = result.get("steps", 0)
    url = job.get("url", "")
    title = job.get("title", "")
    errors = result.get("errors", [])

    # Skip browser crashes — no useful learning from timeout
    error_str = result.get("error", "")
    if "timed out" in error_str and steps in (None, "?", 0):
        return None

    ats_type = _detect_ats_type(url, agent_result)

    # Get step thoughts if history available
    thoughts_summary = ""
    if history:
        thoughts_summary = extract_thoughts_summary(history)
        # Save full history for debugging
        try:
            HISTORIES_DIR.mkdir(parents=True, exist_ok=True)
            history.save_to_file(str(HISTORIES_DIR / f"{job_id}.json"))
        except Exception as e:
            logger.debug(f"Could not save history for {job_id}: {e}")

    # Build context for AI analysis
    error_details = [e for e in errors if e and e != "None"][:5]

    prompt = f"""Analyze this job application attempt and extract lessons for future applications.

Job: {title}
URL: {url}
ATS Type: {ats_type}
Status: {status} (in {steps} steps)
Agent Report: {agent_result[:800]}
Errors: {json.dumps(error_details[:3])}

Agent Step-by-Step Thoughts:
{thoughts_summary[:1500]}

Extract a JSON lesson with these fields:
{{
  "field_issues": [
    {{"field": "field name", "problem": "what went wrong", "solution": "what fixed it or should fix it"}}
  ],
  "validation_errors": [
    {{"error_text": "the validation message", "fix": "how to resolve it"}}
  ],
  "tips": ["actionable tips that worked well - be specific"],
  "warnings": ["things to avoid - be specific"],
  "form_quirks": ["any unusual form behavior noticed"]
}}

Rules:
- Only include REAL issues found in the data above, not generic advice
- field_issues: only fields that had actual problems
- tips: specific things that WORKED (e.g. "wait for autocomplete after typing city name")
- warnings: specific things that FAILED (e.g. "typing Remote in city field causes validation error")
- If the application was successful with no issues, just include tips for what went well
- Keep each item under 100 characters
- Maximum 5 items per list"""

    try:
        ai = get_provider()
        lesson = await ai.generate_json(prompt, temperature=0.2)

        # Add metadata
        lesson["job_id"] = job_id
        lesson["title"] = title
        lesson["status"] = status
        lesson["steps"] = steps
        lesson["ats_type"] = ats_type
        lesson["learned_at"] = datetime.now().isoformat()

        return lesson

    except Exception as e:
        logger.warning(f"Failed to extract lesson via AI for {job_id}: {e}")
        # Return a basic lesson from the data we have (no AI needed)
        lesson = {
            "job_id": job_id,
            "title": title,
            "status": status,
            "steps": steps,
            "ats_type": ats_type,
            "learned_at": datetime.now().isoformat(),
            "field_issues": [],
            "validation_errors": [],
            "tips": [],
            "warnings": [],
            "form_quirks": [],
        }

        # Extract basic patterns from agent_result text
        result_lower = (agent_result or "").lower()
        if "radio" in result_lower or "make a selection" in result_lower:
            lesson["field_issues"].append({
                "field": "radio buttons",
                "problem": "Could not click radio buttons",
                "solution": "Click the radio input element directly, not the label"
            })
        if "city" in result_lower and ("remote" in result_lower or "invalid" in result_lower):
            lesson["field_issues"].append({
                "field": "city",
                "problem": "Typed Remote in city field",
                "solution": "Use real city name (New Delhi), never Remote"
            })
        if "captcha" in result_lower or "hcaptcha" in result_lower:
            lesson["warnings"].append("Form has CAPTCHA — may need manual intervention")
        if "already been submitted" in result_lower:
            lesson["form_quirks"].append("Application was already submitted previously")
        if status == "submitted":
            lesson["tips"].append(f"Successfully submitted on {ats_type} in {steps} steps")

        return lesson


async def save_lesson(job: dict, result: dict, history=None):
    """Extract and save a lesson after an application attempt. Called after every apply."""
    lesson = await extract_lesson(job, result, history)
    if not lesson:
        return

    learnings = _load_learnings()
    # Replace existing lesson for same job_id (retry overwrites old lesson)
    learnings = [l for l in learnings if l.get("job_id") != lesson.get("job_id")]
    learnings.append(lesson)
    _save_learnings(learnings)

    tips_count = len(lesson.get("tips", []))
    warns_count = len(lesson.get("warnings", []))
    issues_count = len(lesson.get("field_issues", []))
    logger.info(
        f"📚 Saved learning for {lesson.get('job_id')} ({lesson.get('ats_type')}) — "
        f"{tips_count} tips, {warns_count} warnings, {issues_count} field issues"
    )


def build_learning_context(job_url: str = "") -> str:
    """
    Build a concise learning context string to inject into the agent.
    Groups insights by ATS type and includes the most common/useful tips.
    Returns empty string if no learnings exist yet.
    """
    learnings = _load_learnings()
    if not learnings:
        return ""

    # Detect ATS for current job to prioritize relevant tips
    current_ats = _detect_ats_type(job_url, "")

    # Collect all unique tips, warnings, field issues, validation errors
    all_tips = []
    all_warnings = []
    all_field_issues = []
    all_validation_errors = []
    ats_specific_tips = []
    ats_specific_warnings = []
    ats_specific_field_issues = []

    success_count = sum(1 for l in learnings if l.get("status") == "submitted")
    total_count = len(learnings)

    for l in learnings:
        is_same_ats = l.get("ats_type") == current_ats and current_ats != "other"

        for tip in l.get("tips", []):
            if is_same_ats:
                ats_specific_tips.append(tip)
            all_tips.append(tip)

        for w in l.get("warnings", []):
            if is_same_ats:
                ats_specific_warnings.append(w)
            all_warnings.append(w)

        for fi in l.get("field_issues", []):
            desc = f"{fi.get('field', '?')}: {fi.get('problem', '')} -> FIX: {fi.get('solution', '')}"
            if is_same_ats:
                ats_specific_field_issues.append(desc)
            all_field_issues.append(desc)

        for ve in l.get("validation_errors", []):
            desc = f"\"{ve.get('error_text', '')}\" -> FIX: {ve.get('fix', '')}"
            all_validation_errors.append(desc)

    # Deduplicate (keep unique)
    all_tips = list(dict.fromkeys(all_tips))
    all_warnings = list(dict.fromkeys(all_warnings))
    all_field_issues = list(dict.fromkeys(all_field_issues))
    all_validation_errors = list(dict.fromkeys(all_validation_errors))
    ats_specific_tips = list(dict.fromkeys(ats_specific_tips))
    ats_specific_warnings = list(dict.fromkeys(ats_specific_warnings))
    ats_specific_field_issues = list(dict.fromkeys(ats_specific_field_issues))

    # Build compact context
    parts = []
    parts.append(f"YOU HAVE LEARNED FROM {total_count} PAST APPLICATIONS ({success_count} successful):")

    if current_ats != "other" and (ats_specific_tips or ats_specific_warnings or ats_specific_field_issues):
        parts.append(f"\n[{current_ats.upper()} — THIS FORM TYPE]")
        for fi in ats_specific_field_issues[:5]:
            parts.append(f"  ! {fi}")
        for t in ats_specific_tips[:5]:
            parts.append(f"  + {t}")
        for w in ats_specific_warnings[:3]:
            parts.append(f"  - {w}")

    if all_field_issues:
        parts.append("\n[KNOWN FIELD ISSUES — AVOID THESE MISTAKES]")
        for fi in all_field_issues[:8]:
            parts.append(f"  ! {fi}")

    if all_validation_errors:
        parts.append("\n[VALIDATION ERRORS YOU'VE SEEN BEFORE]")
        for ve in all_validation_errors[:5]:
            parts.append(f"  ! {ve}")

    if all_tips:
        parts.append("\n[WHAT WORKS]")
        for t in all_tips[:8]:
            parts.append(f"  + {t}")

    if all_warnings:
        parts.append("\n[WHAT TO AVOID]")
        for w in all_warnings[:5]:
            parts.append(f"  - {w}")

    context = "\n".join(parts)

    # Cap at ~600 tokens (~2400 chars) to avoid prompt bloat
    if len(context) > 2400:
        context = context[:2400] + "\n..."

    return context
