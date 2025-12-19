import asyncio
import websockets
import json
import base64
from datetime import datetime
from typing import Dict, Optional
from bot.config import WS_HOST, WS_PORT
import bot.database as db


class WebSocketServer:
    def __init__(self):
        self.clients: Dict[str, websockets.WebSocketServerProtocol] = {}
        self.pending_responses: Dict[str, asyncio.Future] = {}
        self.stream_callbacks: Dict[str, callable] = {}
        self.server = None
        
    async def register(self, websocket, pc_id: str, pc_info: dict):
        self.clients[pc_id] = websocket
        # Приводим имена полей к формату БД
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
        
        # Всегда добавляем/обновляем ПК в БД (INSERT OR REPLACE)
        # Это позволяет ПК переподключиться после очистки БД или самоуничтожения
        await db.add_pc(pc_id, ip, db_info)
        print(f"[+] PC registered: {pc_id} ({ip})")
        
    async def unregister(self, pc_id: str):
        if pc_id in self.clients:
            del self.clients[pc_id]
        # Остановить стримы этого ПК
        keys_to_remove = [k for k in self.stream_callbacks if k.startswith(pc_id)]
        for key in keys_to_remove:
            self.stream_callbacks.pop(key, None)
        await db.update_pc_status(pc_id, False)
        print(f"[-] PC disconnected: {pc_id}")
        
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
            await self.clients[pc_id].send(json.dumps(message))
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
    
    async def handle_client(self, websocket):
        pc_id = None
        
        try:
            raw = await asyncio.wait_for(websocket.recv(), timeout=10)
            data = json.loads(raw)
            
            # Проверка регистрации без подключения
            if data.get("type") == "check":
                check_pc_id = data.get("pc_id")
                exists = await db.pc_exists(check_pc_id)
                await websocket.send(json.dumps({"exists": exists, "pc_id": check_pc_id}))
                return
            
            if data.get("type") == "register":
                pc_id = data.get("pc_id")
                pc_info = data.get("info", {})
                
                # Проверяем был ли ПК уже в БД
                existing = await db.pc_exists(pc_id)
                
                await self.register(websocket, pc_id, pc_info)
                await websocket.send(json.dumps({"status": "registered", "new": not existing}))
                
                if not existing:
                    print(f"[*] New PC added to database: {pc_id}")
                else:
                    print(f"[*] PC reconnected: {pc_id}")
                
                async for message in websocket:
                    try:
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
        
        if msg_type == "response":
            msg_id = data.get("id")
            if msg_id and msg_id in self.pending_responses:
                if not self.pending_responses[msg_id].done():
                    self.pending_responses[msg_id].set_result(data.get("result", {}))
        
        elif msg_type == "register":
            # Перерегистрация от агента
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
        
        elif msg_type == "check_db":
            # Проверка регистрации в БД
            check_pc_id = data.get("pc_id", pc_id)
            exists = await db.pc_exists(check_pc_id)
            
            if not exists:
                # ПК нет в БД - запрашиваем перерегистрацию
                print(f"[!] PC {check_pc_id} not in DB, requesting re-register...")
                if websocket:
                    await websocket.send(json.dumps({"type": "need_register"}))
            else:
                # ПК есть в БД - обновляем статус
                await db.update_pc_status(check_pc_id, True)
    
    async def start(self):
        print(f"[*] WebSocket server starting on {WS_HOST}:{WS_PORT}")
        self.server = await websockets.serve(
            self.handle_client, 
            WS_HOST, 
            WS_PORT,
            ping_interval=30,
            ping_timeout=10,
            max_size=50 * 1024 * 1024  # 50MB для файлов
        )
        print(f"[+] WebSocket server running on ws://{WS_HOST}:{WS_PORT}")
        
        # Бесконечный цикл
        while True:
            await asyncio.sleep(3600)
    
    async def stop(self):
        if self.server:
            self.server.close()
            await self.server.wait_closed()


ws_server = WebSocketServer()
