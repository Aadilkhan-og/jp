"""
Scrape Asana tasks assigned to Robin, Irfan Ali, and Wajid.
Filters for backend changes (new API, bug fix, etc.)
Outputs to a TSV file for Google Sheets.

Usage:
    $env:ASANA_TOKEN = "your-token"
    python scrape_asana.py
"""

import json
import os
import sys
import re
from datetime import datetime

import requests

ASANA_BASE = "https://app.asana.com/api/1.0"
TOKEN = os.environ.get("ASANA_TOKEN", "")

# Target assignees (case-insensitive partial match on name or email)
TARGET_NAMES = ["robin", "irfan", "wajid", "ali outworker"]

# Output file
OUTPUT_FILE = "asana_backend_changes.tsv"
OUTPUT_JSON = "asana_tasks_raw.json"


def asana_get(endpoint, params=None):
    url = f"{ASANA_BASE}/{endpoint}"
    headers = {"Authorization": f"Bearer {TOKEN}"}
    all_data = []
    while True:
        resp = requests.get(url, headers=headers, params=params or {}, timeout=30)
        if resp.status_code != 200:
            print(f"ERROR [{resp.status_code}]: {endpoint}")
            print(resp.text[:500])
            sys.exit(1)
        body = resp.json()
        data = body.get("data", [])
        if isinstance(data, list):
            all_data.extend(data)
        else:
            return data  # single object
        # Handle pagination
        next_page = body.get("next_page")
        if next_page and next_page.get("uri"):
            url = next_page["uri"]
            params = None  # URI already has params
        else:
            break
    return all_data


def get_workspaces():
    return asana_get("workspaces")


def get_users(workspace_gid):
    return asana_get(f"workspaces/{workspace_gid}/users", {"opt_fields": "name,email"})


def find_target_users(users):
    found = {}
    for user in users:
        name = user.get("name", "").lower()
        email = (user.get("email") or "").lower()
        combined = name + " " + email
        for target in TARGET_NAMES:
            if target in combined:
                found[user["gid"]] = user["name"]
    return found


def get_tasks_for_user(workspace_gid, user_gid, user_name):
    """Fetch all tasks assigned to a user in the workspace."""
    print(f"  Fetching tasks for {user_name} ({user_gid}) ...")
    tasks = asana_get("tasks", {
        "assignee": user_gid,
        "workspace": workspace_gid,
        "opt_fields": "name,completed,completed_at,created_at,due_on,modified_at,notes,assignee.name,projects.name,tags.name,custom_fields.name,custom_fields.display_value,memberships.section.name",
        "limit": 100,
    })
    print(f"    Found {len(tasks)} tasks")
    return tasks


def is_backend_task(task):
    """Heuristic: check if a task is backend-related."""
    name = (task.get("name") or "").lower()
    notes = (task.get("notes") or "").lower()
    text = name + " " + notes

    # Check project names
    projects = [p.get("name", "").lower() for p in task.get("projects", [])]
    proj_text = " ".join(projects)

    # Check section names
    sections = []
    for m in task.get("memberships", []):
        sec = m.get("section", {})
        if sec:
            sections.append((sec.get("name") or "").lower())
    sec_text = " ".join(sections)

    # Check tags
    tags = [t.get("name", "").lower() for t in task.get("tags", [])]
    tag_text = " ".join(tags)

    all_text = text + " " + proj_text + " " + sec_text + " " + tag_text

    # Backend keywords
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

    for kw in backend_keywords:
        if kw in all_text:
            return True
    return False


def classify_change(task):
    """Classify as New API, Bug Fix, Enhancement, or Other."""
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
        print("ERROR: ASANA_TOKEN environment variable not set.")
        sys.exit(1)

    print("[1/4] Getting workspaces ...")
    workspaces = get_workspaces()
    if not workspaces:
        print("ERROR: No workspaces found.")
        sys.exit(1)

    for ws in workspaces:
        print(f"  Workspace: {ws['name']} ({ws['gid']})")

    # Use first workspace (or iterate all)
    workspace_gid = workspaces[0]["gid"]

    print(f"\n[2/4] Finding users (Robin, Irfan, Wajid) in workspace {workspace_gid} ...")
    users = get_users(workspace_gid)
    target_users = find_target_users(users)
    if not target_users:
        print("ERROR: Could not find any target users.")
        print(f"  Available users: {[u['name'] for u in users[:20]]}")
        sys.exit(1)
    for gid, name in target_users.items():
        print(f"  Found: {name} ({gid})")

    print(f"\n[3/4] Fetching tasks ...")
    all_tasks = []
    for user_gid, user_name in target_users.items():
        tasks = get_tasks_for_user(workspace_gid, user_gid, user_name)
        for t in tasks:
            t["_assignee_name"] = user_name
        all_tasks.extend(tasks)

    print(f"\n  Total tasks fetched: {len(all_tasks)}")

    # Save raw JSON
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(all_tasks, f, indent=2, ensure_ascii=False)
    print(f"  Raw JSON saved to {OUTPUT_JSON}")

    # Filter for backend tasks
    backend_tasks = [t for t in all_tasks if is_backend_task(t)]
    print(f"  Backend-related tasks: {len(backend_tasks)}")

    print(f"\n[4/4] Writing {OUTPUT_FILE} ...")
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("Date\tTask\tType\tEndpoint/Area\tProject\tSection\tStatus\tAssignee\tAsana Link\n")
        for t in sorted(backend_tasks, key=lambda x: x.get("created_at", "")):
            date = (t.get("created_at") or "")[:10]
            name = (t.get("name") or "").replace("\t", " ").replace("\n", " ")
            change_type = classify_change(t)
            completed = "Completed" if t.get("completed") else "Open"

            # Extract endpoint from notes if possible
            notes = t.get("notes") or ""
            endpoint = ""
            api_match = re.search(r'(?:api/\S+|/api/\S+)', notes, re.IGNORECASE)
            if api_match:
                endpoint = api_match.group(0)[:80]
            elif re.search(r'(?:api/\S+|/api/\S+)', name, re.IGNORECASE):
                api_match = re.search(r'(?:api/\S+|/api/\S+)', name, re.IGNORECASE)
                endpoint = api_match.group(0)[:80]

            projects = ", ".join(p.get("name", "") for p in t.get("projects", []))
            sections = ", ".join(
                m.get("section", {}).get("name", "")
                for m in t.get("memberships", [])
                if m.get("section", {}).get("name")
            )
            assignee = t.get("_assignee_name", "")
            link = f"https://app.asana.com/0/0/{t['gid']}"

            f.write(f"{date}\t{name}\t{change_type}\t{endpoint}\t{projects}\t{sections}\t{completed}\t{assignee}\t{link}\n")

    print(f"  Done! {len(backend_tasks)} backend tasks saved to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
