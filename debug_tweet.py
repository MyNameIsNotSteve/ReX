import os
import json

EXPORT_DIR = "exports"

def inspect():
    # Look for account / profile files
    print("=== Looking for account/profile files ===")
    for root, _, files in os.walk(EXPORT_DIR):
        for file in files:
            if any(x in file.lower() for x in ["account", "profile", "user"]):
                print(f"  {os.path.join(root, file)}")

    # Inspect a real tweets.js
    print("\n=== Inspecting tweets.js ===")
    for root, _, files in os.walk(EXPORT_DIR):
        for file in files:
            if file == "tweets.js":
                filepath = os.path.join(root, file)
                print(f"Found: {filepath}")
                with open(filepath, 'r', encoding='utf-8') as f:
                    raw = f.read()
                    json_start = raw.find('[')
                    if json_start == -1:
                        print("  No JSON array")
                        continue
                    data = json.loads(raw[json_start:])
                    if not data:
                        continue
                    item = data[0]
                    tweet = item.get("tweet", item)
                    print("  Keys:", list(tweet.keys())[:40])
                    print("  User:", tweet.get("user"))
                    print("  id_str:", tweet.get("id_str"))
                    print("  full_text:", (tweet.get("full_text") or "")[:100])
                    print("  in_reply_to:", tweet.get("in_reply_to_status_id_str"))
                    return
    print("No tweets.js found")

if __name__ == "__main__":
    inspect()
