import json

data = json.load(open("wajid_dm.json", "r", encoding="utf-8"))
print(f"Total messages: {len(data)}")

threads = [m for m in data if m.get("thread_ts") and m.get("reply_count", 0) > 0]
print(f"Messages with thread replies: {len(threads)}")
for m in threads:
    ts = m["ts"]
    rc = m.get("reply_count", 0)
    txt = m.get("text", "")[:120].replace("\n", " ")
    print(f"  ts={ts}  replies={rc}  text={txt}")

print("\n--- All message texts (newest first) ---")
for i, m in enumerate(data):
    ts = m.get("ts", "")
    user = m.get("user", "?")
    txt = m.get("text", "")[:200].replace("\n", " ")
    thread = " [THREAD PARENT]" if m.get("reply_count", 0) > 0 else ""
    print(f"[{i}] user={user} ts={ts}{thread} | {txt}")
