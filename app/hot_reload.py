import asyncio
import json
import base64
from typing import Dict, Set, Optional, Any, Callable
from dataclasses import dataclass, asdict
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class ShaderUpdateMessage:
    type: str
    program_id: int
    version_id: int
    version_number: int
    spirv_binary: str
    metadata: Dict[str, Any]
    timestamp: str

    def to_json(self) -> str:
        return json.dumps(asdict(self))


@dataclass
class ClientInfo:
    client_id: str
    subscribed_programs: Set[int]
    last_seen: datetime


class HotReloadManager:
    def __init__(self):
        self.clients: Dict[str, ClientInfo] = {}
        self.subscriptions: Dict[int, Set[str]] = {}
        self.update_callbacks: Set[Callable] = set()

    def add_client(self, client_id: str) -> ClientInfo:
        client = ClientInfo(
            client_id=client_id,
            subscribed_programs=set(),
            last_seen=datetime.utcnow()
        )
        self.clients[client_id] = client
        logger.info(f"Client connected: {client_id}")
        return client

    def remove_client(self, client_id: str):
        if client_id in self.clients:
            client = self.clients[client_id]
            for program_id in client.subscribed_programs:
                self._unsubscribe_from_program(client_id, program_id)
            del self.clients[client_id]
            logger.info(f"Client disconnected: {client_id}")

    def subscribe_to_program(self, client_id: str, program_id: int):
        if client_id not in self.clients:
            self.add_client(client_id)
        
        client = self.clients[client_id]
        client.subscribed_programs.add(program_id)
        client.last_seen = datetime.utcnow()
        
        if program_id not in self.subscriptions:
            self.subscriptions[program_id] = set()
        self.subscriptions[program_id].add(client_id)
        
        logger.info(f"Client {client_id} subscribed to program {program_id}")

    def unsubscribe_from_program(self, client_id: str, program_id: int):
        self._unsubscribe_from_program(client_id, program_id)
        if client_id in self.clients:
            self.clients[client_id].last_seen = datetime.utcnow()

    def _unsubscribe_from_program(self, client_id: str, program_id: int):
        if client_id in self.clients:
            self.clients[client_id].subscribed_programs.discard(program_id)
        
        if program_id in self.subscriptions:
            self.subscriptions[program_id].discard(client_id)
            if not self.subscriptions[program_id]:
                del self.subscriptions[program_id]
        
        logger.info(f"Client {client_id} unsubscribed from program {program_id}")

    def get_subscribed_clients(self, program_id: int) -> Set[str]:
        return self.subscriptions.get(program_id, set())

    def create_update_message(
        self,
        program_id: int,
        version_id: int,
        version_number: int,
        spirv_binary: bytes,
        metadata: Dict[str, Any]
    ) -> ShaderUpdateMessage:
        return ShaderUpdateMessage(
            type="shader_update",
            program_id=program_id,
            version_id=version_id,
            version_number=version_number,
            spirv_binary=base64.b64encode(spirv_binary).decode('ascii'),
            metadata=metadata,
            timestamp=datetime.utcnow().isoformat()
        )

    async def broadcast_update(
        self,
        program_id: int,
        update_message: ShaderUpdateMessage,
        send_callback: Callable[[str, str], None]
    ) -> int:
        clients = self.get_subscribed_clients(program_id)
        message_json = update_message.to_json()
        
        sent_count = 0
        for client_id in clients:
            try:
                send_callback(client_id, message_json)
                sent_count += 1
                logger.info(f"Sent shader update to client {client_id} for program {program_id}")
            except Exception as e:
                logger.error(f"Failed to send update to client {client_id}: {e}")
        
        return sent_count

    def register_update_callback(self, callback: Callable):
        self.update_callbacks.add(callback)

    def unregister_update_callback(self, callback: Callable):
        self.update_callbacks.discard(callback)

    async def trigger_update_callbacks(self, program_id: int, update_message: ShaderUpdateMessage):
        for callback in self.update_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(program_id, update_message)
                else:
                    callback(program_id, update_message)
            except Exception as e:
                logger.error(f"Error in update callback: {e}")

    def get_client_status(self, client_id: str) -> Optional[Dict[str, Any]]:
        if client_id not in self.clients:
            return None
        
        client = self.clients[client_id]
        return {
            "client_id": client.client_id,
            "subscribed_programs": list(client.subscribed_programs),
            "last_seen": client.last_seen.isoformat()
        }

    def get_all_clients(self) -> Dict[str, Any]:
        return {
            client_id: {
                "subscribed_programs": list(client.subscribed_programs),
                "last_seen": client.last_seen.isoformat()
            }
            for client_id, client in self.clients.items()
        }

    def cleanup_inactive_clients(self, timeout_seconds: int = 3600) -> int:
        now = datetime.utcnow()
        inactive_clients = []
        
        for client_id, client in self.clients.items():
            if (now - client.last_seen).total_seconds() > timeout_seconds:
                inactive_clients.append(client_id)
        
        for client_id in inactive_clients:
            self.remove_client(client_id)
        
        return len(inactive_clients)


hot_reload_manager = HotReloadManager()


class WebSocketConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, Any] = {}
        self.hot_reload = hot_reload_manager

    async def connect(self, client_id: str, websocket: Any):
        await websocket.accept()
        self.active_connections[client_id] = websocket
        self.hot_reload.add_client(client_id)

    def disconnect(self, client_id: str):
        if client_id in self.active_connections:
            del self.active_connections[client_id]
        self.hot_reload.remove_client(client_id)

    async def send_message(self, client_id: str, message: str):
        if client_id in self.active_connections:
            await self.active_connections[client_id].send_text(message)

    async def broadcast_to_program(self, program_id: int, message: str):
        clients = self.hot_reload.get_subscribed_clients(program_id)
        for client_id in clients:
            await self.send_message(client_id, message)

    async def handle_message(self, client_id: str, message: str):
        try:
            data = json.loads(message)
            msg_type = data.get("type")
            
            if msg_type == "subscribe":
                program_id = data.get("program_id")
                if program_id is not None:
                    self.hot_reload.subscribe_to_program(client_id, program_id)
                    await self.send_message(client_id, json.dumps({
                        "type": "subscribed",
                        "program_id": program_id,
                        "success": True
                    }))
            
            elif msg_type == "unsubscribe":
                program_id = data.get("program_id")
                if program_id is not None:
                    self.hot_reload.unsubscribe_from_program(client_id, program_id)
                    await self.send_message(client_id, json.dumps({
                        "type": "unsubscribed",
                        "program_id": program_id,
                        "success": True
                    }))
            
            elif msg_type == "ping":
                await self.send_message(client_id, json.dumps({
                    "type": "pong",
                    "timestamp": datetime.utcnow().isoformat()
                }))
            
            elif msg_type == "ack_update":
                version_id = data.get("version_id")
                status = data.get("status", "success")
                logger.info(f"Client {client_id} acknowledged update for version {version_id}: {status}")
            
            else:
                await self.send_message(client_id, json.dumps({
                    "type": "error",
                    "message": f"Unknown message type: {msg_type}"
                }))
        
        except json.JSONDecodeError:
            await self.send_message(client_id, json.dumps({
                "type": "error",
                "message": "Invalid JSON"
            }))
        except Exception as e:
            logger.error(f"Error handling message from {client_id}: {e}")
            await self.send_message(client_id, json.dumps({
                "type": "error",
                "message": str(e)
            }))


ws_manager = WebSocketConnectionManager()
