
import os
import sys
import urllib.request
import subprocess
from pathlib import Path

def log(msg):
    print(f"[*] {msg}")

def get_github_raw_url(repo_url: str, branch: str = "main", file_path: str = "") -> str:
    repo_url = repo_url.rstrip('/')
    if repo_url.endswith('.git'):
        repo_url = repo_url[:-4]

    parts = repo_url.replace('https://github.com/', '').split('/')
    if len(parts) >= 2:
        user, repo = parts[0], parts[1]
        return f"https://raw.githubusercontent.com/{user}/{repo}/{branch}/{file_path}"
    return None

def download_file(url: str, dest: str) -> bool:
        try:
        os.makedirs(os.path.dirname(dest) if os.path.dirname(dest) else '.', exist_ok=True)
        urllib.request.urlretrieve(url, dest)
        log(f"✓ {dest}")
        return True
    except Exception as e:
        print(f"[!] Error: {dest} - {e}")
        return False

def download_repo_files(repo_url: str, branch: str = "main"):
        base_url = get_github_raw_url(repo_url, branch)
    if not base_url:
        print("[!] Invalid GitHub URL")
        return False

    log(f"Downloading from: {base_url}")

    files = [
        "bot/__init__.py",
        "bot/main.py",
        "bot/config.py",
        "bot/database.py",
        "bot/ws_server.py",
        "bot/keyboards.py",
        "client/__init__.py",
        "client/agent.py",
        "client/requirements.txt",
        "requirements.txt",
        "README.md",
    ]

    success = 0
    for file_path in files:
        url = f"{base_url}/{file_path}"
        if download_file(url, file_path):
            success += 1

    log(f"Downloaded {success}/{len(files)} files")
    return success > 0

def install_dependencies():
        log("Installing dependencies...")

    if os.path.exists("requirements.txt"):
        subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"],
                      check=False)

    if os.path.exists("client/requirements.txt"):
        subprocess.run([sys.executable, "-m", "pip", "install", "-r", "client/requirements.txt"],
                      check=False)

def main():
    if len(sys.argv) < 2:
        print("Usage: python download.py <github_repo_url> [branch]")
        print("Example: python download.py https://github.com/user/rat-bot main")
        sys.exit(1)

    repo_url = sys.argv[1]
    branch = sys.argv[2] if len(sys.argv) > 2 else "main"

    print("=" * 60)
    print("  RAT Bot Component Downloader")
    print("=" * 60)
    print()

    os.makedirs("bot", exist_ok=True)
    os.makedirs("client", exist_ok=True)

    if download_repo_files(repo_url, branch):
        log("Files downloaded successfully!")

        install_dependencies()

        print()
        print("=" * 60)
        print("  Setup Complete!")
        print("=" * 60)
        print("\nTo run:")
        print("  Bot:   python -m bot.main")
        print("  Client: python -m client.agent")
    else:
        print("[!] Download failed!")

if __name__ == "__main__":
    main()

