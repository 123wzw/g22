#!/usr/bin/env python3
import asyncio
import aiohttp
import json
import base64
from pathlib import Path


class ShaderManagerClient:
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url

    async def create_program(self, name: str, description: str = None):
        async with aiohttp.ClientSession() as session:
            data = {"name": name}
            if description:
                data["description"] = description
            async with session.post(f"{self.base_url}/programs", json=data) as resp:
                return await resp.json()

    async def list_programs(self):
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{self.base_url}/programs") as resp:
                return await resp.json()

    async def get_program(self, program_id: int):
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{self.base_url}/programs/{program_id}") as resp:
                return await resp.json()

    async def upload_shader(self, program_id: int, file_path: Path, description: str = None):
        async with aiohttp.ClientSession() as session:
            data = aiohttp.FormData()
            data.add_field('file',
                          open(file_path, 'rb'),
                          filename=file_path.name,
                          content_type='application/octet-stream')
            if description:
                data.add_field('description', description)
            
            async with session.post(f"{self.base_url}/programs/{program_id}/upload", data=data) as resp:
                return await resp.json()

    async def list_versions(self, program_id: int):
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{self.base_url}/programs/{program_id}/versions") as resp:
                return await resp.json()

    async def get_current_version(self, program_id: int):
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{self.base_url}/programs/{program_id}/current") as resp:
                return await resp.json()

    async def rollback_version(self, program_id: int, version_number: int):
        async with aiohttp.ClientSession() as session:
            data = {"version_number": version_number}
            async with session.post(f"{self.base_url}/programs/{program_id}/rollback", json=data) as resp:
                return await resp.json()

    async def trigger_hot_reload(self, program_id: int):
        async with aiohttp.ClientSession() as session:
            async with session.post(f"{self.base_url}/programs/{program_id}/hot-reload") as resp:
                return await resp.json()

    async def list_clients(self):
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{self.base_url}/ws/clients") as resp:
                return await resp.json()


async def test_full_workflow():
    client = ShaderManagerClient()
    
    print("=" * 60)
    print("Testing Shader Manager API")
    print("=" * 60)
    
    print("\n1. Creating test program...")
    program = await client.create_program("test_shader", "Test shader program")
    print(f"   Created program: {program}")
    program_id = program["id"]
    
    print("\n2. Listing programs...")
    programs = await client.list_programs()
    print(f"   Programs: {programs}")
    
    sample_file = Path("./samples/vertex_shader.spv")
    if sample_file.exists():
        print(f"\n3. Uploading shader version 1...")
        result = await client.upload_shader(program_id, sample_file, "Initial version")
        print(f"   Upload result: {json.dumps(result, indent=2)}")
        
        print(f"\n4. Uploading shader version 2...")
        result2 = await client.upload_shader(program_id, sample_file, "Second version")
        print(f"   Upload result: {json.dumps(result2, indent=2)}")
    else:
        print(f"\n3. Sample file not found: {sample_file}")
        print("   Please run generate_sample_spirv.py first")
    
    print(f"\n5. Listing versions...")
    versions = await client.list_versions(program_id)
    print(f"   Versions: {json.dumps(versions, indent=2)}")
    
    print(f"\n6. Getting current version...")
    current = await client.get_current_version(program_id)
    print(f"   Current version: {json.dumps(current, indent=2)}")
    
    print(f"\n7. Rolling back to version 1...")
    rollback = await client.rollback_version(program_id, 1)
    print(f"   Rollback result: {json.dumps(rollback, indent=2)}")
    
    print(f"\n8. Triggering hot reload...")
    hot_reload = await client.trigger_hot_reload(program_id)
    print(f"   Hot reload result: {json.dumps(hot_reload, indent=2)}")
    
    print(f"\n9. Listing connected clients...")
    clients = await client.list_clients()
    print(f"   Clients: {json.dumps(clients, indent=2)}")
    
    print("\n" + "=" * 60)
    print("Test completed!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(test_full_workflow())
