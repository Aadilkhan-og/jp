import json

data = json.load(open("../data/application_results.json"))

print("=" * 80)
print("ERRORS (agent crashed or failed)")
print("=" * 80)
for r in data:
    if r["status"] == "error":
        jid = r["job_id"]
        title = r.get("title", "")
        steps = r.get("steps", "?")
        err = r.get("error", "")[:200]
        agent = r.get("agent_result", "")[:400]
        errs = r.get("errors", [])
        print(f"\n--- {jid} | {title} ---")
        print(f"  Steps: {steps}")
        if err:
            print(f"  Error: {err}")
        if agent:
            print(f"  Agent Result: {agent}")
        for e in errs[:3]:
            print(f"  Error Detail: {e[:250]}")

print("\n" + "=" * 80)
print("FORM_FILLED_NO_SUBMIT (form filled but submit failed)")
print("=" * 80)
for r in data:
    if r["status"] == "form_filled_no_submit":
        jid = r["job_id"]
        title = r.get("title", "")
        steps = r.get("steps", "?")
        agent = r.get("agent_result", "")[:400]
        errs = r.get("errors", [])
        print(f"\n--- {jid} | {title} ---")
        print(f"  Steps: {steps}")
        if agent:
            print(f"  Agent Result: {agent}")
        for e in errs[:3]:
            print(f"  Error Detail: {e[:250]}")

print("\n" + "=" * 80)
print("LOGIN_REQUIRED")
print("=" * 80)
for r in data:
    if r["status"] == "login_required":
        jid = r["job_id"]
        title = r.get("title", "")
        agent = r.get("agent_result", "")[:400]
        print(f"\n--- {jid} | {title} ---")
        if agent:
            print(f"  Agent Result: {agent}")
