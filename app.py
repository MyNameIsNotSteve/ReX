import os
os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"

from flask import Flask, render_template, send_from_directory, jsonify, request, redirect, session
import json
import re
import tweepy
from dotenv import load_dotenv
from logger import log
from werkzeug.utils import secure_filename
import zipfile

app = Flask(__name__, static_folder='static', template_folder='templates')
app.secret_key = os.getenv("FLASK_SECRET", "rex-local-secret-change-me")

TWEETS_JSON_PATH = 'twitter_archive/tweets.json'
MEDIA_FOLDER = 'twitter_archive/media'
AVATAR_PATH = 'twitter_archive/avatar.jpg'
DROP_DIR = 'drop_zips_here'
EXPORTS_DIR = 'exports'

load_dotenv()
CLIENT_ID = os.getenv("CLIENT_ID")
CLIENT_SECRET = os.getenv("CLIENT_SECRET")
REDIRECT_URI = "http://localhost:5000/callback"

oauth2_handler = None
user_token = None

def get_oauth2_handler():
    return tweepy.OAuth2UserHandler(
        client_id=CLIENT_ID,
        redirect_uri=REDIRECT_URI,
        scope=["tweet.read", "tweet.write", "users.read", "offline.access"],
        client_secret=CLIENT_SECRET
    )

