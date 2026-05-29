"""
Combine and deduplicate:
  1. combined_backend_changes.tsv (Aadil Slack DMs + Asana, 82 entries)
  2. rajnish_backend_api_changes.tsv (Rajnish Slack DMs, 173 entries)
Output: master_backend_changes.tsv
"""

import csv
import re


def normalize_endpoint(ep):
    ep = (ep or "").strip().lower()
    ep = re.sub(r'^https?://[^/]+', '', ep)
    ep = ep.strip("/").replace("//", "/")
    ep = re.sub(r'^/?(api/)?', '', ep)
    return ep


def normalize_text(t):
    t = (t or "").strip().lower()
    for w in ["fix:", "fix ", "bug:", "shared ", "add ", "update ", "created ", "added "]:
        t = t.replace(w, "")
    return re.sub(r'\s+', ' ', t).strip()


def read_combined_tsv(path):
    """Read combined_backend_changes.tsv (12-column format)."""
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for r in reader:
            rows.append({
                "date": r.get("Date", ""),
                "task": r.get("Task/Change", ""),
                "type": r.get("Type", ""),
                "endpoint": r.get("Endpoint", ""),
                "project": r.get("Project", ""),
                "section": r.get("Section", ""),
                "status": r.get("Status", ""),
                "assignee": r.get("Assignee", ""),
                "created_by": r.get("Created By", ""),
                "source": r.get("Source", ""),
                "dependency": r.get("Dependency", ""),
                "asana_link": r.get("Asana Link", ""),
            })
    return rows


def read_rajnish_tsv(path):
    """Read rajnish_backend_api_changes.tsv (4-column format)."""
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for r in reader:
            rows.append({
                "date": r.get("Date", ""),
                "task": r.get("Change", ""),
                "type": "",
                "endpoint": r.get("Endpoint", ""),
                "project": "",
                "section": "",
                "status": "From Slack",
                "assignee": r.get("Developer", ""),
                "created_by": "Rajnish",
                "source": "Slack DM (Rajnish)",
                "dependency": "",
                "asana_link": "",
            })
    return rows


def classify_type(task_text, current_type):
    if current_type:
        return current_type
    text = (task_text or "").lower()
    if any(w in text for w in ["new api", "create api", "new endpoint", "add api", "created"]):
        return "New API"
    if any(w in text for w in ["bug", "fix", "error", "issue", "broken", "crash", "not working"]):
        return "Bug Fix"
    if any(w in text for w in ["add", "update", "change", "modify", "enhance", "improve", "filter"]):
        return "Enhancement"
    return "Other"


def is_duplicate(row, existing_rows):
    """Check if row is a duplicate of any existing row."""
    ep = normalize_endpoint(row["endpoint"])
    txt = normalize_text(row["task"])
    date = row["date"].strip()

    for er in existing_rows:
        e_ep = normalize_endpoint(er["endpoint"])
        e_txt = normalize_text(er["task"])
        e_date = er["date"].strip()

        # Same date + same endpoint (if both non-trivial)
        if date and e_date and date == e_date:
            if ep and e_ep and len(ep) > 3 and len(e_ep) > 3:
                if ep in e_ep or e_ep in ep:
                    return True

        # Same endpoint + high text similarity (regardless of date)
        if ep and e_ep and len(ep) > 3 and len(e_ep) > 3:
            if ep == e_ep or (ep in e_ep or e_ep in ep):
                # Check text overlap
                if txt and e_txt:
                    words_a = set(txt.split())
                    words_b = set(e_txt.split())
                    common = words_a & words_b
                    if len(common) >= 3 and len(common) / max(len(words_a), 1) > 0.35:
                        return True

        # Very similar text (even without endpoint match)
        if txt and e_txt and len(txt) > 15 and len(e_txt) > 15:
            words_a = set(txt.split())
            words_b = set(e_txt.split())
            common = words_a & words_b
            if len(common) >= 5 and len(common) / max(len(words_a), len(words_b)) > 0.5:
                return True

    return False


def main():
    print("Reading combined_backend_changes.tsv (Aadil + Asana) ...")
    combined = read_combined_tsv("combined_backend_changes.tsv")
    print(f"  {len(combined)} rows")

    print("Reading rajnish_backend_api_changes.tsv ...")
    rajnish = read_rajnish_tsv("rajnish_backend_api_changes.tsv")
    print(f"  {len(rajnish)} rows")

    # Start with combined rows, then add non-duplicate Rajnish rows
    master = list(combined)
    dupes = 0
    added = 0

    for row in rajnish:
        if is_duplicate(row, master):
            dupes += 1
        else:
            row["type"] = classify_type(row["task"], row["type"])
            master.append(row)
            added += 1

    print(f"\nDeduplication results:")
    print(f"  Rajnish duplicates found: {dupes}")
    print(f"  Rajnish unique rows added: {added}")
    print(f"  Total master rows: {len(master)}")

    # Sort by date
    master.sort(key=lambda r: r.get("date", "") or "9999")

    # Write output
    fields = ["Date", "Task/Change", "Type", "Endpoint", "Project", "Section",
              "Status", "Assignee", "Created By", "Source", "Dependency", "Asana Link"]
    keys = ["date", "task", "type", "endpoint", "project", "section",
            "status", "assignee", "created_by", "source", "dependency", "asana_link"]

    out = "master_backend_changes.tsv"
    with open(out, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter="\t")
        writer.writerow(fields)
        for row in master:
            writer.writerow([row.get(k, "") for k in keys])

    print(f"\nWritten to {out}")


if __name__ == "__main__":
    main()
