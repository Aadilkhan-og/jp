"""
Scrape Asana tasks that are:
  - Created by frontend team: Aadil Khan, Mihir Gupta, Rajnish
  - Assigned to backend team: Robin, Wajid, Irfan (ALI Outworker)
  - Status: Completed or In Review
  - Backend-related: API, bug fix, etc.
"""

import json
import os
import sys
import re
import datetime

import requests

ASANA_BASE = "https://app.asana.com/api/1.0"
TOKEN = os.environ.get("ASANA_TOKEN", "")
WORKSPACE_GID = "1208184324533131"

# Known user GIDs from previous runs
CREATORS = {
    "1208185012001295": "Aadil Khan",
    "1208182298634836": "Mihir Gupta",
    "1208642327490695": "Rajnish",
}

ASSIGNEES = {
    "1209252823200474": "Robin",
    "1201917790439725": "Wajid",
    "1208114104584102": "Irfan Ali",
}

OUTPUT_FILE = "asana_frontend_to_backend.tsv"
OUTPUT_JSON = "asana_frontend_to_backend_raw.json"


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


def search_tasks(creator_gid, creator_name):
    """Search tasks created by a frontend dev, assigned to any backend dev."""
    print(f"  Searching tasks created by {creator_name} ...")
    all_tasks = []
    assignee_gids = ",".join(ASSIGNEES.keys())

    start_date = datetime.date(2024, 1, 1)
    end_date = datetime.date.today()
    window_days = 60

    current = start_date
    while current < end_date:
        next_date = current + datetime.timedelta(days=window_days)
        if next_date > end_date:
            next_date = end_date + datetime.timedelta(days=1)

        tasks = asana_get(f"workspaces/{WORKSPACE_GID}/tasks/search", {
            "created_by.any": creator_gid,
            "assignee.any": assignee_gids,
            "created_at.after": current.isoformat(),
            "created_at.before": next_date.isoformat(),
            "opt_fields": "name,completed,completed_at,created_at,due_on,modified_at,notes,assignee.name,projects.name,tags.name,memberships.section.name",
            "limit": 100,
            "sort_by": "created_at",
            "sort_ascending": "true",
        })
        if tasks:
            all_tasks.extend(tasks)
            print(f"    {current} to {next_date}: {len(tasks)} tasks")
        current = next_date

    # Deduplicate
    seen = set()
    unique = []
    for t in all_tasks:
        if t["gid"] not in seen:
            seen.add(t["gid"])
            unique.append(t)

    print(f"    Total for {creator_name}: {len(unique)} tasks")
    return unique


def is_backend_task(task):
    name = (task.get("name") or "").lower()
    notes = (task.get("notes") or "").lower()
    text = name + " " + notes
    projects = " ".join(p.get("name", "").lower() for p in task.get("projects", []))
    sections = " ".join(
        (m.get("section", {}).get("name") or "").lower()
        for m in task.get("memberships", [])
    )
    tags = " ".join(t.get("name", "").lower() for t in task.get("tags", []))
    all_text = text + " " + projects + " " + sections + " " + tags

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


def get_status(task):
    """Determine task status from completed flag and section name."""
    if task.get("completed"):
        return "Completed"
    for m in task.get("memberships", []):
        sec_name = (m.get("section", {}).get("name") or "").lower()
        if "review" in sec_name or "done" in sec_name or "complete" in sec_name:
            return "In Review"
        if "progress" in sec_name:
            return "In Progress"
    return "Open"


def is_completed_or_review(task):
    status = get_status(task)
    return status in ("Completed", "In Review")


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

    print("[1/4] Fetching tasks created by frontend team, assigned to backend team ...")
    all_tasks = []
    for creator_gid, creator_name in CREATORS.items():
        tasks = search_tasks(creator_gid, creator_name)
        for t in tasks:
            t["_creator_name"] = creator_name
        all_tasks.extend(tasks)

    print(f"\n  Total tasks: {len(all_tasks)}")

    # Filter: backend related
    backend_tasks = [t for t in all_tasks if is_backend_task(t)]
    print(f"  Backend-related: {len(backend_tasks)}")

    # Filter: completed or in review
    final_tasks = [t for t in backend_tasks if is_completed_or_review(t)]
    print(f"  Completed / In Review: {len(final_tasks)}")

    # Save raw JSON
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(final_tasks, f, indent=2, ensure_ascii=False)
    print(f"  Raw JSON saved to {OUTPUT_JSON}")

    print(f"\n[2/4] Writing {OUTPUT_FILE} ...")
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("Date\tTask\tType\tEndpoint/Area\tProject\tSection\tStatus\tAssignee\tCreated By\tAsana Link\n")
        for t in sorted(final_tasks, key=lambda x: x.get("created_at", "")):
            date = (t.get("created_at") or "")[:10]
            name = (t.get("name") or "").replace("\t", " ").replace("\n", " ")
            change_type = classify_change(t)
            status = get_status(t)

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
            assignee = (t.get("assignee") or {}).get("name", "")
            creator = t.get("_creator_name", "")
            link = f"https://app.asana.com/0/0/{t['gid']}"

            f.write(f"{date}\t{name}\t{change_type}\t{endpoint}\t{projects}\t{sections}\t{status}\t{assignee}\t{creator}\t{link}\n")

    print(f"  Done! {len(final_tasks)} tasks saved to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
