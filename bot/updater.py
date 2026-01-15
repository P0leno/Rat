"""
Update System and Module Manager
Handles version management, GitHub integration, and auto-compilation
"""
import os
import json
import hashlib
import subprocess
import asyncio
import aiohttp
import zipfile
import shutil
from pathlib import Path
from typing import Optional, Dict, List
from config import (
    GITHUB_REPO, GITHUB_TOKEN, MODULES_DIR, COMPILED_DIR,
    VERSION_FILE, CLIENT_VERSION_FILE, PYINSTALLER_PATH
)
import database as db


class VersionManager:
    """Manages version files and checks."""
    
    @staticmethod
    def read_version(version_file: str) -> str:
        """Read version from file."""
        try:
            if os.path.exists(version_file):
                with open(version_file, 'r') as f:
                    return f.read().strip()
        except:
            pass
        return "1.0.0"
    
    @staticmethod
    def write_version(version_file: str, version: str):
        """Write version to file."""
        try:
            os.makedirs(os.path.dirname(version_file), exist_ok=True)
            with open(version_file, 'w') as f:
                f.write(version)
        except Exception as e:
            print(f"Error writing version: {e}")
    
    @staticmethod
    def get_bot_version() -> str:
        """Get current bot version."""
        return VersionManager.read_version(VERSION_FILE)
    
    @staticmethod
    def get_client_version() -> str:
        """Get current client version."""
        return VersionManager.read_version(CLIENT_VERSION_FILE)
    
    @staticmethod
    def compare_versions(v1: str, v2: str) -> int:
        """Compare two version strings. Returns: -1 if v1 < v2, 0 if equal, 1 if v1 > v2"""
        def version_tuple(v):
            return tuple(map(int, (v.split("."))))
        
        try:
            t1 = version_tuple(v1)
            t2 = version_tuple(v2)
            if t1 < t2:
                return -1
            elif t1 > t2:
                return 1
            return 0
            return 0
        except:
            return 0

    @staticmethod
    async def sync_version_from_db():
        """Sync client version from file to database."""
        try:
            # Read local client version file
            client_ver = VersionManager.read_version(CLIENT_VERSION_FILE)
            
            # Check if in DB
            db_ver = await db.get_version(client_ver, "client")
            if not db_ver:
                 # Add to DB as approved
                 await db.add_version(
                     version=client_ver, 
                     version_type="client", 
                     is_approved=True,
                     changelog="Initial sync from storage"
                 )
                 print(f"Synced client version {client_ver} to DB")
        except Exception as e:
            print(f"Error syncing version: {e}")


class GitHubManager:
    """Handles GitHub repository operations."""
    
    def __init__(self):
        self.repo = GITHUB_REPO
        self.token = GITHUB_TOKEN
        self.base_url = f"https://api.github.com/repos/{self.repo}" if self.repo else None
        self.headers = {}
        if self.token:
            self.headers["Authorization"] = f"token {self.token}"
    
    async def download_file(self, path: str, save_to: str) -> bool:
        """Download file from GitHub repository."""
        if not self.repo:
            return False
        
        try:
            url = f"https://raw.githubusercontent.com/{self.repo}/main/{path}"
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=self.headers) as resp:
                    if resp.status == 200:
                        os.makedirs(os.path.dirname(save_to), exist_ok=True)
                        with open(save_to, 'wb') as f:
                            f.write(await resp.read())
                        return True
        except Exception as e:
            print(f"Error downloading file: {e}")
        return False
    
    async def download_module(self, module_path: str, save_to: str) -> bool:
        """Download module from GitHub."""
        return await self.download_file(module_path, save_to)
    
    async def get_file_hash(self, file_path: str) -> str:
        """Calculate SHA256 hash of file."""
        try:
            sha256 = hashlib.sha256()
            with open(file_path, 'rb') as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    sha256.update(chunk)
            return sha256.hexdigest()
        except:
            return ""


