"""
Flask Web Dashboard for RAT
Connects directly to the WebSocket server for real-time updates
"""

from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from flask_socketio import SocketIO, emit
import json
import hashlib
import secrets
import os
import asyncio
import websockets
import threading
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100 MB
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading', max_http_buffer_size=100 * 1024 * 1024)

# Configuration
WS_SERVER_HOST = os.environ.get('WS_SERVER_HOST', 'localhost')
WS_SERVER_PORT = int(os.environ.get('WS_SERVER_PORT', '8765'))

# In-memory storage
connected_pcs = {}
ws_connection = None
pending_commands = {}

class DashboardWSClient:
    def __init__(self):
        self.ws = None
        self.connected = False
        self.loop = None
        self.thread = None
        
    def start(self, username, password, key_hex):
        """Start WebSocket connection in background thread"""
        self.credentials = {
            'username': username,
            'password': password,
            'key': key_hex
        }
        self.thread = threading.Thread(target=self._run_async, daemon=True)
        self.thread.start()
        
    def _run_async(self):
        """Run the async event loop in a thread"""
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        self.loop.run_until_complete(self._connect())
        
    async def _connect(self):
        """Connect to the WebSocket server"""
        url = f"ws://{WS_SERVER_HOST}:{WS_SERVER_PORT}/dash"
        print(f"[Dashboard] Connecting to {url}...")
        
        try:
            async with websockets.connect(url, max_size=50 * 1024 * 1024) as ws:
                self.ws = ws
                self.connected = True
                print("[Dashboard] Connected to WS server")
                
                # Send encrypted auth
                key = bytes.fromhex(self.credentials['key'])
                aesgcm = AESGCM(key)
                nonce = os.urandom(12)
                
                auth_data = json.dumps({
                    'username': self.credentials['username'],
                    'password': self.credentials['password']
                }).encode()
                
                ciphertext = aesgcm.encrypt(nonce, auth_data, None)
                
                await ws.send(json.dumps({
                    'iv': nonce.hex(),
                    'ciphertext': ciphertext.hex()
                }))
                
                # Listen for messages
                async for message in ws:
                    await self._handle_message(message)
                    
        except Exception as e:
            print(f"[Dashboard] WS Error: {e}")
            self.connected = False
            
    async def _handle_message(self, message):
        """Handle incoming WebSocket message"""
        try:
            data = json.loads(message)
            msg_type = data.get('type')
            
            if msg_type == 'init':
                # Initial PC list
                for pc in data.get('pcs', []):
                    connected_pcs[pc['pc_id']] = pc
                socketio.emit('pcs_update', {'pcs': list(connected_pcs.values())})
                print(f"[Dashboard] Received {len(data.get('pcs', []))} PCs")
                
            elif msg_type == 'pc_online':
                pc_id = data.get('pc_id')
                info = data.get('info', {})
                connected_pcs[pc_id] = {
                    'pc_id': pc_id,
                    'is_online': True,
                    'ip_address': data.get('ip', 'Unknown'),
                    'name': info.get('hostname', info.get('name', pc_id)),
                    'os_info': info.get('os_info', ''),
                    'last_online': 'Now'
                }
                socketio.emit('pc_online', connected_pcs[pc_id])
                
            elif msg_type == 'pc_offline':
                pc_id = data.get('pc_id')
                if pc_id in connected_pcs:
                    connected_pcs[pc_id]['is_online'] = False
                    socketio.emit('pc_offline', {'pc_id': pc_id})
                    
            elif msg_type == 'command_result':
                cmd_id = data.get('id')
                if cmd_id in pending_commands:
                    pending_commands[cmd_id] = data.get('result', {})
                    
        except Exception as e:
            print(f"[Dashboard] Message handling error: {e}")
            
    async def send_command(self, pc_id, command, params=None):
        """Send command to a PC"""
        if not self.ws or not self.connected:
            return {'error': 'Not connected to server'}
            
        cmd_id = f"dash_{pc_id}_{secrets.token_hex(8)}"
        message = {
            'type': 'dashboard_command',
            'id': cmd_id,
            'pc_id': pc_id,
            'command': command,
            'params': params or {}
        }
        
        pending_commands[cmd_id] = None
        await self.ws.send(json.dumps(message))
        
        # Wait for response (max 30 seconds)
        for _ in range(300):
            if pending_commands.get(cmd_id) is not None:
                result = pending_commands.pop(cmd_id)
                return result
            await asyncio.sleep(0.1)
            
        pending_commands.pop(cmd_id, None)
        return {'error': 'Command timeout'}

