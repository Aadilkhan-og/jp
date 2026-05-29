"""Extract all message text including thread replies, with timestamps."""
import json
import sys
import io
from datetime import datetime

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

data = json.load(open("wajid_dm.json", "r", encoding="utf-8"))

USERS = {
    "U086A7MS6TU": "You",
    "U08U2UGANE6": "Wajid",
    "USLACKBOT": "Slackbot",
}

def ts_to_date(ts):
    return datetime.fromtimestamp(float(ts)).strftime("%Y-%m-%d %H:%M")

def print_msg(m, indent=""):
    user = USERS.get(m.get("user", ""), m.get("user", "?"))
    ts = ts_to_date(m.get("ts", "0"))
    text = m.get("text", "").replace("\n", "\n" + indent + "         ")
    print(f"{indent}[{ts}] {user}: {text}")

# Print in chronological order (oldest first)
for m in reversed(data):
    print_msg(m)
    for reply in m.get("thread_replies", []):
        print_msg(reply, indent="    ")
    if m.get("thread_replies"):
        print("    ---end thread---")
