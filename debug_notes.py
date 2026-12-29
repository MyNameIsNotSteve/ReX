import os
import json

EXPORT_DIR = "exports"

print("=== Full first note-tweet entry ===")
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
                    print(json.dumps(data[0], indent=2)[:1500])
                    break
            except Exception as e:
                print(e)
    else:
        continue
    break

print("\n=== Looking for tweet with note reference ===")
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
                    # Look for any key that might reference a note
                    if any(k for k in t.keys() if 'note' in k.lower() or 'long' in k.lower()):
                        print(f"Tweet {t.get('id_str')} has note-related keys: {[k for k in t.keys() if 'note' in k.lower() or 'long' in k.lower()]}")
                        print(json.dumps({k: t[k] for k in t.keys() if 'note' in k.lower() or 'long' in k.lower()}, indent=2))
                        break
                    text = t.get("full_text") or ""
                    if text.endswith("…") and len(text) > 250:
                        print(f"\nTruncated tweet {t.get('id_str')}:")
                        print(f"Keys: {list(t.keys())}")
                        print(f"Text end: {text[-50:]}")
                        break
                break
            except Exception as e:
                print(e)
            break
