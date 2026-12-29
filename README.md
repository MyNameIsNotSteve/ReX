# ReX

Local-first tool to import Twitter/X archives, browse them like a timeline, and selectively repost old tweets/threads to your real X account.

## Status
Early skeleton. Backend archive processing and posting endpoints exist. Frontend and packaging still needed.

## Quick start (local)
1. Copy `.env.example` to `.env` and fill in your X API credentials.
2. `pip install -r requirements.txt`
3. Drop Twitter archive ZIPs into `drop_zips_here/` and run `python import_archives.py`
4. `python app.py` then open http://localhost:5000

**Never commit your real `.env`.**
