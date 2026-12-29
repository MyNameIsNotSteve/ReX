import os

EXPORT_DIR = "exports"

def find_avatars():
    print("=== Looking for profile images ===")
    for root, dirs, files in os.walk(EXPORT_DIR):
        # Check directories that might hold profile media
        if any(x in root.lower() for x in ["profile", "avatar", "media"]):
            for file in files:
                if any(file.lower().endswith(ext) for ext in [".jpg", ".jpeg", ".png", ".gif"]):
                    print(f"  {os.path.join(root, file)}")
        # Also check for profile.js content hints
        if "profile.js" in files:
            print(f"  Found profile.js: {os.path.join(root, 'profile.js')}")

if __name__ == "__main__":
    find_avatars()
