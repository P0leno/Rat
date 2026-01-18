# Remka HTTP File Server
# Serves module files with authentication

import asyncio
import hashlib
import os
import json
from aiohttp import web
import remka_crypto

AGENTS_DIR = os.path.join(os.path.dirname(__file__), "agents")
HTTP_PORT = 8080

def calculate_checksum(filepath: str) -> str:
    """Calculate SHA256 checksum of file"""
    sha256 = hashlib.sha256()
    try:
        with open(filepath, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                sha256.update(chunk)
        return sha256.hexdigest()
    except Exception:
        return ""

def validate_auth_header(request) -> bool:
    """Validate X-Remka-Auth header"""
    auth_token = request.headers.get("X-Remka-Auth", "")
    if not auth_token:
        return False
    return remka_crypto.validate_auth(auth_token)

async def handle_agents(request):
    """Serve module files from /agents/<filename>"""
    # Validate auth
    if not validate_auth_header(request):
        return web.Response(status=403, text="Unauthorized")
    
    filename = request.match_info.get('filename', '')
    filepath = os.path.join(AGENTS_DIR, filename)
    
    if os.path.exists(filepath) and os.path.isfile(filepath):
        return web.FileResponse(filepath)
    
    return web.Response(status=404, text="Not found")

async def handle_checksum(request):
    """Get checksum for a specific file"""
    if not validate_auth_header(request):
        return web.Response(status=403, text="Unauthorized")
    
    filename = request.match_info.get('filename', '')
    filepath = os.path.join(AGENTS_DIR, filename)
    
    if os.path.exists(filepath) and os.path.isfile(filepath):
        checksum = calculate_checksum(filepath)
        return web.json_response({"filename": filename, "checksum": checksum})
    
    return web.Response(status=404, text="Not found")

async def handle_manifest(request):
    """List all agent modules with checksums and enabled status"""
    if not validate_auth_header(request):
        return web.Response(status=403, text="Unauthorized")
    
    manifest = {}
    
    if os.path.exists(AGENTS_DIR):
        for filename in os.listdir(AGENTS_DIR):
            filepath = os.path.join(AGENTS_DIR, filename)
            if os.path.isfile(filepath):
                manifest[filename] = {
                    "checksum": calculate_checksum(filepath),
                    "size": os.path.getsize(filepath),
                    "enabled": True  # TODO: Load from database per PC
                }
    
    return web.json_response(manifest)

async def handle_list_agents(request):
    """List available agent modules (public, no auth)"""
    if os.path.exists(AGENTS_DIR):
        files = os.listdir(AGENTS_DIR)
        return web.json_response({"agents": files})
    return web.json_response({"agents": []})

async def run_http_server():
    """Start the HTTP server for module distribution"""
    app = web.Application()
    app.router.add_get('/agents/manifest', handle_manifest)
    app.router.add_get('/agents/{filename}/checksum', handle_checksum)
    app.router.add_get('/agents/{filename}', handle_agents)
    app.router.add_get('/agents', handle_list_agents)
    
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', HTTP_PORT)
    await site.start()
    print(f"[+] Remka HTTP Server running on http://0.0.0.0:{HTTP_PORT}")
    print(f"    Serving files from: {AGENTS_DIR}")
    print(f"    Auth required: X-Remka-Auth header")
    
    while True:
        await asyncio.sleep(3600)

if __name__ == "__main__":
    os.makedirs(AGENTS_DIR, exist_ok=True)
    asyncio.run(run_http_server())
