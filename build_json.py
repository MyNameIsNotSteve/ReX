import os
import json
import shutil
import re
from collections import defaultdict
from logger import log

EXPORT_DIR = "exports"
MEDIA_DST_DIR = "twitter_archive/media"
AVATAR_DST = "twitter_archive/avatar.jpg"
OUTPUT_JSON = "twitter_archive/tweets.json"

def find_media_dirs(export_dir):
    media_dirs = []
    for root, dirs, _ in os.walk(export_dir):
        for d in dirs:
            if d in ("tweets_media", "tweet_media"):
                media_dirs.append(os.path.join(root, d))
    return media_dirs

def find_and_copy_avatar(export_dir):
    candidates = []
    for root, _, files in os.walk(export_dir):
        if "profile_media" in root:
            for file in files:
                if file.lower().endswith((".jpg", ".jpeg", ".png")):
                    path = os.path.join(root, file)
                    mtime = os.path.getmtime(path)
                    candidates.append((mtime, path))
    if not candidates:
        log("  No profile images found")
        return None
    candidates.sort(reverse=True)
    src = candidates[0][1]
    os.makedirs(os.path.dirname(AVATAR_DST), exist_ok=True)
    shutil.copy2(src, AVATAR_DST)
    log(f"  Copied avatar: {src}")
    return "avatar.jpg"

def load_account_info(export_dir):
    for root, _, files in os.walk(export_dir):
        for file in files:
            if file in ("account.js", "profile.js"):
                filepath = os.path.join(root, file)
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        raw = f.read()
                        json_start = raw.find('[') if '[' in raw else raw.find('{')
                        if json_start == -1:
                            continue
                        data = json.loads(raw[json_start:])
                        if isinstance(data, list) and data:
                            data = data[0]
                        account = data.get("account", data) if isinstance(data, dict) else {}
                        name = account.get("accountDisplayName") or account.get("name") or account.get("fullName")
                        screen = account.get("username") or account.get("screenName") or account.get("screen_name")
                        if name or screen:
                            log(f"  Found account: {name} (@{screen}) in {file}")
                            return {"name": name or "Archive", "screen_name": screen or "archive"}
                except Exception as e:
                    log(f"  Could not parse {file}: {e}")
    return {"name": "Archive", "screen_name": "archive"}

def load_note_tweets(export_dir):
    """Load full texts from note-tweet.js. Returns list of full texts."""
    notes = []
    seen = set()
    for root, _, files in os.walk(export_dir):
        for file in files:
            if file == "note-tweet.js":
                filepath = os.path.join(root, file)
                log(f"  Scanning notes: {filepath}")
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        raw = f.read()
                        json_start = raw.find('[')
                        if json_start == -1:
                            continue
                        data = json.loads(raw[json_start:])
                        for item in data:
                            note = item.get("noteTweet", item)
                            core = note.get("core", {})
                            text = core.get("text")
                            if text and text not in seen:
                                notes.append(text)
                                seen.add(text)
                except Exception as e:
                    log(f"  Could not parse note-tweet.js: {e}")
    log(f"  Collected {len(notes)} unique note texts")
    return notes

def find_full_text(tweet_text, note_texts):
    """If a note contains a longer version of this tweet, return it."""
    if not tweet_text or not note_texts:
        return tweet_text
    def norm(s):
        return re.sub(r'\s+', ' ', s).strip()
    tweet_norm = norm(tweet_text)
    clean = re.sub(r'^(@\w+\s*)+', '', tweet_norm).strip()
    if len(clean) < 30:
        return tweet_text
    prefix = clean[:80]
    for note in note_texts:
        note_norm = norm(note)
        if note_norm.startswith(prefix) or prefix in note_norm[:120]:
            if len(note) > len(tweet_text):
                log(f"  ✓ Matched long tweet ({len(tweet_text)} → {len(note)} chars)")
                mentions = re.match(r'^(@\w+\s*)+', tweet_text)
                if mentions and not note.startswith(mentions.group(0)):
                    return mentions.group(0) + note
                return note
    return tweet_text

