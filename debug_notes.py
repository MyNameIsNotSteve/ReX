import os
import json

EXPORT_DIR = "exports"

for root, _, files in os.walk(EXPORT_DIR):
    for file in files:
        if file == "note-tweet.js":
            path = os.path.join(root, file)
            print(f"\n=== {path} ===")
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    raw = f.read()
                json_start = raw.find('[')
                if json_start == -1:
                    continue
                data = json.loads(raw[json_start:])
                if not data:
                    print("  Empty")
                    continue
                item = data[0]
                note = item.get("noteTweet", item)
                print(f"  noteTweetId: {note.get('noteTweetId')}")
                core = note.get("core", {})
                print(f"  core keys: {list(core.keys())}")
                print(json.dumps(core, indent=2)[:800])
            except Exception as e:
                print(f"  Error: {e}")
