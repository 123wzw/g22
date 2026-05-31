#!/usr/bin/env python3
import asyncio
import json
import websockets
import base64
from pathlib import Path


class ShaderHotReloadClient:
    def __init__(self, client_id: str, ws_url: str = "ws://localhost:8000/ws"):
        self.client_id = client_id
        self.ws_url = f"{ws_url}/{client_id}"
        self.websocket = None
        self.subscribed_programs = set()
        self.shader_cache = {}

    async def connect(self):
        self.websocket = await websockets.connect(self.ws_url)
        print(f"Connected as client: {self.client_id}")
        asyncio.create_task(self.listen())

    async def listen(self):
        try:
            async for message in self.websocket:
                await self.handle_message(message)
        except websockets.exceptions.ConnectionClosed:
            print("Connection closed")
        except Exception as e:
            print(f"Error in listen: {e}")

    async def handle_message(self, message: str):
        data = json.loads(message)
        msg_type = data.get("type")

        if msg_type == "shader_update":
            await self.handle_shader_update(data)
        elif msg_type == "subscribed":
            program_id = data.get("program_id")
            self.subscribed_programs.add(program_id)
            print(f"Successfully subscribed to program {program_id}")
        elif msg_type == "unsubscribed":
            program_id = data.get("program_id")
            self.subscribed_programs.discard(program_id)
            print(f"Successfully unsubscribed from program {program_id}")
        elif msg_type == "pong":
            print(f"Pong received: {data.get('timestamp')}")
        elif msg_type == "error":
            print(f"Error: {data.get('message')}")
        else:
            print(f"Unknown message type: {msg_type}")

    async def handle_shader_update(self, data: dict):
        program_id = data.get("program_id")
        version_id = data.get("version_id")
        version_number = data.get("version_number")
        spirv_b64 = data.get("spirv_binary")
        metadata = data.get("metadata")
        timestamp = data.get("timestamp")

        print(f"\n{'='*60}")
        print(f"Received shader update for program {program_id}")
        print(f"  Version ID: {version_id}")
        print(f"  Version Number: {version_number}")
        print(f"  Timestamp: {timestamp}")
        print(f"{'='*60}")

        print(f"\nMetadata:")
        print(f"  Entry points: {[ep.get('name') for ep in metadata.get('entry_points', [])]}")
        print(f"  Inputs: {len(metadata.get('inputs', []))}")
        print(f"  Outputs: {len(metadata.get('outputs', []))}")
        print(f"  Uniforms: {len(metadata.get('uniforms', []))}")

        spirv_binary = base64.b64decode(spirv_b64)
        print(f"\nSPIR-V binary size: {len(spirv_binary)} bytes")

        output_dir = Path("./received_shaders")
        output_dir.mkdir(exist_ok=True)
        output_file = output_dir / f"program_{program_id}_v{version_number}.spv"
        with open(output_file, 'wb') as f:
            f.write(spirv_binary)
        print(f"Saved shader to: {output_file}")

        self.shader_cache[(program_id, version_number)] = {
            "version_id": version_id,
            "binary": spirv_binary,
            "metadata": metadata
        }

        await self.send_acknowledgment(version_id, "success")

        print(f"\n>>> Hot reload complete! Shader is ready for use.")
        print(f"    In a real application, you would now:")
        print(f"    1. Destroy the old shader module")
        print(f"    2. Create a new shader module from the received binary")
        print(f"    3. Recreate graphics/compute pipelines")
        print(f"    4. Update descriptor sets if needed")
        print(f"{'='*60}\n")

    async def subscribe(self, program_id: int):
        message = {
            "type": "subscribe",
            "program_id": program_id
        }
        await self.websocket.send(json.dumps(message))
        print(f"Sent subscription request for program {program_id}")

    async def unsubscribe(self, program_id: int):
        message = {
            "type": "unsubscribe",
            "program_id": program_id
        }
        await self.websocket.send(json.dumps(message))
        print(f"Sent unsubscription request for program {program_id}")

    async def send_ping(self):
        message = {"type": "ping"}
        await self.websocket.send(json.dumps(message))

    async def send_acknowledgment(self, version_id: int, status: str = "success"):
        message = {
            "type": "ack_update",
            "version_id": version_id,
            "status": status
        }
        await self.websocket.send(json.dumps(message))

    async def close(self):
        if self.websocket:
            await self.websocket.close()
            print("Connection closed")


async def interactive_client():
    print("Shader Hot-Reload Client")
    print("=" * 60)
    
    client_id = input("Enter client ID (default: client_123): ").strip() or "client_123"
    
    client = ShaderHotReloadClient(client_id)
    await client.connect()

    print("\nCommands:")
    print("  subscribe <program_id> - Subscribe to shader updates")
    print("  unsubscribe <program_id> - Unsubscribe from shader updates")
    print("  ping - Send ping message")
    print("  list - List subscribed programs")
    print("  quit - Exit")
    print()

    try:
        while True:
            cmd = input("> ").strip().split()
            if not cmd:
                continue

            if cmd[0] == "quit":
                break
            elif cmd[0] == "subscribe" and len(cmd) == 2:
                await client.subscribe(int(cmd[1]))
            elif cmd[0] == "unsubscribe" and len(cmd) == 2:
                await client.unsubscribe(int(cmd[1]))
            elif cmd[0] == "ping":
                await client.send_ping()
            elif cmd[0] == "list":
                print(f"Subscribed programs: {client.subscribed_programs}")
            else:
                print("Unknown command")
            
            await asyncio.sleep(0.1)
    except KeyboardInterrupt:
        pass
    finally:
        await client.close()


async def auto_client(program_id: int):
    client = ShaderHotReloadClient("auto_client")
    await client.connect()
    
    print(f"Auto-subscribing to program {program_id}...")
    await client.subscribe(program_id)
    
    print("Waiting for shader updates... (Press Ctrl+C to exit)")
    try:
        while True:
            await client.send_ping()
            await asyncio.sleep(30)
    except KeyboardInterrupt:
        pass
    finally:
        await client.close()


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Shader Hot-Reload WebSocket Client")
    parser.add_argument("--auto", type=int, help="Auto mode: subscribe to program ID")
    parser.add_argument("--client-id", type=str, default="client_123", help="Client ID")
    
    args = parser.parse_args()
    
    if args.auto:
        asyncio.run(auto_client(args.auto))
    else:
        asyncio.run(interactive_client())
