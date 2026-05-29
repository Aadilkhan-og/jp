"""Export Slack DM history for a given user (with thread replies)."""
import json
import os
import sys
import re

import requests

SLACK_API_BASE = "https://slack.com/api"


def get_token():
    token = os.environ.get("SLACK_USER_TOKEN")
    if not token:
        print("ERROR: SLACK_USER_TOKEN environment variable is not set.")
        sys.exit(1)
    return token


def slack_get(endpoint, token, params=None):
    url = f"{SLACK_API_BASE}/{endpoint}"
    headers = {"Authorization": f"Bearer {token}"}
    resp = requests.get(url, headers=headers, params=params or {}, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    if not data.get("ok"):
        error = data.get("error", "unknown_error")
        print(f"ERROR: Slack API '{endpoint}' failed: {error}")
        sys.exit(1)
    return data


def find_user_id(token, display_name):
    cursor = None
    while True:
        params = {"limit": 200}
        if cursor:
            params["cursor"] = cursor
        data = slack_get("users.list", token, params)
        for member in data.get("members", []):
            profile = member.get("profile", {})
            real_name = profile.get("real_name", "")
            disp_name = profile.get("display_name", "")
            if display_name.lower() in (real_name.lower(), disp_name.lower()):
                return member["id"]
        cursor = data.get("response_metadata", {}).get("next_cursor", "")
        if not cursor:
            break
    print(f'ERROR: Could not find user "{display_name}".')
    sys.exit(1)


def find_dm_channel(token, user_id):
    cursor = None
    while True:
        params = {"types": "im", "limit": 200}
        if cursor:
            params["cursor"] = cursor
        data = slack_get("conversations.list", token, params)
        for channel in data.get("channels", []):
            if channel.get("user") == user_id:
                return channel["id"]
        cursor = data.get("response_metadata", {}).get("next_cursor", "")
        if not cursor:
            break
    print(f"ERROR: Could not find DM channel with user {user_id}.")
    sys.exit(1)


def fetch_all_messages(token, channel_id):
    all_messages = []
    cursor = None
    page = 1
    while True:
        params = {"channel": channel_id, "limit": 200}
        if cursor:
            params["cursor"] = cursor
        data = slack_get("conversations.history", token, params)
        messages = data.get("messages", [])
        all_messages.extend(messages)
        print(f"  Page {page}: {len(messages)} messages (total: {len(all_messages)})")
        page += 1
        if not data.get("has_more", False):
            break
        cursor = data.get("response_metadata", {}).get("next_cursor", "")
        if not cursor:
            break
    return all_messages


def fetch_thread_replies(token, channel_id, thread_ts):
    all_replies = []
    cursor = None
    while True:
        params = {"channel": channel_id, "ts": thread_ts, "limit": 200}
        if cursor:
            params["cursor"] = cursor
        data = slack_get("conversations.replies", token, params)
        all_replies.extend(data.get("messages", []))
        if not data.get("has_more", False):
            break
        cursor = data.get("response_metadata", {}).get("next_cursor", "")
        if not cursor:
            break
    return all_replies


def main():
    if len(sys.argv) < 2:
        print("Usage: python export_dm.py \"Display Name\"")
        sys.exit(1)

    display_name = sys.argv[1]
    safe_name = re.sub(r'[^a-z0-9]+', '_', display_name.lower()).strip('_')
    output_file = f"{safe_name}_dm.json"

    token = get_token()

    print(f'[1/5] Looking up "{display_name}" ...')
    user_id = find_user_id(token, display_name)
    print(f"  Found: {user_id}")

    print(f"[2/5] Finding DM channel ...")
    channel_id = find_dm_channel(token, user_id)
    print(f"  Channel: {channel_id}")

    print(f"[3/5] Fetching messages ...")
    messages = fetch_all_messages(token, channel_id)
    print(f"  Total: {len(messages)}")

    thread_parents = [m for m in messages if m.get("reply_count", 0) > 0]
    print(f"[4/5] Fetching {len(thread_parents)} threads ...")
    for i, parent in enumerate(thread_parents):
        replies = fetch_thread_replies(token, channel_id, parent["ts"])
        parent["thread_replies"] = [r for r in replies if r["ts"] != parent["ts"]]
        print(f"  Thread {i+1}/{len(thread_parents)}: {len(parent['thread_replies'])} replies")

    print(f"[5/5] Saving to {output_file} ...")
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(messages, f, indent=2, ensure_ascii=False)
    total_replies = sum(len(m.get("thread_replies", [])) for m in messages)
    print(f"  Done! {len(messages)} messages + {total_replies} replies → {output_file}")


if __name__ == "__main__":
    main()
