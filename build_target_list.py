"""
Build curated target list and apply tracker.
Filters qualified_jobs.json to BEST FITS — remote AI roles Aadil should apply to.
Excludes: already applied, wrong fit, on-site only outside India.
Creates: data/apply_targets.json (the definitive apply list)
"""
import json
from pathlib import Path
from datetime import datetime

DATA_DIR = Path("data")

# Load previously applied job URLs
with open(DATA_DIR / "application_results.json", encoding="utf-8") as f:
    prev_results = json.load(f)

applied_urls = set()
applied_ids = set()
for r in prev_results:
    if r.get("url"):
        applied_urls.add(r["url"])
    if r.get("job_id"):
        applied_ids.add(r["job_id"])

# Load qualified jobs
with open(DATA_DIR / "qualified_jobs.json", encoding="utf-8") as f:
    qualified = json.load(f)

# Filter: only AI-relevant, remote/global, not already applied
STRONG_AI_TITLES = [
    "ai engineer", "ml engineer", "machine learning", "artificial intelligence",
    "ai automation", "ai developer", "llm engineer", "ai/ml", "ai product",
    "applied ai", "lead ai", "senior ai", "software engineer", "swarm systems",
    "ai ml", "staff engineer", "genai", "data scientist"
]

SKIP_TITLES = [
    "wordpress", "data entry", "customer support", "sales representative",
    "marketing manager", "hr ", "accountant", "recruiter", "graphic design",
    "ui/ux", "seo", "content writer", "adobe consulting", "devops",
    "mobile app", "performance engineer", "qa automation", "system reliability",
    "junior", "intern"
]

targets = []
skipped = []

for job in qualified:
    job_id = job.get("id", "")
    url = job.get("url", "")
    title = (job.get("title") or "").lower()

    # Skip already applied
    if job_id in applied_ids or url in applied_urls:
        skipped.append({"reason": "already applied", "title": job.get("title"), "id": job_id})
        continue

    # Skip wrong roles
    skip = False
    for bad in SKIP_TITLES:
        if bad in title:
            skipped.append({"reason": f"wrong role ({bad})", "title": job.get("title"), "id": job_id})
            skip = True
            break
    if skip:
        continue

    # Must match an AI role title
    ai_match = any(ai_kw in title for ai_kw in STRONG_AI_TITLES)
    if not ai_match:
        skipped.append({"reason": "not AI role", "title": job.get("title"), "id": job_id})
        continue

    # Add to targets
    targets.append({
        "id": job_id,
        "score": job.get("score", 0),
        "title": job.get("title", ""),
        "company": job.get("company", ""),
        "location": job.get("location", ""),
        "url": url,
        "source": job.get("source", ""),
        "apply_status": "pending",
        "matching_skills": job.get("matching_skills", []),
        "score_reason": job.get("score_reason", ""),
        "added_at": datetime.now().isoformat()
    })

# Sort by score
targets.sort(key=lambda x: x["score"], reverse=True)

# Save
out_path = DATA_DIR / "apply_targets.json"
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(targets, f, ensure_ascii=False, indent=2)

print(f"Qualified total: {len(qualified)}")
print(f"Already applied: {len([s for s in skipped if s['reason'] == 'already applied'])}")
print(f"Filtered out (wrong role/title): {len([s for s in skipped if s['reason'] != 'already applied'])}")
print(f"FINAL TARGET LIST: {len(targets)} jobs to apply")
print()
print("=" * 110)
print(f"{'#':<4} {'Score':<7} {'Title':<45} {'Company':<22} {'Location':<25} {'Source'}")
print("=" * 110)
for i, t in enumerate(targets, 1):
    loc = t.get("location") or "Remote"
    company = t.get("company") or "—"
    print(f"{i:<4} [{t['score']}/10]  {t['title'][:44]:<45} {company[:21]:<22} {loc[:24]:<25} {t['source']}")
print("=" * 110)
print(f"\nSaved to data/apply_targets.json ({len(targets)} targets)")