def load_and_dedupe_tweets(export_dir):
    all_tweets = {}
    js_files_found = 0
    for root, _, files in os.walk(export_dir):
        for file in files:
            if file.endswith(".js") and ("tweet" in file.lower()) and not file.endswith("-headers.js") and file != "tweetdeck.js" and file != "note-tweet.js":
                js_files_found += 1
                filepath = os.path.join(root, file)
                log(f"  Scanning: {filepath}")
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        raw = f.read()
                        json_start = raw.find('[')
                        if json_start == -1:
                            continue
                        json_data = json.loads(raw[json_start:])
                        count = 0
                        for item in json_data:
                            tweet = item.get("tweet", item) if isinstance(item, dict) else None
                            if not tweet or not tweet.get("id_str"):
                                continue
                            tid = tweet.get("id_str")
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
    """Group tweets into threads. Only chain actual replies; standalone tweets stay alone."""
    if not tweets:
        return []

    by_id = {}
    for item in tweets:
        t = item.get("tweet", {})
        tid = t.get("id_str")
        if tid:
            by_id[tid] = item

    # parent_id -> list of direct replies (in archive)
    children = defaultdict(list)
    for item in tweets:
        t = item.get("tweet", {})
        parent = t.get("in_reply_to_status_id_str")
        tid = t.get("id_str")
        if parent and parent in by_id and tid:
            children[parent].append(item)

    for parent in children:
        children[parent].sort(key=lambda x: x.get("tweet", {}).get("created_at", ""))

    # Roots: no parent, or parent not in this archive
    roots = []
    for item in tweets:
        t = item.get("tweet", {})
        parent = t.get("in_reply_to_status_id_str")
        if not parent or parent not in by_id:
            roots.append(item)

    # Newest roots first
    roots.sort(key=lambda x: x.get("tweet", {}).get("created_at", ""), reverse=True)

    visited = set()
    thread_groups = []

    def collect_chain(tweet_item):
        chain = []
        current = tweet_item
        while current:
            tid = current.get("tweet", {}).get("id_str")
            if not tid or tid in visited:
                break
            visited.add(tid)
            chain.append(current)
            kids = children.get(tid, [])
            current = kids[0] if kids else None
        return chain

    for root in roots:
        tid = root.get("tweet", {}).get("id_str")
        if tid in visited:
            continue
        chain = collect_chain(root)
        if chain:
            thread_groups.append(chain)

    # Any leftovers (cycles or orphans) as singles
    for item in tweets:
        tid = item.get("tweet", {}).get("id_str")
        if tid and tid not in visited:
            thread_groups.append([item])
            visited.add(tid)

    log(f"  Thread grouping: {len(thread_groups)} groups ({sum(1 for g in thread_groups if len(g) > 1)} multi-tweet)")
    return thread_groups

def build_json_export(threads, media_src_dirs, account_info, avatar_filename, note_texts):
    output = []
    matches = 0
    for thread in threads:
        cleaned_thread = []
        for tweet in thread:
            t = tweet.get("tweet", {})
            tid = t.get("id_str", "")
            raw_text = t.get("full_text") or t.get("text", "")
            text = find_full_text(raw_text, note_texts)
            if len(text) > len(raw_text):
                matches += 1
            raw_media = extract_media(t)
            media = find_and_copy_media(tid, raw_media, media_src_dirs)
            user = dict(account_info)
            if avatar_filename:
                user["avatar"] = avatar_filename
            cleaned_thread.append({
                "id": tid,
                "text": text,
                "created_at": t.get("created_at", ""),
                "in_reply_to": t.get("in_reply_to_status_id_str"),
                "media": media,
                "user": user
            })
        output.append(cleaned_thread)
    log(f"📝 Expanded {matches} long tweets from notes")
    log(f"📁 Media processing complete (files copied to {MEDIA_DST_DIR})")
    return output

if __name__ == "__main__":
    log(f"Looking in: {os.path.abspath(EXPORT_DIR)}")
    account_info = load_account_info(EXPORT_DIR)
    log(f"👤 Account: {account_info['name']} (@{account_info['screen_name']})")
    avatar = find_and_copy_avatar(EXPORT_DIR)
    media_dirs = find_media_dirs(EXPORT_DIR)
    log(f"📊 Found media directories: {media_dirs}")
    note_texts = load_note_tweets(EXPORT_DIR)
    tweets = load_and_dedupe_tweets(EXPORT_DIR)
    log(f"🗄️ Loaded {len(tweets)} unique tweets after deduplication.")
    threads = group_threads(tweets)
    export_data = build_json_export(threads, media_dirs, account_info, avatar, note_texts)
    os.makedirs(os.path.dirname(OUTPUT_JSON), exist_ok=True)
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(export_data, f, indent=2)
    log(f"✅ Export complete. Threads saved to {OUTPUT_JSON}")
    log(f"🧵 Total threads: {len(export_data)}")
