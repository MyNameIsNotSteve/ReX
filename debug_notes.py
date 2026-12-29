import os
import json

EXPORT_DIR = "exports"
TARGET = "bake me a gay cake"

print("=== Looking for the tweet ===")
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
                for item in data:
                    t = item.get("tweet", item)
                    text = t.get("full_text") or t.get("text") or ""
                    if TARGET in text:
                        print(f"\nFound in {path}")
                        print(f"  id_str: {t.get('id_str')}")
                        print(f"  truncated: {t.get('truncated')}")
                        print(f"  text length: {len(text)}")
                        print(f"  FULL TEXT:\n{text}")
                        print("---")
            except Exception as e:
                print(f"Error: {e}")

print("\n=== Looking for matching note ===")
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
                    core = note.get("core", {})
                    text = core.get("text", "")
                    if "bakery" in text.lower() or "gay cake" in text.lower() or "gun shop" in text.lower():
                        print(f"\nNote in {path}")
                        print(f"  noteTweetId: {note.get('noteTweetId')}")
                        print(f"  length: {len(text)}")
                        print(f"  FULL NOTE:\n{text}")
                        print("---")
            except Exception:
                pass
