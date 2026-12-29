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
                    print("  No JSON array found")
                    continue
                data = json.loads(raw[json_start:])
                print(f"  Total items: {len(data)}")
                if data:
                    item = data[0]
                    print(f"  First item keys: {list(item.keys())}")
                    note = item.get("noteTweet", item)
                    print(f"  noteTweet keys: {list(note.keys()) if isinstance(note, dict) else type(note)}")
                    print(f"  Sample id: {note.get('id') or note.get('id_str')}")
                    text = note.get('text') or note.get('full_text') or ''
                    print(f"  Sample text length: {len(text)}")
                    print(f"  Sample text preview: {text[:200]}")
            except Exception as e:
                print(f"  Error: {e}")
