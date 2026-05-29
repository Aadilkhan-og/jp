import json

with open('data/scored_jobs.json') as f:
    scored = json.load(f)
with open('data/application_results.json') as f:
    results = json.load(f)

applied_ids = {r['job_id'] for r in results if r.get('status') == 'submitted'}
high_score = [j for j in scored if j.get('score', 0) >= 8]
not_applied = [j for j in high_score if j.get('id') not in applied_ids]

print(f"Total scored jobs: {len(scored)}")
print(f"Score>=8 (high chance): {len(high_score)}")
print(f"Already applied: {len(applied_ids)}")
print(f"High score not yet applied: {len(not_applied)}")
print()
print("TOP CANDIDATES (score>=8, not applied yet):")
print("-" * 90)
for j in sorted(not_applied, key=lambda x: x.get('score', 0), reverse=True)[:20]:
    score = j.get('score', 0)
    title = j.get('title', 'Unknown')[:40]
    company = j.get('company', 'Unknown')[:25]
    loc = j.get('location', 'Unknown')[:20]
    job_id = j.get('id', '')
    url = j.get('url', '')[:60]
    print(f"  [{score}/10] {title:<42} | {company:<25} | {loc}")
    print(f"         {job_id} | {url}")
    print()
