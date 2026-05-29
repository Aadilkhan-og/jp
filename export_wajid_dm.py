# ==============================================================================
# Export Slack DM History (User-to-User)
# ==============================================================================
#
# This script exports DMs between YOU and another user (not bot-to-user).
# It requires a User OAuth Token (xoxp-...), not a Bot Token.
#
# Prerequisites:
#   1. Create a Slack App at https://api.slack.com/apps
#   2. Go to "OAuth & Permissions" and add these User Token Scopes:
#        - users:read          (to list users and find the target user)
#        - im:read             (to list your DM conversations)
#        - im:history          (to read DM message history)
#   3. Install the app to your workspace.
#   4. Copy the "User OAuth Token" (starts with xoxp-).
#   5. Set the environment variable before running:
#
#      Windows (PowerShell):
#        $env:SLACK_USER_TOKEN = "xoxp-your-token-here"
#
#      Linux / macOS:
#        export SLACK_USER_TOKEN="xoxp-your-token-here"
#
# Usage:
#   python export_wajid_dm.py
#
# Output:
#   wajid_dm.json — full DM message history as raw JSON.
# ==============================================================================

import json
import os
import sys

import requests

SLACK_API_BASE = "https://slack.com/api"
TARGET_DISPLAY_NAME = "Wajid Irshad"
OUTPUT_FILE = "wajid_dm.json"


def get_token():
    token = os.environ.get("SLACK_USER_TOKEN")
    if not token:
        print("ERROR: SLACK_USER_TOKEN environment variable is not set.")
        print("Set it to your User OAuth Token (xoxp-...) and try again.")
        sys.exit(1)
    return token


def slack_get(endpoint, token, params=None):
    """Make a GET request to the Slack Web API and return the JSON response."""
    url = f"{SLACK_API_BASE}/{endpoint}"
    headers = {"Authorization": f"Bearer {token}"}
    resp = requests.get(url, headers=headers, params=params or {}, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    if not data.get("ok"):
        error = data.get("error", "unknown_error")
        print(f"ERROR: Slack API call to '{endpoint}' failed: {error}")
        sys.exit(1)
    return data


def find_user_id(token, display_name):
    """Find a user's Slack ID by their display name (profile.real_name or display_name)."""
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

    print(f'ERROR: Could not find a user with display name "{display_name}".')
    sys.exit(1)


def find_dm_channel(token, user_id):
    """Find the DM (im) channel ID between you and the given user."""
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

    print(f"ERROR: Could not find a DM channel with user {user_id}.")
    print("Make sure you have an existing DM with this user and the im:read scope is granted.")
    sys.exit(1)


def fetch_all_messages(token, channel_id):
    """Fetch the entire message history of a channel, handling pagination."""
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
        print(f"  Page {page}: fetched {len(messages)} messages (total so far: {len(all_messages)})")
        page += 1

        if not data.get("has_more", False):
            break
        cursor = data.get("response_metadata", {}).get("next_cursor", "")
        if not cursor:
            break

    return all_messages


def fetch_thread_replies(token, channel_id, thread_ts):
    """Fetch all replies in a thread, handling pagination."""
    all_replies = []
    cursor = None
    while True:
        params = {"channel": channel_id, "ts": thread_ts, "limit": 200}
        if cursor:
            params["cursor"] = cursor
        data = slack_get("conversations.replies", token, params)

        replies = data.get("messages", [])
        all_replies.extend(replies)

        if not data.get("has_more", False):
            break
        cursor = data.get("response_metadata", {}).get("next_cursor", "")
        if not cursor:
            break

    return all_replies


def main():
    token = get_token()

    print(f'[1/5] Looking up user "{TARGET_DISPLAY_NAME}" ...')
    user_id = find_user_id(token, TARGET_DISPLAY_NAME)
    print(f"  Found user ID: {user_id}")

    print(f"[2/5] Finding DM channel with {user_id} ...")
    channel_id = find_dm_channel(token, user_id)
    print(f"  Found DM channel ID: {channel_id}")

    print(f"[3/5] Fetching message history from {channel_id} ...")
    messages = fetch_all_messages(token, channel_id)
    print(f"  Total messages retrieved: {len(messages)}")

    # Find thread parents and fetch their replies
    thread_parents = [m for m in messages if m.get("reply_count", 0) > 0]
    print(f"[4/5] Fetching replies for {len(thread_parents)} threads ...")
    for i, parent in enumerate(thread_parents):
        thread_ts = parent["ts"]
        replies = fetch_thread_replies(token, channel_id, thread_ts)
        # First message in replies is the parent itself, skip it
        child_replies = [r for r in replies if r["ts"] != thread_ts]
        parent["thread_replies"] = child_replies
        print(f"  Thread {i+1}/{len(thread_parents)}: {len(child_replies)} replies")

    print(f"[5/5] Saving to {OUTPUT_FILE} ...")
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(messages, f, indent=2, ensure_ascii=False)
    total_replies = sum(len(m.get("thread_replies", [])) for m in messages)
    print(f"  Done! {len(messages)} messages + {total_replies} thread replies saved to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
