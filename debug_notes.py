import os
import json

EXPORT_DIR = "exports"

# Collect all noteTweetIds
note_ids = set()
for root, _, files in os.walk(EXPORT_DIR):
    for file in files:
        if file == "note-tweet.js":
            path = os.path.join(root, file)
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    raw = f.read()
                json_start = raw.find('[')
                if json_start == -1:
                    continue
                data = json.loads(raw[json_start:])
                for item in data:
                    note = item.get("noteTweet", item)
                    tid = note.get("noteTweetId")
                    if tid:
                        note_ids.add(str(tid))
            except Exception:
                pass

print(f"Found {len(note_ids)} unique noteTweetIds")
print("Sample note IDs:", list(note_ids)[:5])

# Look for a tweet that is truncated and see if any note ID is close
print("\n=== Looking for truncated tweets ===")
for root, _, files in os.walk(EXPORT_DIR):
    for file in files:
        if file == "tweets.js":
            path = os.path.join(root, file)
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    raw = f.read()
                json_start = raw.find('[')
                if json_start == -1:
                    continue
                data = json.loads(raw[json_start:])
                for item in data[:50]:
                    t = item.get("tweet", item)
                    text = t.get("full_text") or t.get("text") or ""
                    if text.endswith("…") or text.endswith("...") or len(text) > 250:
                        tid = t.get("id_str")
                        print(f"  Tweet {tid}: {len(text)} chars, ends with: {text[-30:]!r}")
                        if tid in note_ids:
                            print("    → MATCH in notes!")
                        else:
                            print("    → No direct match")
                break
            except Exception as e:
                print(f"  Error: {e}")
            break
