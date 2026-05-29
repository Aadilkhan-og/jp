"""
Smart Rule-Based Job Scorer — no API needed.
Scores jobs 1-10 based on keyword match, role fit, location preference, 
seniority fit, and remote availability. Saves to data/scored_jobs.json
"""
import json
import re
from pathlib import Path
from datetime import datetime

DATA_DIR = Path("data")
ASSETS_DIR = Path("assets")

# Aadil's profile
PROFILE = {
    "title": "AI Automation Engineer",
    "years_exp": 4,
    "strong_skills": [
        "python", "langgraph", "langchain", "ai automation", "fastapi",
        "openai", "llm", "large language model", "agentic", "agents",
        "playwright", "automation", "ai engineer", "machine learning",
        "nlp", "natural language", "generative ai", "genai"
    ],
    "good_skills": [
        "javascript", "typescript", "node.js", "react", "angular",
        "aws", "docker", "kubernetes", "api", "rest", "backend",
        "tensorflow", "pytorch", "transformers", "bert", "gpt",
        "rag", "vector database", "embeddings", "fine-tuning"
    ],
    "preferred_roles": [
        "ai engineer", "ai automation engineer", "machine learning engineer",
        "ai developer", "ai/ml engineer", "llm engineer", "artificial intelligence engineer",
        "software engineer", "lead ai", "senior ai", "ai product"
    ],
    "preferred_locations": ["remote", "global", "worldwide", "anywhere"],
    "avoid_roles": [
        "wordpress", "data entry", "customer support", "sales", "marketing",
        "hr ", "accountant", "finance analyst", "recruiter", "designer",
        "ui/ux", "graphic", "content writer", "seo"
    ],
    "avoid_seniority": ["intern", "internship", "junior", "entry level", "fresher"]
}


def score_job(job: dict) -> tuple[int, str, list, list]:
    """Score a job 1-10 with reason, matching skills, missing skills."""
    title = (job.get("title") or "").lower()
    desc = (job.get("full_description") or job.get("description_snippet") or "").lower()
    location = (job.get("location") or "").lower()
    company = (job.get("company") or "").lower()
    text = title + " " + desc + " " + location

    score = 5  # base
    reasons = []
    matching = []
    missing = []

    # === INSTANT DISQUALIFIERS === -2 points each
    for avoid in PROFILE["avoid_roles"]:
        if avoid in title:
            score -= 3
            reasons.append(f"wrong role type ({avoid})")
            break

    for avoid_s in PROFILE["avoid_seniority"]:
        if avoid_s in title or avoid_s in desc[:200]:
            score -= 2
            reasons.append(f"too junior ({avoid_s})")
            break

    # === ROLE TITLE MATCH === up to +3
    role_matched = False
    for preferred in PROFILE["preferred_roles"]:
        if preferred in title:
            score += 3
            reasons.append(f"role title match: {preferred}")
            matching.append(preferred)
            role_matched = True
            break
    if not role_matched:
        for preferred in PROFILE["preferred_roles"]:
            if any(word in title for word in preferred.split()):
                score += 1
                reasons.append("partial role match")
                break

    # === STRONG SKILLS === +0.5 each, max +3
    strong_count = 0
    for skill in PROFILE["strong_skills"]:
        if skill in text:
            strong_count += 1
            matching.append(skill)
    skill_bonus = min(3, strong_count * 0.5)
    score += skill_bonus
    if strong_count >= 4:
        reasons.append(f"{strong_count} core skills matched")
    elif strong_count >= 2:
        reasons.append(f"{strong_count} core skills matched")

    # === GOOD SKILLS === +0.25 each, max +1
    good_count = 0
    for skill in PROFILE["good_skills"]:
        if skill in text:
            good_count += 1
            matching.append(skill)
    score += min(1, good_count * 0.25)

    # === REMOTE === +1
    remote_keywords = ["remote", "work from home", "wfh", "distributed", "anywhere", "global remote"]
    is_remote = any(kw in text for kw in remote_keywords)
    if is_remote:
        score += 1
        reasons.append("remote-friendly")
    else:
        score -= 1
        reasons.append("not remote (location: " + location[:30] + ")")

    # === EXPERIENCE LEVEL FIT === +1 if senior/lead/staff, -1 if too senior
    senior_keywords = ["senior", "lead", "sr.", "staff", "principal", "head of"]
    junior_keywords = ["junior", "jr.", "entry", "associate", "graduate", "intern"]
    if any(kw in title for kw in senior_keywords):
        score += 1
        reasons.append("seniority match (senior/lead)")
    elif any(kw in title for kw in junior_keywords):
        score -= 1

    # === AI-SPECIFIC BONUS === +1 if job is clearly AI-focused
    ai_keywords = ["llm", "large language", "openai", "gpt", "generative ai", "langchain",
                   "langgraph", "ai agent", "agentic", "rag", "vector", "fine-tun"]
    ai_count = sum(1 for kw in ai_keywords if kw in text)
    if ai_count >= 3:
        score += 1
        reasons.append("AI-specific role (+)")
    
    # === MISSING CRITICAL SKILLS ===
    for skill in ["tensorflow", "pytorch", "scikit-learn", "deep learning"]:
        if skill in desc and skill not in matching:
            missing.append(skill)
    
    # Clamp to 1-10
    score = max(1, min(10, round(score)))
    reason_str = "; ".join(reasons) if reasons else "generic match"

    return score, reason_str, list(set(matching)), missing


def main():
    jobs_path = DATA_DIR / "jobs.json"
    if not jobs_path.exists():
        print("ERROR: data/jobs.json not found. Run job_discovery.py first.")
        return

    with open(jobs_path, encoding="utf-8") as f:
        jobs = json.load(f)

    print(f"Scoring {len(jobs)} jobs...")
    
    scored = []
    score_dist = {i: 0 for i in range(1, 11)}
    
    for job in jobs:
        score, reason, matching, missing = score_job(job)
        job["score"] = score
        job["score_reason"] = reason
        job["matching_skills"] = matching
        job["missing_skills"] = missing
        if "status" not in job:
            job["status"] = "discovered"
        scored.append(job)
        score_dist[score] = score_dist.get(score, 0) + 1

    # Sort by score descending
    scored.sort(key=lambda x: x.get("score", 0), reverse=True)

    # Save scored jobs
    out_path = DATA_DIR / "scored_jobs.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(scored, f, ensure_ascii=False, indent=2, default=str)

    # Build qualified list (score >= 8) — the TARGET LIST
    qualified = [j for j in scored if j.get("score", 0) >= 8]
    qpath = DATA_DIR / "qualified_jobs.json"
    with open(qpath, "w", encoding="utf-8") as f:
        json.dump(qualified, f, ensure_ascii=False, indent=2, default=str)

    print(f"\nScore Distribution:")
    for s in range(10, 0, -1):
        bar = "#" * score_dist.get(s, 0)
        print(f"  {s}/10: {bar} ({score_dist.get(s, 0)})")

    print(f"\nTotal scored: {len(scored)}")
    print(f"Qualified (score>=8): {len(qualified)}")
    print(f"\nTOP TARGETS:")
    print("-" * 100)
    for j in qualified[:25]:
        rem = "[REMOTE]" if any(r in (j.get("location") or "").lower() for r in ["remote", "wfh", "anywhere"]) else "[ONSITE]"
        print(f"  [{j['score']}/10] {rem} {j.get('title','?')[:45]:<45} @ {j.get('company','?')[:22]:<22} | {j.get('location','')[:25]}")
        print(f"         ID:{j.get('id','')}  URL: {j.get('url','')[:70]}")
        print()


if __name__ == "__main__":
    main()
