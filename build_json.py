import os
import json
import shutil
from collections import defaultdict
from logger import log

EXPORT_DIR = "exports"
MEDIA_DST_DIR = "twitter_archive/media"
OUTPUT_JSON = "twitter_archive/tweets.json"

def find_media_dirs(export_dir):
    media_dirs = []
    for root, dirs, _ in os.walk(export_dir):
        for d in dirs:
            if d in ("tweets_media", "tweet_media"):
                media_dirs.append(os.path.join(root, d))
    return media_dirs

def load_and_dedupe_tweets(export_dir):
    all_tweets = {}
    js_files_found = 0
    for root, _, files in os.walk(export_dir):
        for file in files:
            if file.endswith(".js") and ("tweet" in file.lower()) and not file.endswith("-headers.js"):
                js_files_found += 1
                filepath = os.path.join(root, file)
                log(f"  Scanning: {filepath}")
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        raw = f.read()
                        json_start = raw.find('[')
                        if json_start == -1:
                            log(f"    No JSON array found in {file}")
                            continue
                        json_data = json.loads(raw[json_start:])
                        count = 0
                        for item in json_data:
                            tweet = item.get("tweet", item) if isinstance(item, dict) else None
                            if not tweet:
                                continue
                            tid = tweet.get("id_str") or str(tweet.get("id", ""))
                            if tid:
                                all_tweets[tid] = item if "tweet" in item else {"tweet": tweet}
                                count += 1
                        log(f"    Loaded {count} tweets from {file}")
                except Exception as e:
                    log(f"❌ Error reading {file}: {e}")
    log(f"Found {js_files_found} tweet JS files, {len(all_tweets)} unique tweets")
    return list(all_tweets.values())

def extract_media(tweet):
    media_list = []
    entities = tweet.get("extended_entities") or tweet.get("entities")
    if not entities:
        return media_list
    media_items = entities.get("media", [])
    for item in media_items:
        url = item.get("media_url_https") or item.get("media_url")
        if url:
            filename = os.path.basename(url.split("?")[0])
            media_type = item.get("type", "photo")
            media_list.append({"filename": filename, "type": media_type})
    return media_list

def find_and_copy_media(tweet_id, media_items, media_src_dirs):
    os.makedirs(MEDIA_DST_DIR, exist_ok=True)
    result = []
    for item in media_items:
        cdn_name = item["filename"]
        candidates = [cdn_name, f"{tweet_id}-{cdn_name}"]
        found = None
        local_name = None
        for src_dir in media_src_dirs:
            for cand in candidates:
                src = os.path.join(src_dir, cand)
                if os.path.exists(src):
                    found = src
                    local_name = cand
                    break
            if found:
                break
            try:
                for fname in os.listdir(src_dir):
                    if fname.startswith(f"{tweet_id}-"):
                        found = os.path.join(src_dir, fname)
                        local_name = fname
                        break
            except OSError:
                pass
            if found:
                break

        if found and local_name:
            dst = os.path.join(MEDIA_DST_DIR, local_name)
            if not os.path.exists(dst):
                shutil.copy2(found, dst)
            result.append({"filename": local_name, "type": item["type"]})
        else:
            result.append({"filename": cdn_name, "type": item["type"]})
    return result

def group_threads(tweets):
    if not tweets:
        return []
    tweets_by_id = {t["tweet"]["id_str"]: t for t in tweets if "tweet" in t and "id_str" in t["tweet"]}
    threads = defaultdict(list)
    for tweet in tweets:
        in_reply = tweet.get("tweet", {}).get("in_reply_to_status_id_str")
        threads[in_reply].append(tweet)

    thread_groups = []
    for root_id, thread in threads.items():
        if root_id is None or root_id not in tweets_by_id:
            thread_sorted = sorted(thread, key=lambda x: x.get("tweet", {}).get("created_at", ""))
            thread_groups.append(thread_sorted)
    return thread_groups

def build_json_export(threads, media_src_dirs):
    output = []
    for thread in threads:
        cleaned_thread = []
        for tweet in thread:
            t = tweet.get("tweet", {})
            user = t.get("user", {})
            raw_media = extract_media(t)
            media = find_and_copy_media(t.get("id_str", ""), raw_media, media_src_dirs)
            cleaned_thread.append({
                "id": t.get("id_str", ""),
                "text": t.get("full_text") or t.get("text", ""),
                "created_at": t.get("created_at", ""),
                "in_reply_to": t.get("in_reply_to_status_id_str"),
                "media": media,
                "user": {
                    "name": user.get("name") or "Archive",
                    "screen_name": user.get("screen_name") or "archive"
                }
            })
        output.append(cleaned_thread)
    log(f"📁 Media processing complete (files copied to {MEDIA_DST_DIR})")
    return output

if __name__ == "__main__":
    log(f"Looking in: {os.path.abspath(EXPORT_DIR)}")
    media_dirs = find_media_dirs(EXPORT_DIR)
    log(f"📊 Found media directories: {media_dirs}")
    tweets = load_and_dedupe_tweets(EXPORT_DIR)
    log(f"🗄️ Loaded {len(tweets)} unique tweets after deduplication.")
    threads = group_threads(tweets)
    export_data = build_json_export(threads, media_dirs)
    os.makedirs(os.path.dirname(OUTPUT_JSON), exist_ok=True)
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(export_data, f, indent=2)
    log(f"✅ Export complete. Threads saved to {OUTPUT_JSON}")
    log(f"🧵 Total threads: {len(export_data)}")