ws_client = DashboardWSClient()

@app.route('/')
def index():
    if 'user' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        ws_url = request.form.get('ws_url', '').strip()
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        key_hex = request.form.get('key', '').strip()
        
        if not all([username, password, key_hex]):
            error = "All fields are required"
        else:
            try:
                key = bytes.fromhex(key_hex)
                if len(key) != 32:
                    error = "Key must be 32 bytes (64 hex characters)"
                else:
                    # Parse WS URL
                    if ws_url:
                        global WS_SERVER_HOST, WS_SERVER_PORT
                        ws_url = ws_url.replace('ws://', '').replace('/dash', '')
                        if ':' in ws_url:
                            WS_SERVER_HOST, port = ws_url.split(':')
                            WS_SERVER_PORT = int(port)
                    
                    session['user'] = username
                    session['key'] = key_hex
                    
                    # Start WebSocket connection
                    ws_client.start(username, password, key_hex)
                    
                    return redirect(url_for('dashboard'))
            except ValueError:
                error = "Invalid key format"
    
    return render_template('login.html', error=error)

@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('dashboard.html', username=session['user'], pcs=connected_pcs)

@app.route('/desktop/<pc_id>')
def desktop(pc_id):
    if 'user' not in session:
        return redirect(url_for('login'))
    
    pc = connected_pcs.get(pc_id)
    if not pc:
        # If PC is not found effectively, we might still want to open the desktop 
        # hoping it comes online, or show an error. For now let's pass empty data or handle in template.
        pc = {'pc_id': pc_id, 'name': 'Unknown', 'is_online': False}
        
    return render_template('desktop.html', username=session['user'], pc=pc)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/api/command', methods=['POST'])
def send_command():
    """API endpoint to send command to a PC"""
    if 'user' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
        
    data = request.json
    pc_id = data.get('pc_id')
    command = data.get('command')
    params = data.get('params', {})
    
    if not pc_id or not command:
        return jsonify({'error': 'Missing pc_id or command'}), 400
    
    # Run async command in the WS client's event loop
    if ws_client.loop and ws_client.connected:
        future = asyncio.run_coroutine_threadsafe(
            ws_client.send_command(pc_id, command, params),
            ws_client.loop
        )
        try:
            result = future.result(timeout=35)
            return jsonify(result)
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    else:
        return jsonify({'error': 'Not connected to server'}), 503

# SocketIO Events
@socketio.on('connect')
def handle_connect():
    if 'user' in session:
        emit('connected', {'user': session['user']})
        emit('pcs_update', {'pcs': list(connected_pcs.values())})

@socketio.on('get_pcs')
def handle_get_pcs():
    emit('pcs_update', {'pcs': list(connected_pcs.values())})

@socketio.on('send_command')
def handle_send_command(data):
    """Handle command from browser via SocketIO"""
    pc_id = data.get('pc_id')
    command = data.get('command')
    params = data.get('params', {})
    
    if ws_client.loop and ws_client.connected:
        future = asyncio.run_coroutine_threadsafe(
            ws_client.send_command(pc_id, command, params),
            ws_client.loop
        )
        try:
            result = future.result(timeout=35)
            emit('command_result', {'pc_id': pc_id, 'command': command, 'result': result})
        except Exception as e:
            emit('command_result', {'pc_id': pc_id, 'command': command, 'result': {'error': str(e)}})
    else:
        emit('command_result', {'pc_id': pc_id, 'command': command, 'result': {'error': 'Not connected'}})

if __name__ == '__main__':
    import socket
    
    def find_free_port(start_port=5000, max_attempts=10):
        for port in range(start_port, start_port + max_attempts):
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.bind(('', port))
                    return port
            except OSError:
                continue
        return None
    
    port = find_free_port(5000)
    if port is None:
        print("ERROR: Could not find an available port")
        exit(1)
    
    print(f"""
    ╔═══════════════════════════════════════╗
    ║     RAT Dashboard - Web Interface     ║
    ║     http://localhost:{port}             ║
    ╚═══════════════════════════════════════╝
    """)
    socketio.run(app, host='0.0.0.0', port=port, debug=False, allow_unsafe_werkzeug=True)
