"""
Scrape Asana tasks CREATED BY specific users (Aadil Khan, Mihir Gupta, Rajnish).
Uses Asana search API to filter by creator.
Outputs backend tasks to TSV for Google Sheets.
"""

import json
import os
import sys
import re

import requests

ASANA_BASE = "https://app.asana.com/api/1.0"
TOKEN = os.environ.get("ASANA_TOKEN", "")
WORKSPACE_GID = "1208184324533131"

# Target creators (case-insensitive partial match on name or email)
TARGET_CREATORS = ["aadil", "mihir", "rajnish"]

OUTPUT_FILE = "asana_created_by_backend.tsv"
OUTPUT_JSON = "asana_created_by_raw.json"


def asana_get(url_or_endpoint, params=None):
    if url_or_endpoint.startswith("http"):
        url = url_or_endpoint
    else:
        url = f"{ASANA_BASE}/{url_or_endpoint}"
    headers = {"Authorization": f"Bearer {TOKEN}"}
    all_data = []
    while True:
        resp = requests.get(url, headers=headers, params=params or {}, timeout=30)
        if resp.status_code != 200:
            print(f"ERROR [{resp.status_code}]: {url}")
            print(resp.text[:500])
            sys.exit(1)
        body = resp.json()
        data = body.get("data", [])
        if isinstance(data, list):
            all_data.extend(data)
        else:
            return data
        next_page = body.get("next_page")
        if next_page and next_page.get("uri"):
            url = next_page["uri"]
            params = None
        else:
            break
    return all_data


def get_users():
    return asana_get(f"workspaces/{WORKSPACE_GID}/users", {"opt_fields": "name,email"})


def find_target_users(users):
    found = {}
    for user in users:
        name = (user.get("name") or "").lower()
        email = (user.get("email") or "").lower()
        combined = name + " " + email
        for target in TARGET_CREATORS:
            if target in combined:
                found[user["gid"]] = user["name"]
    return found


def search_tasks_by_creator(creator_gid, creator_name):
    """Use Asana search API to find tasks created by a user, handling the 100-result limit with date windowing."""
    print(f"  Searching tasks created by {creator_name} ({creator_gid}) ...")
    all_tasks = []
    # Asana search caps at 100. Use date windows to get all results.
    import datetime
    start_date = datetime.date(2024, 1, 1)
    end_date = datetime.date.today()
    window_months = 3

    current = start_date
    while current < end_date:
        next_date = current + datetime.timedelta(days=window_months * 30)
        if next_date > end_date:
            next_date = end_date + datetime.timedelta(days=1)

        tasks = asana_get(f"workspaces/{WORKSPACE_GID}/tasks/search", {
            "created_by.any": creator_gid,
            "created_at.after": current.isoformat(),
            "created_at.before": next_date.isoformat(),
            "opt_fields": "name,completed,completed_at,created_at,due_on,modified_at,notes,assignee.name,projects.name,tags.name,memberships.section.name,created_by.name",
            "limit": 100,
            "sort_by": "created_at",
            "sort_ascending": "true",
        })
        all_tasks.extend(tasks)
        if tasks:
            print(f"    {current} to {next_date}: {len(tasks)} tasks")
        current = next_date

    # Deduplicate by gid
    seen = set()
    unique = []
    for t in all_tasks:
        if t["gid"] not in seen:
            seen.add(t["gid"])
            unique.append(t)

    print(f"    Total: {len(unique)} tasks")
    return unique


