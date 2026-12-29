import os
import json
import shutil
from collections import defaultdict
from logger import log

EXPORT_DIR = "exports"
MEDIA_DST_DIR = "twitter_archive/media"
OUTPUT_JSON = "twitter_archive/tweets.json"

def find_media_dirs(export_dir):
    """Search for tweets_media or tweet_media folders under the export directory."""
    media_dirs = []
    for root, dirs, _ in os.walk(export_dir):
        for d in dirs:
            if d in ("tweets_media", "tweet_media"):
                media_dirs.append(os.path.join(root, d))
    return media_dirs

def load_and_dedupe_tweets(export_dir):
    all_tweets = {}
    for root, _, files in os.walk(export_dir):
        for file in files:
            if file.startswith("tweet") and file.endswith(".js") and not file.endswith("-headers.js"):
                filepath = os.path.join(root, file)
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        raw = f.read()
                        json_start = raw.find('[')
                        if json_start == -1:
                            continue
                        json_data = json.loads(raw[json_start:])
                        for item in json_data:
                            # Handle both {"tweet": {...}} and direct tweet objects
                            tweet = item.get("tweet", item)
                            tid = tweet.get("id_str")
                            if tid:
                                all_tweets[tid] = item if "tweet" in item else {"tweet": tweet}
                except Exception as e:
                    log(f"❌ Error reading {file}: {e}")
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

def copy_media_files(media_refs, media_src_dirs):
    os.makedirs(MEDIA_DST_DIR, exist_ok=True)
    copied = set()
    for ref in media_refs:
        dst = os.path.join(MEDIA_DST_DIR, ref)
        if os.path.exists(dst):
            continue
        for src_dir in media_src_dirs:
            src = os.path.join(src_dir, ref)
            if os.path.exists(src):
                shutil.copy2(src, dst)
                copied.add(ref)
                break
    return copied

def group_threads(tweets):
    tweets_by_id = {t["tweet"]["id_str"]: t for t in tweets}
    threads = defaultdict(list)
    for tweet in tweets:
        in_reply = tweet["tweet"].get("in_reply_to_status_id_str")
        threads[in_reply].append(tweet)

    thread_groups = []
    for root_id, thread in threads.items():
        if root_id is None or root_id not in tweets_by_id:
            thread_sorted = sorted(thread, key=lambda x: x["tweet"]["created_at"])
            thread_groups.append(thread_sorted)
    return thread_groups

def build_json_export(threads, media_src_dirs):
    output = []
    all_media_refs = set()

    for thread in threads:
        cleaned_thread = []
        for tweet in thread:
            t = tweet["tweet"]
            media = extract_media(t)
            for m in media:
                all_media_refs.add(m["filename"])
            cleaned_thread.append({
                "id": t["id_str"],
                "text": t.get("full_text") or t.get("text"),
                "created_at": t["created_at"],
                "in_reply_to": t.get("in_reply_to_status_id_str"),
                "media": media
            })
        output.append(cleaned_thread)

    copied_media = copy_media_files(all_media_refs, media_src_dirs)
    log(f"📁 Copied {len(copied_media)} media files to {MEDIA_DST_DIR}")
    return output

if __name__ == "__main__":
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
