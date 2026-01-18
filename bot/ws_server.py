import asyncio
import websockets
import json
import base64
from datetime import datetime
from typing import Dict, Optional
import hashlib
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from config import WS_HOST, WS_PORT
import database as db
import remka_crypto

class WebSocketServer:
    def __init__(self):
        self.clients: Dict[str, websockets.WebSocketServerProtocol] = {}
        self.dashboards = set()
        self.pending_responses: Dict[str, asyncio.Future] = {}
        self.stream_callbacks: Dict[str, callable] = {}
        self.server = None

    async def register(self, websocket, pc_id: str, pc_info: dict):
        self.clients[pc_id] = websocket
        db_info = {
            'name': pc_info.get('hostname', pc_info.get('name', 'Unknown')),
            'os_info': pc_info.get('os_info', pc_info.get('os', '')),
            'cpu_info': pc_info.get('cpu_info', pc_info.get('cpu', '')),
            'gpu_info': pc_info.get('gpu_info', pc_info.get('gpu', '')),
            'ram_total': pc_info.get('ram_total', pc_info.get('ram', '')),
            'disks_info': pc_info.get('disks_info', ''),
            'devices_info': pc_info.get('devices_info', '')
        }
        ip = pc_info.get('ip', 'unknown')

        await db.add_pc(pc_id, ip, db_info)
        print(f"[+] PC registered: {pc_id} ({ip})")
        await self.broadcast_to_dashboards({"type": "pc_online", "pc_id": pc_id, "info": db_info, "ip": ip})

    async def unregister(self, pc_id: str):
        if pc_id in self.clients:
            del self.clients[pc_id]
        keys_to_remove = [k for k in self.stream_callbacks if k.startswith(pc_id)]
        for key in keys_to_remove:
            self.stream_callbacks.pop(key, None)
        await db.update_pc_status(pc_id, False)
        print(f"[-] PC disconnected: {pc_id}")
        await self.broadcast_to_dashboards({"type": "pc_offline", "pc_id": pc_id})

    def is_online(self, pc_id: str) -> bool:
        return pc_id in self.clients

    def get_online_pcs(self) -> list:
        return list(self.clients.keys())

    async def send_command(self, pc_id: str, command: str, params: dict = None, timeout: int = 30) -> Optional[dict]:
        if pc_id not in self.clients:
            return {"error": "PC is offline"}

        message_id = f"{pc_id}_{datetime.now().timestamp()}"
        message = {"id": message_id, "command": command, "params": params or {}}

        future = asyncio.get_event_loop().create_future()
        self.pending_responses[message_id] = future

        try:
            # Encrypt message before sending
            encrypted_msg = remka_crypto.encrypt_message(json.dumps(message))
            await self.clients[pc_id].send(encrypted_msg)
            result = await asyncio.wait_for(future, timeout=timeout)
            return result
        except asyncio.TimeoutError:
            return {"error": "Таймаут команды"}
        except websockets.exceptions.ConnectionClosed:
            return {"error": "Соединение потеряно"}
        except Exception as e:
            return {"error": str(e)}
        finally:
            self.pending_responses.pop(message_id, None)

    async def start_stream(self, pc_id: str, stream_type: str, callback: callable):
        if pc_id not in self.clients:
            return False

        stream_key = f"{pc_id}_{stream_type}"
        self.stream_callbacks[stream_key] = callback

        message = {"command": f"start_{stream_type}_stream", "params": {}}

        try:
            await self.clients[pc_id].send(json.dumps(message))
            return True
        except:
            return False

    async def stop_stream(self, pc_id: str, stream_type: str = None):
        if stream_type:
            stream_key = f"{pc_id}_{stream_type}"
            self.stream_callbacks.pop(stream_key, None)
        else:
            keys_to_remove = [k for k in self.stream_callbacks if k.startswith(pc_id)]
            for key in keys_to_remove:
                self.stream_callbacks.pop(key, None)

        if pc_id in self.clients:
            try:
                await self.clients[pc_id].send(json.dumps({"command": "stop_all"}))
            except:
                pass

    async def broadcast_to_dashboards(self, message: dict):
        if not self.dashboards:
            return
        data = json.dumps(message)
        to_remove = set()
        for ws in self.dashboards:
            try:
                await ws.send(data)
            except:
                to_remove.add(ws)
        self.dashboards -= to_remove

    async def handle_dashboard(self, websocket):
        try:
            raw = await asyncio.wait_for(websocket.recv(), timeout=10)
            data = json.loads(raw)
            iv = bytes.fromhex(data['iv'])
            ciphertext = bytes.fromhex(data['ciphertext'])
            
            users = await db.get_all_dashboard_users()
            authenticated_user = None
            
            for user in users:
                try:
                    key = bytes.fromhex(user['auth_key'])
                    aesgcm = AESGCM(key)
                    plaintext = aesgcm.decrypt(iv, ciphertext, None)
                    creds = json.loads(plaintext.decode())
                    
                    if creds['username'] == user['username']:
                        pass_hash = hashlib.sha256(creds['password'].encode()).hexdigest()
                        if pass_hash == user['password']:
                            authenticated_user = user
                            break
                except Exception:
                    continue
            
            if not authenticated_user:
                await websocket.close(code=4001, reason="Auth failed")
                return

            self.dashboards.add(websocket)
            
            pcs = await db.get_all_pcs()
            pc_list = []
            for pc in pcs:
                p = dict(pc)
                p['is_online'] = self.is_online(p['pc_id'])
                if p.get('created_at'): p['created_at'] = str(p['created_at'])
                if p.get('last_online'): p['last_online'] = str(p['last_online'])
                pc_list.append(p)
                
            await websocket.send(json.dumps({
                "type": "init",
                "pcs": pc_list,
                "user": authenticated_user['username']
            }))
            
            try:
                async for message in websocket:
                    try:
                        data = json.loads(message)
                        if data.get('type') == 'dashboard_command':
                            # Forward command to agent
                            pc_id = data.get('pc_id')
                            cmd_id = data.get('id')
                            command = data.get('command')
                            params = data.get('params', {})
                            
                            print(f"[Dashboard] Command {command} for {pc_id}")
                            result = await self.send_command(pc_id, command, params, timeout=120)
                            
                            await websocket.send(json.dumps({
                                "type": "command_result",
                                "id": cmd_id,
                                "result": result
                            }))
                    except json.JSONDecodeError:
                        pass
                    except Exception as e:
                        print(f"[Dashboard] Command error: {e}")
            finally:
                if websocket in self.dashboards:
                    self.dashboards.remove(websocket)
                
        except Exception as e:
            print(f"Dashboard error: {e}")
            await websocket.close()

    async def handle_client(self, websocket):
        if hasattr(websocket, 'path') and websocket.path == '/dash':
            await self.handle_dashboard(websocket)
            return

        pc_id = None

        try:
            raw = await asyncio.wait_for(websocket.recv(), timeout=10)
            
            # Try to decrypt (agent messages are encrypted)
            decrypted = remka_crypto.decrypt_message(raw)
            if decrypted:
                data = json.loads(decrypted)
            else:
                # Fallback for unencrypted messages (dashboard, etc)
                data = json.loads(raw)

            if data.get("type") == "check":
                check_pc_id = data.get("pc_id")
                exists = await db.pc_exists(check_pc_id)
                await websocket.send(json.dumps({"exists": exists, "pc_id": check_pc_id}))
                return

            if data.get("type") == "register":
                pc_id = data.get("pc_id")
                pc_info = data.get("info", {})

                existing = await db.pc_exists(pc_id)

                await self.register(websocket, pc_id, pc_info)

                if not existing:
                    print(f"[*] New PC added to database: {pc_id}")
                else:
                    print(f"[*] PC reconnected: {pc_id}")

                async for message in websocket:
                    try:
                        # Decrypt incoming agent messages
                        decrypted_msg = remka_crypto.decrypt_message(message)
                        if decrypted_msg:
                            data = json.loads(decrypted_msg)
                        else:
                            data = json.loads(message)
                        await self.process_message(pc_id, data, websocket)
                    except json.JSONDecodeError:
                        pass

        except asyncio.TimeoutError:
            print("[!] Client timeout on registration")
        except websockets.exceptions.ConnectionClosed:
            pass
        except Exception as e:
            print(f"[!] Client error: {e}")
        finally:
            if pc_id:
                await self.unregister(pc_id)

    async def process_message(self, pc_id: str, data: dict, websocket=None):
        msg_type = data.get("type", "response")
        print(f"[DEBUG] process_message: type={msg_type}, data keys={list(data.keys())}")

        if msg_type == "response":
            msg_id = data.get("id")
            print(f"[DEBUG] Response received: id={msg_id}")
            print(f"[DEBUG] Pending responses: {list(self.pending_responses.keys())}")
            if msg_id and msg_id in self.pending_responses:
                print(f"[DEBUG] Found matching pending response!")
                if not self.pending_responses[msg_id].done():
                    self.pending_responses[msg_id].set_result(data.get("result", {}))
                    print(f"[DEBUG] Result set successfully")
            else:
                print(f"[DEBUG] No matching pending response found!")

        elif msg_type == "register":
            pc_info = data.get("info", {})
            await self.register(websocket, pc_id, pc_info)
            await websocket.send(json.dumps({"status": "registered", "new": True}))
            print(f"[+] PC re-registered: {pc_id}")

        elif msg_type == "stream_frame":
            stream_type = data.get("stream_type")
            stream_key = f"{pc_id}_{stream_type}"

            if stream_key in self.stream_callbacks:
                try:
                    frame_data = base64.b64decode(data.get("data", ""))
                    await self.stream_callbacks[stream_key](frame_data)
                except Exception as e:
                    print(f"[!] Stream frame error: {e}")

        elif msg_type == "heartbeat":
            await db.update_pc_status(pc_id, True)
            # Cancel rollback timer if connection is stable
            if websocket:
                await websocket.send(json.dumps({"type": "cancel_rollback"}))

        elif msg_type == "check_db":
            check_pc_id = data.get("pc_id", pc_id)
            exists = await db.pc_exists(check_pc_id)

            if not exists:
                print(f"[!] PC {check_pc_id} not in DB, requesting re-register...")
                if websocket:
                    await websocket.send(json.dumps({"type": "need_register"}))
            else:
                await db.update_pc_status(check_pc_id, True)
        
        elif msg_type == "check_updates":
            # Client checking for updates
            current_version = data.get("version", "1.0.0")
            updates = await db.get_available_updates(pc_id, current_version, "client")
            if updates:
                latest = updates[0]
                if websocket:
                    await websocket.send(json.dumps({
                        "type": "update_available",
                        "update": {
                            "version": latest["version"],
                            "changelog": latest.get("changelog", ""),
                            "file_path": latest.get("file_path", "")
                        }
                    }))
        
        elif msg_type == "update_result":
            # Client reported update result
            result = data.get("result", {})
            if result.get("error"):
                print(f"[!] Update failed on {pc_id}: {result['error']}")
            else:
                print(f"[+] Update installed on {pc_id}: {result.get('status', 'OK')}")
        
        elif msg_type == "rollback":
            # Client rolled back version
            from_version = data.get("from_version")
            to_version = data.get("to_version")
            reason = data.get("reason", "")
            await db.add_rollback(pc_id, from_version, to_version, "client", reason)
            # Broadcast to dashboards for admin notification
            await self.broadcast_to_dashboards({
                "type": "rollback",
                "pc_id": pc_id,
                "from_version": from_version,
                "to_version": to_version,
                "reason": reason
            })
            print(f"[!] Rollback on {pc_id}: {from_version} -> {to_version} ({reason})")

        elif msg_type == "check_updates":
            check_pc_id = data.get("pc_id", pc_id)
            client_version = data.get("version", "unknown")
            
            # Update PC version if needed
            pc = await db.get_pc(check_pc_id)
            if pc and pc.get('current_version') != client_version:
                await db.set_pc_version(check_pc_id, client_version)
            
            # Check for pending updates
            from updater import VersionManager
            update_info = await VersionManager.check_for_updates(check_pc_id)
            
            if update_info.get("has_updates") and websocket:
                await websocket.send(json.dumps({
                    "type": "updates_available",
                    "updates": update_info.get("pending_updates", [])
                }))

    async def start(self):
        print(f"[*] WebSocket server starting on {WS_HOST}:{WS_PORT}")
        self.server = await websockets.serve(
            self.handle_client,
            WS_HOST,
            WS_PORT,
            ping_interval=30,
            ping_timeout=10,
            max_size=50 * 1024 * 1024
        )
        print(f"[+] WebSocket server running on ws://{WS_HOST}:{WS_PORT}")

        while True:
            await asyncio.sleep(3600)

    async def stop(self):
        if self.server:
            self.server.close()
            await self.server.wait_closed()

ws_server = WebSocketServer()
