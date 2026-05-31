#!/usr/bin/env python3
"""
测试脚本：验证SPIR-V解析器错误处理和数据库并发修复
"""
import asyncio
import aiohttp
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))


async def test_spirv_parser_robustness():
    """测试SPIR-V解析器的健壮性"""
    print("=" * 60)
    print("Test 1: SPIR-V Parser Robustness Test")
    print("=" * 60)
    
    from app.spirv_parser import SPIRVParser, SPIRVParseError
    
    parser = SPIRVParser()
    
    test_cases = [
        ("Valid SPIR-V file", open("samples/vertex_shader.spv", "rb").read(), False),
        ("Empty file", b"", True),
        ("Too small file", b"\x00\x01\x02\x03", True),
        ("Invalid magic number", b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0a\x0b\x0c\x0d\x0e\x0f\x10\x11\x12\x13", True),
        ("Truncated file", open("samples/vertex_shader.spv", "rb").read()[:100], False),
        ("Random bytes", os.urandom(200), True),
    ]
    
    all_passed = True
    for name, data, should_raise in test_cases:
        try:
            metadata = parser.parse(data)
            if should_raise:
                print(f"  ❌ {name}: Expected error but parsed successfully")
                all_passed = False
            else:
                print(f"  ✅ {name}: Parsed successfully")
                print(f"       - Entry points: {len(metadata.entry_points)}")
                print(f"       - Parse errors: {len(metadata.parse_errors)}")
        except SPIRVParseError as e:
            if should_raise:
                print(f"  ✅ {name}: Expected error raised: {e}")
            else:
                print(f"  ❌ {name}: Unexpected error: {e}")
                all_passed = False
        except Exception as e:
            print(f"  ❌ {name}: Unexpected exception: {type(e).__name__}: {e}")
            all_passed = False
    
    return all_passed


async def test_concurrent_uploads():
    """测试并发上传着色器版本"""
    print("\n" + "=" * 60)
    print("Test 2: Concurrent Uploads Test")
    print("=" * 60)
    
    # 跳过数据库清理 - 服务运行时无法删除，使用不同的测试方式
    print("  Note: Database will remain during service run")
    
    async with aiohttp.ClientSession() as session:
        # 创建程序
        async with session.post(
            "http://localhost:8000/programs",
            json={"name": "concurrent_test", "description": "Test concurrent uploads"}
        ) as resp:
            program = await resp.json()
            program_id = program["id"]
            print(f"  Created program ID: {program_id}")
        
        # 读取测试文件
        with open("samples/vertex_shader.spv", "rb") as f:
            shader_data = f.read()
        
        # 并发上传多个版本
        async def upload_version(version_num):
            data = aiohttp.FormData()
            data.add_field('file', shader_data, filename=f'shader_{version_num}.spv')
            data.add_field('description', f'Version {version_num}')
            
            async with session.post(
                f"http://localhost:8000/programs/{program_id}/upload",
                data=data
            ) as resp:
                result = await resp.json()
                return version_num, resp.status, result
        
        print(f"  Starting 10 concurrent uploads...")
        tasks = [upload_version(i) for i in range(1, 11)]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        success_count = 0
        lock_errors = 0
        other_errors = 0
        
        for result in results:
            if isinstance(result, Exception):
                print(f"  ❌ Exception: {result}")
                other_errors += 1
            else:
                version_num, status, data = result
                if status == 200:
                    print(f"  ✅ Version {version_num}: uploaded successfully (v{data.get('version_number')})")
                    success_count += 1
                elif "database is locked" in str(data).lower():
                    print(f"  ⚠️  Version {version_num}: Database locked (handled gracefully)")
                    lock_errors += 1
                else:
                    print(f"  ❌ Version {version_num}: Status {status} - {data}")
                    other_errors += 1
        
        # 验证最终版本数量
        async with session.get(f"http://localhost:8000/programs/{program_id}/versions") as resp:
            data = await resp.json()
            total_versions = len(data["versions"])
            print(f"\n  Final version count: {total_versions}")
            print(f"  Successful uploads: {success_count}")
            print(f"  Lock errors: {lock_errors}")
            print(f"  Other errors: {other_errors}")
        
        return success_count > 0 and other_errors == 0


async def test_rollback_under_load():
    """测试在并发负载下的版本回滚"""
    print("\n" + "=" * 60)
    print("Test 3: Rollback Under Load Test")
    print("=" * 60)
    
    async with aiohttp.ClientSession() as session:
        # 获取程序ID
        async with session.get("http://localhost:8000/programs") as resp:
            data = await resp.json()
            programs = data["programs"]
            if not programs:
                print("  ❌ No programs found")
                return False
            program_id = programs[0]["id"]
            print(f"  Using program ID: {program_id}")
        
        # 执行多次回滚
        async def rollback_operation(version):
            async with session.post(
                f"http://localhost:8000/programs/{program_id}/rollback",
                json={"version_number": version}
            ) as resp:
                result = await resp.json()
                return version, resp.status, result
        
        print(f"  Testing rollback operations...")
        tasks = [rollback_operation(1), rollback_operation(3), rollback_operation(5)]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        success = 0
        for result in results:
            if isinstance(result, Exception):
                print(f"  ❌ Exception: {result}")
            else:
                version, status, data = result
                if status == 200:
                    print(f"  ✅ Rollback to v{version}: success")
                    success += 1
                else:
                    print(f"  ⚠️  Rollback to v{version}: status {status}")
        
        return success > 0


async def main():
    print("Running Shader Manager Fix Validation Tests\n")
    
    # 测试1: SPIR-V解析器健壮性
    parser_ok = await test_spirv_parser_robustness()
    
    # 测试2: 并发上传
    concurrent_ok = await test_concurrent_uploads()
    
    # 测试3: 并发下回滚
    rollback_ok = await test_rollback_under_load()
    
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"SPIR-V Parser Robustness: {'✅ PASS' if parser_ok else '❌ FAIL'}")
    print(f"Concurrent Uploads:        {'✅ PASS' if concurrent_ok else '❌ FAIL'}")
    print(f"Rollback Under Load:      {'✅ PASS' if rollback_ok else '❌ FAIL'}")
    
    if all([parser_ok, concurrent_ok, rollback_ok]):
        print("\n🎉 All tests passed! The fixes are working correctly.")
        return 0
    else:
        print("\n⚠️  Some tests failed. Please review the output.")
        return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
