import json

jobs = json.load(open("../data/scored_jobs.json"))
print("SCORE | RECOMMENDATION | TITLE")
print("-" * 70)
for j in jobs:
    score = j.get("score", 0)
    rec = j.get("recommendation", "?")
    title = j.get("title", "?")[:40]
    reason = j.get("score_reason", "")[:50]
    print(f"  {score}   | {rec:14s} | {title}")
    if reason:
        print(f"        {reason}")
