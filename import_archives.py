import os
import sys
import zipfile
import shutil
import subprocess
from logger import log

DROP_DIR = "drop_zips_here"
EXPORTS_DIR = "exports"

def extract_zip_to_exports(zip_path, dest_dir):
    base_name = os.path.splitext(os.path.basename(zip_path))[0]
    target_path = os.path.join(dest_dir, base_name)

    counter = 1
    original_target = target_path
    while os.path.exists(target_path):
        target_path = f"{original_target}_{counter}"
        counter += 1

    os.makedirs(target_path, exist_ok=True)

    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        zip_ref.extractall(target_path)

    log(f"✅ Extracted {zip_path} to {target_path}")
    return target_path

def delete_zip_files(zip_files):
    # Skip interactive prompt when not running in a terminal (e.g. from web UI)
    if not sys.stdin.isatty():
        log("Non-interactive mode: leaving ZIPs in drop_zips_here (web UI cleans them up)")
        return

    print("\033[91m")
    print("⚠️  WARNING: This will delete the original ZIP files ONLY from the 'drop_zips_here' folder.")
    print("⚠️  It will NOT touch your original files outside that folder.")
    print("\033[0m")
    confirm = input("Type 'yes' to delete the ZIP files in drop_zips_here: ").strip().lower()
    if confirm == 'yes':
        for zip_file in zip_files:
            try:
                os.remove(os.path.join(DROP_DIR, zip_file))
                log(f"🗑️ Deleted ZIP: {zip_file}")
            except Exception as e:
                log(f"❌ Failed to delete {zip_file}: {e}")
    else:
        print("❎ Skipped deletion.")
        log("User skipped ZIP deletion.")

def process_all_zips():
    os.makedirs(EXPORTS_DIR, exist_ok=True)

    zip_files = []
    if os.path.exists(DROP_DIR):
        zip_files = [f for f in os.listdir(DROP_DIR) if f.lower().endswith('.zip')]

    if zip_files:
        for zip_file in zip_files:
            full_path = os.path.join(DROP_DIR, zip_file)
            extract_zip_to_exports(full_path, EXPORTS_DIR)
    else:
        log(f"⚠️ No ZIP files found in '{DROP_DIR}' — rebuilding from existing exports folder")

    log("🛠️ Starting tweet archive build...")
    subprocess.run(["python", "build_json.py"])

    if zip_files:
        delete_zip_files(zip_files)

if __name__ == "__main__":
    process_all_zips()
