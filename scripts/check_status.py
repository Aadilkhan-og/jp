import json
from pathlib import Path

results = json.loads(Path(__file__).parent.parent.joinpath("data/application_results.json").read_text())
print(f"Total: {len(results)} jobs\n")
print(f"{'Icon':<4} {'Job ID':<14} {'Status':<26} {'Steps':<7} {'Title':<42} {'Error'}")
print("-" * 120)
icons = {"submitted": "✅", "dry_run_complete": "🟡", "form_filled_no_submit": "🟠", "error": "❌", "pending": "⏳"}
for r in results:
    s = r.get("status", "?")
    icon = icons.get(s, "❓")
    steps = str(r.get("steps", "?"))
    title = r.get("title", "")[:40]
    err = r.get("error", "")[:50]
    print(f"{icon:<4} {r.get('job_id',''):<14} {s:<26} {steps:<7} {title:<42} {err}")

print()
submitted = sum(1 for r in results if r["status"] == "submitted")
filled = sum(1 for r in results if r["status"] == "form_filled_no_submit")
dry = sum(1 for r in results if r["status"] == "dry_run_complete")
errors = sum(1 for r in results if r["status"] == "error")
print(f"Summary: {submitted} submitted, {filled} filled (no submit), {dry} dry-run, {errors} errors")