class AutoCompiler:
    """Auto-compiles Python scripts to .exe using PyInstaller."""
    
    def __init__(self):
        self.pyinstaller = PYINSTALLER_PATH
        self.compiled_dir = COMPILED_DIR
        os.makedirs(self.compiled_dir, exist_ok=True)
    
    def compile_script(self, script_path: str, output_name: str = None, 
                     onefile: bool = True, windowed: bool = True) -> Dict:
        """Compile Python script to .exe."""
        if not os.path.exists(script_path):
            return {"error": f"Script not found: {script_path}"}
        
        if output_name is None:
            output_name = Path(script_path).stem
        
        output_path = os.path.join(self.compiled_dir, output_name)
        
        try:
            cmd = [
                self.pyinstaller,
                '--clean',
                '--noconfirm',
                '--onefile' if onefile else '--onedir',
                '--windowed' if windowed else '--console',
                '--name', output_name,
                '--distpath', self.compiled_dir,
                '--workpath', os.path.join(self.compiled_dir, 'build'),
                '--specpath', os.path.join(self.compiled_dir, 'spec'),
                script_path
            ]
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300  # 5 minutes max
            )
            
            if result.returncode == 0:
                exe_path = os.path.join(self.compiled_dir, f"{output_name}.exe")
                if os.path.exists(exe_path):
                    return {
                        "status": "success",
                        "exe_path": exe_path,
                        "output": result.stdout
                    }
                else:
                    return {"error": "Compilation succeeded but .exe not found"}
            else:
                return {
                    "error": f"Compilation failed: {result.stderr}",
                    "output": result.stdout
                }
        except subprocess.TimeoutExpired:
            return {"error": "Compilation timeout (5 minutes)"}
        except Exception as e:
            return {"error": str(e)}
    
    async def compile_module_if_needed(self, module_path: str, module_name: str) -> Optional[str]:
        """Compile module if .exe doesn't exist."""
        exe_path = os.path.join(self.compiled_dir, f"{module_name}.exe")
        
        if os.path.exists(exe_path):
            return exe_path
        
        if not os.path.exists(module_path):
            return None
        
        result = self.compile_script(module_path, module_name)
        if result.get("status") == "success":
            return result.get("exe_path")
        
        return None


class UpdateManager:
    """Manages update process and rollbacks."""
    
    def __init__(self):
        self.version_mgr = VersionManager()
        self.github_mgr = GitHubManager()
        self.compiler = AutoCompiler()
    
    async def check_for_updates(self, pc_id: str, current_version: str, 
                               version_type: str = "client") -> List[Dict]:
        """Check for available updates."""
        return await db.get_available_updates(pc_id, current_version, version_type)
    
    async def download_update(self, version: str, version_type: str) -> Optional[str]:
        """Download update file from GitHub or database."""
        version_info = await db.get_version(version, version_type)
        if not version_info:
            return None
        
        file_path = version_info.get('file_path')
        if not file_path:
            return None
        
        # If file_path is a GitHub path, download it
        if file_path.startswith('github:'):
            github_path = file_path.replace('github:', '')
            local_path = os.path.join(COMPILED_DIR, f"{version_type}_{version}.exe")
            if await self.github_mgr.download_file(github_path, local_path):
                return local_path
        elif os.path.exists(file_path):
            return file_path
        
        return None
    
    async def install_update(self, pc_id: str, version: str, version_type: str, 
                           update_file: str) -> bool:
        """Install update on PC."""
        try:
            # Set version in database
            await db.set_pc_version(pc_id, version, version_type)
            return True
        except Exception as e:
            print(f"Error installing update: {e}")
            return False
    
    async def rollback_version(self, pc_id: str, from_version: str, 
                              to_version: str, version_type: str, reason: str = "") -> bool:
        """Rollback to previous version."""
        try:
            # Record rollback
            await db.add_rollback(pc_id, from_version, to_version, version_type, reason)
            
            # Set previous version
            await db.set_pc_version(pc_id, to_version, version_type)
            
            # Notify admins
            await self.notify_admins_rollback(pc_id, from_version, to_version, reason)
            
            return True
        except Exception as e:
            print(f"Error rolling back: {e}")
            return False
    
    async def notify_admins_rollback(self, pc_id: str, from_version: str, 
                                   to_version: str, reason: str):
        """Notify all admins about rollback."""
        # This will be called from main.py to send Telegram notifications
        pass


# Global instances
version_manager = VersionManager()
github_manager = GitHubManager()
auto_compiler = AutoCompiler()
update_manager = UpdateManager()
