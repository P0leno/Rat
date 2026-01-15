"""
Flask Web Dashboard for RAT
macOS-style dark theme with glass-morphism effects
"""

from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from flask_socketio import SocketIO, emit
import json
import hashlib
import secrets
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)
socketio = SocketIO(app, cors_allowed_origins="*")

# Configuration
WS_SERVER_URL = os.environ.get('WS_SERVER_URL', 'ws://localhost:8765/dash')

# In-memory storage (in production, use Redis/DB)
connected_pcs = {}

@app.route('/')
def index():
    if 'user' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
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
                    # Store credentials in session for WebSocket auth
                    session['user'] = username
                    session['key'] = key_hex
                    # In production: validate against backend here
                    return redirect(url_for('dashboard'))
            except ValueError:
                error = "Invalid key format"
    
    return render_template('login.html', error=error)

@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('dashboard.html', username=session['user'], pcs=connected_pcs)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# SocketIO Events
@socketio.on('connect')
def handle_connect():
    if 'user' in session:
        emit('connected', {'user': session['user']})

@socketio.on('get_pcs')
def handle_get_pcs():
    emit('pcs_list', {'pcs': list(connected_pcs.values())})

# API endpoint to receive PC updates from the main bot
@app.route('/api/pc_update', methods=['POST'])
def pc_update():
    data = request.json
    if data.get('type') == 'pc_online':
        pc_id = data['pc_id']
        connected_pcs[pc_id] = {
            'pc_id': pc_id,
            'is_online': True,
            'ip_address': data.get('ip', 'Unknown'),
            'name': data.get('info', {}).get('name', pc_id),
            'os_info': data.get('info', {}).get('os_info', ''),
            'last_online': 'Now'
        }
        socketio.emit('pc_online', connected_pcs[pc_id])
    elif data.get('type') == 'pc_offline':
        pc_id = data['pc_id']
        if pc_id in connected_pcs:
            connected_pcs[pc_id]['is_online'] = False
            socketio.emit('pc_offline', {'pc_id': pc_id})
    return jsonify({'status': 'ok'})

if __name__ == '__main__':
    import socket
    
    def find_free_port(start_port=5000, max_attempts=10):
        """Find an available port starting from start_port"""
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
        print("ERROR: Could not find an available port (tried 5000-5009)")
        exit(1)
    
    print(f"""
    ╔═══════════════════════════════════════╗
    ║     RAT Dashboard - Flask Server      ║
    ║     http://localhost:{port}             ║
    ╚═══════════════════════════════════════╝
    """)
    socketio.run(app, host='0.0.0.0', port=port, debug=True)
