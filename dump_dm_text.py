"""Dump DM JSON to readable text. Usage: python dump_dm_text.py input.json output.txt"""
import json
import sys
import io
from datetime import datetime

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

USERS = {}

def load_users(data):
    user_ids = set()
    for m in data:
        if m.get("user"):
            user_ids.add(m["user"])
        for r in m.get("thread_replies", []):
            if r.get("user"):
                user_ids.add(r["user"])
    for uid in user_ids:
        USERS.setdefault(uid, uid)

def ts_to_date(ts):
    return datetime.fromtimestamp(float(ts)).strftime("%Y-%m-%d %H:%M")

def print_msg(m, indent=""):
    user = USERS.get(m.get("user", ""), m.get("user", "?"))
    ts = ts_to_date(m.get("ts", "0"))
    text = m.get("text", "").replace("\n", "\n" + indent + "         ")
    print(f"{indent}[{ts}] {user}: {text}")

def main():
    input_file = sys.argv[1]
    data = json.load(open(input_file, "r", encoding="utf-8"))
    load_users(data)
    for m in reversed(data):
        print_msg(m)
        for reply in m.get("thread_replies", []):
            print_msg(reply, indent="    ")
        if m.get("thread_replies"):
            print("    ---end thread---")

if __name__ == "__main__":
    main()