def clean_text(text):
    if not text:
        return text
    text = re.sub(r'(https?://)?(pic\.x\.com|pic\.twitter\.com)/\S+', '', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/ping')
def ping():
    return jsonify({"status": "ok", "message": "ReX is running", "authorized": bool(user_token)})

@app.route('/authorize')
def authorize():
    global oauth2_handler
    if not CLIENT_ID:
        return "CLIENT_ID not set in .env", 500
    oauth2_handler = get_oauth2_handler()
    auth_url = oauth2_handler.get_authorization_url()
    return redirect(auth_url)

@app.route('/callback')
def callback():
    global user_token, oauth2_handler
    if not oauth2_handler:
        return "No active authorization. Visit /authorize first.", 400
    try:
        token = oauth2_handler.fetch_token(request.url)
        user_token = token["access_token"]
        log("✅ OAuth 2.0 user token obtained")
        oauth2_handler = None
        return redirect('/')
    except Exception as e:
        log(f"❌ OAuth callback error: {e}")
        return f"Authorization failed: {e}", 500

@app.route('/tweets')
def tweets():
    try:
        with open(TWEETS_JSON_PATH, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return jsonify(data)
    except Exception as e:
        log(f"❌ Error loading tweets.json: {e}")
        return jsonify({"error": "Could not load tweets."}), 500

@app.route('/media/<filename>')
def media(filename):
    return send_from_directory(MEDIA_FOLDER, filename)

@app.route('/avatar')
def avatar():
    if os.path.exists(AVATAR_PATH):
        return send_from_directory(os.path.dirname(AVATAR_PATH), os.path.basename(AVATAR_PATH))
    return "", 404

def count_tweets(path=None):
    path = path or TWEETS_JSON_PATH
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return sum(len(t) for t in data)
    except Exception:
        return 0

def load_existing_tweets():
    """Load current tweets.json into a dict keyed by id."""
    existing = {}
    try:
        with open(TWEETS_JSON_PATH, 'r', encoding='utf-8') as f:
            data = json.load(f)
        for thread in data:
            for tweet in thread:
                tid = tweet.get("id")
                if tid:
                    existing[tid] = tweet
    except Exception:
        pass
    return existing

def extract_zip(zip_path):
    base_name = os.path.splitext(os.path.basename(zip_path))[0]
    target_path = os.path.join(EXPORTS_DIR, base_name)
    counter = 1
    original = target_path
    while os.path.exists(target_path):
        target_path = f"{original}_{counter}"
        counter += 1
    os.makedirs(target_path, exist_ok=True)
    with zipfile.ZipFile(zip_path, 'r') as zf:
        zf.extractall(target_path)
    log(f"✅ Extracted to {target_path}")
    return target_path

@app.route('/import', methods=['POST'])
def import_archive():
    if 'file' not in request.files:
        return jsonify({"status": "error", "message": "No file uploaded"}), 400
    file = request.files['file']
    if not file.filename or not file.filename.lower().endswith('.zip'):
        return jsonify({"status": "error", "message": "Please upload a .zip file"}), 400

    os.makedirs(DROP_DIR, exist_ok=True)
    os.makedirs(EXPORTS_DIR, exist_ok=True)

    filename = secure_filename(file.filename)
    zip_path = os.path.join(DROP_DIR, filename)
    file.save(zip_path)
    log(f"📦 Saved upload: {zip_path}")

    before_count = count_tweets()
    logs = [f"Saved {filename}", f"Existing tweets before import: {before_count}"]

    try:
        extract_zip(zip_path)
        logs.append("Extracted ZIP")

        # Rebuild from ALL exports (old + new)
        from build_json import (
            load_account_info, find_and_copy_avatar, find_media_dirs,
            load_note_tweets, load_and_dedupe_tweets, group_threads,
            build_json_export, OUTPUT_JSON
        )

        # Count export folders
        export_folders = [d for d in os.listdir(EXPORTS_DIR) if os.path.isdir(os.path.join(EXPORTS_DIR, d))]
        logs.append(f"Scanning {len(export_folders)} export folders")

        account_info = load_account_info(EXPORTS_DIR)
        avatar = find_and_copy_avatar(EXPORTS_DIR)
        media_dirs = find_media_dirs(EXPORTS_DIR)
        note_texts = load_note_tweets(EXPORTS_DIR)
        tweets = load_and_dedupe_tweets(EXPORTS_DIR)
        logs.append(f"Found {len(tweets)} unique tweets across all exports")

        threads = group_threads(tweets)
        export_data = build_json_export(threads, media_dirs, account_info, avatar, note_texts)

        os.makedirs(os.path.dirname(OUTPUT_JSON), exist_ok=True)
        with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
            json.dump(export_data, f, indent=2)

        after_count = sum(len(t) for t in export_data)
        added = max(0, after_count - before_count)
        logs.append(f"Built {len(export_data)} thread groups, {after_count} total tweets")

    except Exception as e:
        log(f"❌ Import error: {e}")
        return jsonify({"status": "error", "message": str(e), "log": "\n".join(logs)}), 500
    finally:
        try:
            os.remove(zip_path)
        except Exception:
            pass

    summary = f"Imported {added} new tweets. Total in archive: {after_count}."
    logs.append(summary)
    log(summary)

    return jsonify({
        "status": "success",
        "added": added,
        "total": after_count,
        "summary": summary,
        "log": "\n".join(logs)
    })

def get_client():
    if not user_token:
        raise Exception("Not authorized. Visit /authorize first.")
    return tweepy.Client(user_token)

def upload_media(client, filename):
    path = os.path.join(MEDIA_FOLDER, filename)
    if not os.path.exists(path):
        log(f"  Media file not found: {path}")
        return None
    try:
        auth = tweepy.OAuth1UserHandler(
            os.getenv("API_KEY"), os.getenv("API_SECRET"),
            os.getenv("ACCESS_TOKEN"), os.getenv("ACCESS_SECRET")
        )
        api = tweepy.API(auth)
        media = api.media_upload(path)
        log(f"  Uploaded media: {media.media_id}")
        return media.media_id
    except Exception as e:
        log(f"  Media upload failed: {e}")
        return None

@app.route('/retweet', methods=['POST'])
def retweet():
    data = request.get_json() or {}
    text = clean_text(data.get('text'))
    media = data.get('media', [])
    if not text and not media:
        return jsonify({"status": "error", "message": "No text or media provided"}), 400
    try:
        client = get_client()
        media_ids = []
        for m in media:
            mid = upload_media(client, m.get("filename"))
            if mid:
                media_ids.append(mid)
        result = client.create_tweet(text=text, media_ids=media_ids or None, user_auth=False)
        tweet_id = result.data["id"]
        log(f"🔁 Posted: {tweet_id}")
        return jsonify({"status": "success", "id": tweet_id})
    except Exception as e:
        log(f"❌ Error posting: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/rethread', methods=['POST'])
def rethread():
    thread = request.get_json() or []
    try:
        client = get_client()
        prev_tweet_id = None
        for tweet in thread:
            text = clean_text(tweet.get('text'))
            media = tweet.get('media', [])
            media_ids = []
            for m in media:
                mid = upload_media(client, m.get("filename"))
                if mid:
                    media_ids.append(mid)
            if prev_tweet_id:
                result = client.create_tweet(text=text, media_ids=media_ids or None, in_reply_to_tweet_id=prev_tweet_id, user_auth=False)
            else:
                result = client.create_tweet(text=text, media_ids=media_ids or None, user_auth=False)
            prev_tweet_id = result.data["id"]
            log(f"🧵 Posted thread part: {prev_tweet_id}")
        return jsonify({"status": "success"})
    except Exception as e:
        log(f"❌ Error rethreading: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)
