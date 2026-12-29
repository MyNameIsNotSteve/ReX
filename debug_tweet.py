import os
import json

EXPORT_DIR = "exports"

def find_first_tweet():
    for root, _, files in os.walk(EXPORT_DIR):
        for file in files:
            if file.endswith(".js") and "tweet" in file.lower() and not file.endswith("-headers.js"):
                filepath = os.path.join(root, file)
                print(f"Found: {filepath}")
                with open(filepath, 'r', encoding='utf-8') as f:
                    raw = f.read()
                    json_start = raw.find('[')
                    if json_start == -1:
                        continue
                    data = json.loads(raw[json_start:])
                    if data:
                        tweet = data[0].get("tweet", data[0])
                        print("\n=== First tweet keys ===")
                        print(list(tweet.keys())[:30])
                        print("\n=== User field ===")
                        print(tweet.get("user"))
                        print("\n=== Sample ===")
                        print(json.dumps({k: tweet.get(k) for k in ["id_str", "full_text", "user", "in_reply_to_status_id_str"]}, indent=2)[:1500])
                        return
    print("No tweet files found")

if __name__ == "__main__":
    find_first_tweet()
