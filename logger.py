import os
from datetime import datetime

LOG_FILE = os.path.join(os.path.dirname(__file__), 'logs', 'log.txt')

def log(message):
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    entry = f"[{timestamp}] {message}\n"
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(entry)
    print(entry.strip())  # Also print to console
