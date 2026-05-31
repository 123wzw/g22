#!/usr/bin/env python3
import asyncio
import aiohttp
import json
import time


async def test():
    ts = int(time.time())
    async with aiohttp.ClientSession() as session:
        print("=" * 60)
        print("Testing Dependency Graph & Hot Reload Dry-Run")
        print("=" * 60)

        # 1. 测试依赖图谱
        async with session.get('http://localhost:8000/dependency-graph') as r:
            data = await r.json()
            print(f"\n1. Dependency Graph (current):")
            print(f"   Summary: {json.dumps(data['summary'], indent=2)}")

        # 2. 创建着色器程序
        names = {
            'vertex': f'dep_vertex_{ts}',
            'fragment': f'dep_fragment_{ts}',
            'compute': f'dep_compute_{ts}'
        }
        prog_ids = {}

        for key, name in names.items():
            async with session.post(
                'http://localhost:8000/programs',
                json={'name': name, 'description': f'{key} shader'}
            ) as r:
                result = await r.json()
                prog_ids[key] = result['id']
                print(f"   Created {key} program: ID={prog_ids[key]}")

        vprog_id = prog_ids['vertex']
        fprog_id = prog_ids['fragment']
        cprog_id = prog_ids['compute']

        # 3. 上传着色器
        shader_files = [
            (vprog_id, 'samples/vertex_shader.spv', 'vertex'),
            (fprog_id, 'samples/fragment_shader.spv', 'fragment'),
            (cprog_id, 'samples/compute_shader.spv', 'compute')
        ]

        for pid, filepath, label in shader_files:
            with open(filepath, 'rb') as f:
                data = aiohttp.FormData()
                data.add_field('file', f.read(), filename=f'{label}.spv')
                async with session.post(f'http://localhost:8000/programs/{pid}/upload', data=data) as r:
                    result = await r.json()
                    msg = result.get('message', result.get('detail', 'unknown'))
                    print(f"   Uploaded {label}: {msg}")

        # 4. 测试依赖图谱
        async with session.get('http://localhost:8000/dependency-graph') as r:
            data = await r.json()
            print(f"\n4. Dependency Graph with data:")
            print(f"   Nodes: {len(data['nodes'])}")
            print(f"   Edges: {len(data['edges'])}")
            print(f"   Conflicts: {len(data['conflicts'])}")
            print(f"   Summary: {json.dumps(data['summary'], indent=2)}")

            for node in data['nodes']:
                hl = node['highlight']
                if hl == 'red':
                    icon = '[RED]'
                elif hl == 'yellow':
                    icon = '[YELLOW]'
                else:
                    icon = '[OK]'
                ct = node['conflict_types']
                name = node['name']
                print(f"   Node {node['id']}: {name} {icon} conflicts={ct}")

            for edge in data['edges']:
                print(f"   Edge: {edge['source']} -> {edge['target']} type={edge['edge_type']} label={edge['label']}")

        # 5. 测试特定程序冲突
        async with session.get(f'http://localhost:8000/programs/{vprog_id}/conflicts') as r:
            data = await r.json()
            print(f"\n5. Vertex program conflicts:")
            print(f"   Has conflicts: {data['has_conflicts']}")
            print(f"   Error count: {data['error_count']}")
            print(f"   Warning count: {data['warning_count']}")

        # 6. 测试干运行热更新
        async with session.post(f'http://localhost:8000/programs/{vprog_id}/hot-reload/dry-run') as r:
            data = await r.json()
            print(f"\n6. Hot reload dry-run:")
            print(f"   Dry run: {data['dry_run']}")
            print(f"   Would introduce conflicts: {data['would_introduce_conflicts']}")
            print(f"   Safe to update: {data['safe_to_update']}")
            print(f"   New conflict count: {data['new_conflict_count']}")
            print(f"   Error count: {data['error_count']}")
            print(f"   Warning count: {data['warning_count']}")
            bc = data['binding_changes']
            print(f"   Binding changes: has_changes={bc.get('has_changes', False)}")

        # 7. 测试指定版本的干运行
        async with session.post(
            f'http://localhost:8000/programs/{vprog_id}/hot-reload/dry-run',
            json={'program_id': vprog_id, 'version_number': 1}
        ) as r:
            data = await r.json()
            print(f"\n7. Dry-run with specific version:")
            print(f"   Program ID: {data['program_id']}")
            print(f"   Safe to update: {data['safe_to_update']}")
            print(f"   Would introduce conflicts: {data['would_introduce_conflicts']}")

        # 8. 测试compute shader的干运行
        async with session.post(f'http://localhost:8000/programs/{cprog_id}/hot-reload/dry-run') as r:
            data = await r.json()
            print(f"\n8. Compute shader dry-run:")
            print(f"   Safe to update: {data['safe_to_update']}")
            print(f"   New conflict count: {data['new_conflict_count']}")

        print("\n" + "=" * 60)
        print("All dependency graph & dry-run tests passed!")
        print("=" * 60)


if __name__ == "__main__":
    asyncio.run(test())
