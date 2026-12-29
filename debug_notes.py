import os
import json

EXPORT_DIR = "exports"

TARGETS = [
    "Come now, you rich, weep and howl",
    "What he said: 'I'm about to give you some direct feedback"
]

print("=== Searching for the two tweets ===")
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
                    for target in TARGETS:
                        if target in text:
                            print(f"\nFound in {path}")
                            print(f"  id_str: {t.get('id_str')}")
                            print(f"  truncated: {t.get('truncated')}")
                            print(f"  text length: {len(text)}")
                            print(f"  text ends: {text[-40]!r}")
                            print(f"  Keys: {list(t.keys())}")
            except Exception as e:
                print(f"Error in {path}: {e}")

print("\n=== All note texts ===")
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
                    if text:
                        print(f"\nNote {note.get('noteTweetId')}:")
                        print(f"  {text[:100]!r}...")
                        print(f"  length: {len(text)}")
            except Exception:
                pass
