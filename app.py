import os
os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"

from flask import Flask, render_template, send_from_directory, jsonify, request, redirect, session
import json
import re
import tweepy
from dotenv import load_dotenv
from logger import log
from werkzeug.utils import secure_filename
import subprocess
import shutil

app = Flask(__name__, static_folder='static', template_folder='templates')
app.secret_key = os.getenv("FLASK_SECRET", "rex-local-secret-change-me")

TWEETS_JSON_PATH = 'twitter_archive/tweets.json'
MEDIA_FOLDER = 'twitter_archive/media'
AVATAR_PATH = 'twitter_archive/avatar.jpg'
DROP_DIR = 'drop_zips_here'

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

def count_tweets():
    try:
        with open(TWEETS_JSON_PATH, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return sum(len(t) for t in data)
    except Exception:
        return 0

@app.route('/import', methods=['POST'])
def import_archive():
    if 'file' not in request.files:
        return jsonify({"status": "error", "message": "No file uploaded"}), 400
    file = request.files['file']
    if not file.filename or not file.filename.lower().endswith('.zip'):
        return jsonify({"status": "error", "message": "Please upload a .zip file"}), 400

    os.makedirs(DROP_DIR, exist_ok=True)
    filename = secure_filename(file.filename)
    zip_path = os.path.join(DROP_DIR, filename)
    file.save(zip_path)
    log(f"📦 Saved upload: {zip_path}")

    before = count_tweets()

    # Run the existing importer (non-interactive)
    try:
        result = subprocess.run(
            ["python", "import_archives.py"],
            capture_output=True, text=True, timeout=600
        )
        output = (result.stdout or "") + (result.stderr or "")
        log(f"Import finished (exit {result.returncode})")
    except subprocess.TimeoutExpired:
        return jsonify({"status": "error", "message": "Import timed out"}), 500
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

    after = count_tweets()
    added = max(0, after - before)
    duplicates = max(0, before)  # rough; exact dups are logged by build

    # Clean up the ZIP we just imported
    try:
        os.remove(zip_path)
    except Exception:
        pass

    summary = f"Imported {added} new tweets. Total in archive: {after}."
    log(summary)

    return jsonify({
        "status": "success",
        "added": added,
        "total": after,
        "summary": summary,
        "log": output[-4000:] if output else ""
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
