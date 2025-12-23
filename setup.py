
import os
import sys
import urllib.request
import json
import subprocess
import shutil
from pathlib import Path

GITHUB_REPO = "YOUR_USERNAME/YOUR_REPO"
GITHUB_BRANCH = "main"
GITHUB_BASE_URL = f"https://raw.githubusercontent.com/{GITHUB_REPO}/{GITHUB_BRANCH}"

BOT_FILES = [
    "bot/__init__.py",
    "bot/main.py",
    "bot/config.py",
    "bot/database.py",
    "bot/ws_server.py",
    "bot/keyboards.py",
]

CLIENT_FILES = [
    "client/__init__.py",
    "client/agent.py",
]

ROOT_FILES = [
    "requirements.txt",
    "README.md",
]

def log(msg):
        print(f"[*] {msg}")

def download_file(url: str, dest: str) -> bool:
        try:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        urllib.request.urlretrieve(url, dest)
        log(f"Downloaded: {dest}")
        return True
    except Exception as e:
        print(f"[!] Error downloading {url}: {e}")
        return False

def download_from_github():
        log("Starting download from GitHub...")

    all_files = BOT_FILES + CLIENT_FILES + ROOT_FILES
    success = 0
    failed = 0

    for file_path in all_files:
        url = f"{GITHUB_BASE_URL}/{file_path}"
        if download_file(url, file_path):
            success += 1
        else:
            failed += 1

    log(f"Download complete: {success} success, {failed} failed")
    return failed == 0

def install_requirements():
        log("Installing bot requirements...")
    if os.path.exists("requirements.txt"):
        subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"],
                      check=False)

    log("Installing client requirements...")
    if os.path.exists("client/requirements.txt"):
        subprocess.run([sys.executable, "-m", "pip", "install", "-r", "client/requirements.txt"],
                      check=False)

def setup_directories():
        dirs = ["bot", "client"]
    for d in dirs:
        os.makedirs(d, exist_ok=True)
        init_file = os.path.join(d, "__init__.py")
        if not os.path.exists(init_file):
            with open(init_file, 'w') as f:
                f.write(f'\n')

def main():
        print("=" * 50)
    print("  RAT Bot Setup Script")
    print("=" * 50)

    setup_directories()

    if not download_from_github():
        print("[!] Some files failed to download. Check your internet connection and GitHub URL.")
        return

    install_requirements()

    print("\n" + "=" * 50)
    print("  Setup Complete!")
    print("=" * 50)
    print("\nTo run the bot:")
    print("  python -m bot.main")
    print("\nTo run the client:")
    print("  python -m client.agent")
    print()

if __name__ == "__main__":
    main()

