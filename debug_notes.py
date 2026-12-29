import os
import json

EXPORT_DIR = "exports"

# Get one note text
note_text = None
note_id = None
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
                if data:
                    note = data[0].get("noteTweet", {})
                    note_id = note.get("noteTweetId")
                    note_text = note.get("core", {}).get("text", "")
                    break
            except Exception:
                pass
    if note_text:
        break

print(f"Note ID: {note_id}")
print(f"Note text starts: {note_text[:80]!r}")

# Search tweets for this text
print("\n=== Searching tweets for this text ===")
search = note_text[:40] if note_text else ""
found = 0
for root, _, files in os.walk(EXPORT_DIR):
    for file in files:
        if file == "tweets.js" and found < 3:
            path = os.path.join(root, file)
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    raw = f.read()
                json_start = raw.find('[')
                if json_start == -1:
                    continue
                data = json.loads(raw[json_start:])
                for item in data:
                    t = item.get("tweet", item)
                    text = t.get("full_text") or t.get("text") or ""
                    if search and search in text:
                        print(f"  MATCH in tweet {t.get('id_str')}")
                        print(f"  Tweet text: {text[:120]!r}")
                        print(f"  truncated flag: {t.get('truncated')}")
                        found += 1
                        if found >= 3:
                            break
            except Exception:
                pass

if found == 0:
    print("  No tweet contained the note text")