def is_backend_task(task):
    name = (task.get("name") or "").lower()
    notes = (task.get("notes") or "").lower()
    text = name + " " + notes

    projects = [p.get("name", "").lower() for p in task.get("projects", [])]
    sections = []
    for m in task.get("memberships", []):
        sec = m.get("section", {})
        if sec:
            sections.append((sec.get("name") or "").lower())
    tags = [t.get("name", "").lower() for t in task.get("tags", [])]
    all_text = text + " " + " ".join(projects) + " " + " ".join(sections) + " " + " ".join(tags)

    backend_keywords = [
        "api", "endpoint", "backend", "server", "database", "db", "migration",
        "fix", "bug", "error", "issue", "crash", "broken", "500",
        "laravel", "php", "controller", "middleware", "route",
        "payment", "stripe", "braintree", "authorize", "gateway",
        "ticket", "subscription", "customer", "order", "invoice",
        "cors", "token", "auth", "login", "jwt", "refresh",
        "query", "sql", "table", "column", "field", "filter",
        "response", "payload", "validation", "encrypt", "decrypt",
    ]
    return any(kw in all_text for kw in backend_keywords)


def classify_change(task):
    name = (task.get("name") or "").lower()
    notes = (task.get("notes") or "").lower()
    text = name + " " + notes
    if any(w in text for w in ["new api", "create api", "new endpoint", "add api", "add endpoint"]):
        return "New API"
    if any(w in text for w in ["bug", "fix", "error", "issue", "broken", "crash", "not working", "failing", "wrong"]):
        return "Bug Fix"
    if any(w in text for w in ["add", "update", "change", "modify", "enhance", "improve", "filter", "field"]):
        return "Enhancement"
    return "Other"


def main():
    if not TOKEN:
        print("ERROR: ASANA_TOKEN not set.")
        sys.exit(1)

    print("[1/4] Finding users (Aadil, Mihir, Rajnish) ...")
    users = get_users()
    target_users = find_target_users(users)
    if not target_users:
        print("ERROR: Could not find target users.")
        print(f"  Available: {[u['name'] for u in users[:30]]}")
        sys.exit(1)
    for gid, name in target_users.items():
        print(f"  Found: {name} ({gid})")

    print(f"\n[2/4] Searching tasks created by each user ...")
    all_tasks = []
    for user_gid, user_name in target_users.items():
        tasks = search_tasks_by_creator(user_gid, user_name)
        for t in tasks:
            t["_creator_name"] = user_name
        all_tasks.extend(tasks)

    print(f"\n  Total tasks fetched: {len(all_tasks)}")

    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(all_tasks, f, indent=2, ensure_ascii=False)
    print(f"  Raw JSON saved to {OUTPUT_JSON}")

    backend_tasks = [t for t in all_tasks if is_backend_task(t)]
    print(f"  Backend-related tasks: {len(backend_tasks)}")

    print(f"\n[3/4] Writing {OUTPUT_FILE} ...")
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("Date\tTask\tType\tEndpoint/Area\tProject\tSection\tStatus\tAssignee\tCreated By\tAsana Link\n")
        for t in sorted(backend_tasks, key=lambda x: x.get("created_at", "")):
            date = (t.get("created_at") or "")[:10]
            name = (t.get("name") or "").replace("\t", " ").replace("\n", " ")
            change_type = classify_change(t)
            completed = "Completed" if t.get("completed") else "Open"

            notes = t.get("notes") or ""
            endpoint = ""
            api_match = re.search(r'(?:api/\S+|/api/\S+)', notes + " " + name, re.IGNORECASE)
            if api_match:
                endpoint = api_match.group(0)[:80]

            projects = ", ".join(p.get("name", "") for p in t.get("projects", []))
            sections = ", ".join(
                m.get("section", {}).get("name", "")
                for m in t.get("memberships", [])
                if m.get("section", {}).get("name")
            )
            assignee = ""
            if t.get("assignee"):
                assignee = t["assignee"].get("name", "")
            creator = t.get("_creator_name", "")
            link = f"https://app.asana.com/0/0/{t['gid']}"

            f.write(f"{date}\t{name}\t{change_type}\t{endpoint}\t{projects}\t{sections}\t{completed}\t{assignee}\t{creator}\t{link}\n")

    print(f"  Done! {len(backend_tasks)} backend tasks saved to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
