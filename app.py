from flask import Flask, render_template, send_from_directory, jsonify, request
import json
import os
import tweepy
from dotenv import load_dotenv
from logger import log

app = Flask(__name__, static_folder='static', template_folder='templates')

TWEETS_JSON_PATH = 'twitter_archive/tweets.json'
MEDIA_FOLDER = 'twitter_archive/media'

# Load Twitter credentials
load_dotenv()
auth = tweepy.OAuth1UserHandler(
    os.getenv("API_KEY"), os.getenv("API_SECRET"),
    os.getenv("ACCESS_TOKEN"), os.getenv("ACCESS_SECRET")
)
api = tweepy.API(auth)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/ping')
def ping():
    return jsonify({"status": "ok", "message": "ReX is running"})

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

@app.route('/retweet', methods=['POST'])
def retweet():
    data = request.get_json() or {}
    text = data.get('text')
    if not text:
        return jsonify({"status": "error", "message": "No text provided"}), 400
    try:
        result = api.update_status(status=text)
        log(f"🔁 Retweeted: {result.id}")
        return jsonify({"status": "success", "id": result.id})
    except Exception as e:
        log(f"❌ Error retweeting: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/rethread', methods=['POST'])
def rethread():
    thread = request.get_json() or []
    prev_tweet_id = None
    try:
        for tweet in thread:
            text = tweet.get('text')
            if not text:
                continue
            if prev_tweet_id:
                status = api.update_status(status=text, in_reply_to_status_id=prev_tweet_id, auto_populate_reply_metadata=True)
            else:
                status = api.update_status(status=text)
            log(f"🧵 Tweeted part of thread: {status.id}")
            prev_tweet_id = status.id
        return jsonify({"status": "success"})
    except Exception as e:
        log(f"❌ Error rethreading: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)
