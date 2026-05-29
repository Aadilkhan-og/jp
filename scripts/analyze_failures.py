import json

with open("../data/application_results.json") as f:
    data = json.load(f)

errors = [r for r in data if r["status"] == "error"]
login_req = [r for r in data if r["status"] == "login_required"]

print(f"=== ERRORS ({len(errors)}) ===\n")
for r in errors:
    err = r.get("error", "")[:200]
    jid = r["job_id"]
    title = r.get("title", "")
    steps = r.get("steps", "?")
    url = r.get("url", "")[:120]
    print(f"  {jid} | {title}")
    print(f"    Steps: {steps}")
    print(f"    Error: {err}")
    print(f"    URL: {url}")
    print()

print(f"\n=== LOGIN REQUIRED ({len(login_req)}) ===\n")
for r in login_req:
    jid = r["job_id"]
    title = r.get("title", "")
    url = r.get("url", "")[:120]
    print(f"  {jid} | {title}")
    print(f"    URL: {url}")
    print()

# Categorize errors
timeout_count = sum(1 for r in errors if "timed out" in r.get("error", ""))
empty_count = sum(1 for r in errors if not r.get("error", "").strip())
other = [r for r in errors if "timed out" not in r.get("error", "") and r.get("error", "").strip()]
print(f"\n=== ERROR CATEGORIES ===")
print(f"  Browser timeout: {timeout_count}")
print(f"  Empty error: {empty_count}")
print(f"  Other: {len(other)}")
for r in other:
    print(f"    {r['job_id']}: {r.get('error', '')[:200]}")
