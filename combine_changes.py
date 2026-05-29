"""
Combine and deduplicate:
  1. all_backend_api_changes.tsv (from Slack DMs)
  2. asana_frontend_to_backend.tsv (from Asana)
Output: combined_backend_changes.tsv
"""

import csv
import re
from collections import OrderedDict


def normalize_endpoint(ep):
    """Normalize endpoint for comparison."""
    ep = (ep or "").strip().lower()
    ep = re.sub(r'^https?://[^/]+', '', ep)
    ep = ep.strip("/").replace("//", "/")
    # Remove leading api/ prefix variations
    ep = re.sub(r'^/?(api/)?', '', ep)
    return ep


def normalize_text(t):
    """Normalize task name/change text for fuzzy comparison."""
    t = (t or "").strip().lower()
    # Remove common noise words
    for w in ["fix:", "fix ", "bug:", "shared ", "add ", "update "]:
        t = t.replace(w, "")
    return re.sub(r'\s+', ' ', t).strip()


def read_slack_tsv(path):
    """Read the Slack DM-derived TSV."""
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for r in reader:
            rows.append({
                "date": r.get("Date", ""),
                "task": r.get("Change", ""),
                "type": "",  # Not classified in this file
                "endpoint": r.get("Endpoint", ""),
                "project": "",
                "section": "",
                "status": "From Slack",
                "assignee": r.get("Developer", ""),
                "created_by": "",
                "asana_link": "",
                "source": "Slack DM",
                "dependency": r.get("Dependency", ""),
            })
    return rows


def read_asana_tsv(path):
    """Read the Asana-derived TSV."""
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for r in reader:
            rows.append({
                "date": r.get("Date", ""),
                "task": r.get("Task", ""),
                "type": r.get("Type", ""),
                "endpoint": r.get("Endpoint/Area", ""),
                "project": r.get("Project", ""),
                "section": r.get("Section", ""),
                "status": r.get("Status", ""),
                "assignee": r.get("Assignee", ""),
                "created_by": r.get("Created By", ""),
                "asana_link": r.get("Asana Link", ""),
                "source": "Asana",
                "dependency": "",
            })
    return rows


def find_duplicates(slack_rows, asana_rows):
    """Find Asana rows that duplicate Slack rows (by endpoint or task text similarity)."""
    slack_endpoints = set()
    slack_texts = set()
    for r in slack_rows:
        ep = normalize_endpoint(r["endpoint"])
        if ep and len(ep) > 3:
            slack_endpoints.add(ep)
        txt = normalize_text(r["task"])
        if txt and len(txt) > 10:
            slack_texts.add(txt)

    duplicates = set()
    for i, r in enumerate(asana_rows):
        ep = normalize_endpoint(r["endpoint"])
        txt = normalize_text(r["task"])

        # Check endpoint match
        if ep and len(ep) > 3:
            for sep in slack_endpoints:
                if ep in sep or sep in ep:
                    duplicates.add(i)
                    break

        # Check text similarity (substring match)
        if i not in duplicates and txt and len(txt) > 10:
            for stxt in slack_texts:
                # Check if significant words overlap
                words_a = set(txt.split())
                words_b = set(stxt.split())
                common = words_a & words_b
                if len(common) >= 3 and len(common) / max(len(words_a), 1) > 0.4:
                    duplicates.add(i)
                    break

    return duplicates


def normalize_assignee(name):
    """Clean up assignee names."""
    name = (name or "").strip()
    mapping = {
        "wajidirshad92@gmail.com": "Wajid",
        "ALI Outworker": "Irfan Ali",
    }
    return mapping.get(name, name)


def classify_if_empty(task_text, current_type):
    """Classify task type if not already set."""
    if current_type:
        return current_type
    text = (task_text or "").lower()
    if any(w in text for w in ["new api", "create api", "new endpoint", "add api"]):
        return "New API"
    if any(w in text for w in ["bug", "fix", "error", "issue", "broken", "crash", "not working"]):
        return "Bug Fix"
    if any(w in text for w in ["add", "update", "change", "modify", "enhance", "improve", "filter"]):
        return "Enhancement"
    return "Other"


def main():
    print("Reading Slack DM changes ...")
    slack_rows = read_slack_tsv("all_backend_api_changes.tsv")
    print(f"  {len(slack_rows)} rows from Slack DMs")

    print("Reading Asana tasks ...")
    asana_rows = read_asana_tsv("asana_frontend_to_backend.tsv")
    print(f"  {len(asana_rows)} rows from Asana")

    print("Finding duplicates ...")
    dup_indices = find_duplicates(slack_rows, asana_rows)
    print(f"  {len(dup_indices)} Asana tasks overlap with Slack DM entries")

    # Merge: Slack rows first (enriched), then unique Asana rows
    # For duplicates, keep the Slack version but enrich with Asana link
    for idx in dup_indices:
        asana_row = asana_rows[idx]
        # Try to find matching Slack row and add Asana link
        ep = normalize_endpoint(asana_row["endpoint"])
        for sr in slack_rows:
            sep = normalize_endpoint(sr["endpoint"])
            if ep and sep and (ep in sep or sep in ep):
                if not sr["asana_link"]:
                    sr["asana_link"] = asana_row["asana_link"]
                    sr["project"] = asana_row["project"]
                    sr["created_by"] = asana_row["created_by"]
                break

    # Unique Asana rows (not duplicates)
    unique_asana = [r for i, r in enumerate(asana_rows) if i not in dup_indices]
    print(f"  {len(unique_asana)} unique Asana tasks to add")

    # Combine
    combined = slack_rows + unique_asana
    # Sort by date
    combined.sort(key=lambda x: x.get("date", ""))

    # Write output
    output = "combined_backend_changes.tsv"
    print(f"\nWriting {output} ...")
    with open(output, "w", encoding="utf-8", newline="") as f:
        f.write("Date\tTask/Change\tType\tEndpoint\tProject\tSection\tStatus\tAssignee\tCreated By\tSource\tDependency\tAsana Link\n")
        for r in combined:
            assignee = normalize_assignee(r["assignee"])
            task_type = classify_if_empty(r["task"], r["type"])
            line = "\t".join([
                r["date"],
                (r["task"] or "").replace("\t", " ").replace("\n", " "),
                task_type,
                r["endpoint"],
                r.get("project", ""),
                r.get("section", ""),
                r["status"],
                assignee,
                r.get("created_by", ""),
                r["source"],
                r.get("dependency", ""),
                r.get("asana_link", ""),
            ])
            f.write(line + "\n")

    print(f"  Done! {len(combined)} total rows saved")
    print(f"    From Slack DMs: {len(slack_rows)}")
    print(f"    From Asana (unique): {len(unique_asana)}")
    print(f"    Duplicates removed: {len(dup_indices)}")


if __name__ == "__main__":
    main()
