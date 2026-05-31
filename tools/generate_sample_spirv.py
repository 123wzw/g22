#!/usr/bin/env python3
import struct
import argparse
from pathlib import Path


def generate_sample_vertex_shader(output_path: Path):
    words = []
    
    words.append(0x07230203)
    words.append(0x00010500)
    words.append(0x00000000)
    words.append(0x00000012)
    words.append(0x00000000)
    
    words.append((2 << 16) | 17)
    words.append(0x00000000)
    
    words.append((3 << 16) | 14)
    words.append(0x00000000)
    words.append(0x00000001)
    
    entry_point_name = "main"
    name_words = []
    for i in range(0, len(entry_point_name), 4):
        word = 0
        for j in range(4):
            if i + j < len(entry_point_name):
                word |= ord(entry_point_name[i + j]) << (j * 8)
            else:
                break
        name_words.append(word)
    
    words.append((3 + len(name_words) << 16) | 15)
    words.append(0x00000000)
    words.append(0x0000000A)
    words.extend(name_words)
    
    words.append((2 << 16) | 19)
    words.append(0x00000001)
    
    words.append((4 << 16) | 33)
    words.append(0x00000002)
    words.append(0x00000001)
    words.append(0x00000001)
    
    words.append((5 << 16) | 59)
    words.append(0x00000002)
    words.append(0x00000003)
    words.append(0x00000007)
    
    words.append((2 << 16) | 21)
    words.append(0x00000004)
    words.append(0x00000020)
    words.append(0x00000001)
    
    words.append((4 << 16) | 23)
    words.append(0x00000005)
    words.append(0x00000004)
    words.append(0x00000004)
    
    words.append((4 << 16) | 32)
    words.append(0x00000006)
    words.append(0x00000001)
    words.append(0x00000005)
    
    words.append((5 << 16) | 59)
    words.append(0x00000006)
    words.append(0x00000007)
    words.append(0x00000001)
    
    words.append((4 << 16) | 32)
    words.append(0x00000008)
    words.append(0x00000003)
    words.append(0x00000005)
    
    words.append((5 << 16) | 59)
    words.append(0x00000008)
    words.append(0x00000009)
    words.append(0x00000003)
    
    words.append((2 << 16) | 22)
    words.append(0x0000000B)
    words.append(0x00000020)
    
    words.append((4 << 16) | 23)
    words.append(0x0000000C)
    words.append(0x0000000B)
    words.append(0x00000004)
    
    words.append((4 << 16) | 32)
    words.append(0x0000000D)
    words.append(0x00000002)
    words.append(0x0000000C)
    
    words.append((5 << 16) | 59)
    words.append(0x0000000D)
    words.append(0x0000000E)
    words.append(0x00000002)
    
    words.append((2 << 16) | 38)
    words.append(0x0000000F)
    words.append(0x0000000A)
    
    words.append((5 << 16) | 5)
    words.append(0x00000003)
    
    name_str = "gl_Position"
    name_words = []
    for i in range(0, len(name_str), 4):
        word = 0
        for j in range(4):
            if i + j < len(name_str):
                word |= ord(name_str[i + j]) << (j * 8)
            else:
                break
        name_words.append(word)
    words.extend(name_words)
    
    words.append((3 << 16) | 71)
    words.append(0x00000007)
    words.append(0x0000001E)
    words.append(0x00000000)
    
    words.append((3 << 16) | 71)
    words.append(0x00000009)
    words.append(0x0000001E)
    words.append(0x00000000)
    
    words.append((4 << 16) | 71)
    words.append(0x0000000E)
    words.append(0x00000021)
    words.append(0x00000000)
    words.append(0x00000000)
    
    words.append((5 << 16) | 5)
    words.append(0x00000007)
    
    name_str = "inPosition"
    name_words = []
    for i in range(0, len(name_str), 4):
        word = 0
        for j in range(4):
            if i + j < len(name_str):
                word |= ord(name_str[i + j]) << (j * 8)
            else:
                break
        name_words.append(word)
    words.extend(name_words)
    
    words.append((5 << 16) | 5)
    words.append(0x00000009)
    
    name_str = "inColor"
    name_words = []
    for i in range(0, len(name_str), 4):
        word = 0
        for j in range(4):
            if i + j < len(name_str):
                word |= ord(name_str[i + j]) << (j * 8)
            else:
                break
        name_words.append(word)
    words.extend(name_words)
    
    words.append((5 << 16) | 5)
    words.append(0x0000000E)
    
    name_str = "outColor"
    name_words = []
    for i in range(0, len(name_str), 4):
        word = 0
        for j in range(4):
            if i + j < len(name_str):
                word |= ord(name_str[i + j]) << (j * 8)
            else:
                break
        name_words.append(word)
    words.extend(name_words)
    
    data = struct.pack(f'<{len(words)}I', *words)
    
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'wb') as f:
        f.write(data)
    
    print(f"Generated sample vertex shader: {output_path}")
    print(f"Size: {len(data)} bytes")


def generate_sample_fragment_shader(output_path: Path):
    words = []
    
    words.append(0x07230203)
    words.append(0x00010500)
    words.append(0x00000000)
    words.append(0x00000010)
    words.append(0x00000000)
    
    words.append((2 << 16) | 17)
    words.append(0x00000000)
    
    words.append((3 << 16) | 14)
    words.append(0x00000000)
    words.append(0x00000001)
    
    entry_point_name = "main"
    name_words = []
    for i in range(0, len(entry_point_name), 4):
        word = 0
        for j in range(4):
            if i + j < len(entry_point_name):
                word |= ord(entry_point_name[i + j]) << (j * 8)
            else:
                break
        name_words.append(word)
    
    words.append((3 + len(name_words) << 16) | 15)
    words.append(0x00000004)
    words.append(0x00000008)
    words.extend(name_words)
    
    words.append((2 << 16) | 19)
    words.append(0x00000001)
    
    words.append((4 << 16) | 33)
    words.append(0x00000002)
    words.append(0x00000001)
    words.append(0x00000001)
    
    words.append((5 << 16) | 59)
    words.append(0x00000002)
    words.append(0x00000003)
    words.append(0x00000007)
    
    words.append((2 << 16) | 22)
    words.append(0x00000004)
    words.append(0x00000020)
    
    words.append((4 << 16) | 23)
    words.append(0x00000005)
    words.append(0x00000004)
    words.append(0x00000004)
    
    words.append((4 << 16) | 32)
    words.append(0x00000006)
    words.append(0x00000001)
    words.append(0x00000005)
    
    words.append((5 << 16) | 59)
    words.append(0x00000006)
    words.append(0x00000007)
    words.append(0x00000001)
    
    words.append((4 << 16) | 32)
    words.append(0x00000009)
    words.append(0x00000003)
    words.append(0x00000005)
    
    words.append((5 << 16) | 59)
    words.append(0x00000009)
    words.append(0x0000000A)
    words.append(0x00000003)
    
    words.append((2 << 16) | 38)
    words.append(0x0000000B)
    words.append(0x00000008)
    
    words.append((3 << 16) | 71)
    words.append(0x00000007)
    words.append(0x0000001E)
    words.append(0x00000000)
    
    words.append((3 << 16) | 71)
    words.append(0x0000000A)
    words.append(0x0000001E)
    words.append(0x00000000)
    
    words.append((5 << 16) | 5)
    words.append(0x00000007)
    
    name_str = "fragColor"
    name_words = []
    for i in range(0, len(name_str), 4):
        word = 0
        for j in range(4):
            if i + j < len(name_str):
                word |= ord(name_str[i + j]) << (j * 8)
            else:
                break
        name_words.append(word)
    words.extend(name_words)
    
    data = struct.pack(f'<{len(words)}I', *words)
    
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'wb') as f:
        f.write(data)
    
    print(f"Generated sample fragment shader: {output_path}")
    print(f"Size: {len(data)} bytes")


def generate_compute_shader(output_path: Path):
    words = []
    
    words.append(0x07230203)
    words.append(0x00010500)
    words.append(0x00000000)
    words.append(0x00000015)
    words.append(0x00000000)
    
    words.append((2 << 16) | 17)
    words.append(0x00000000)
    
    words.append((3 << 16) | 14)
    words.append(0x00000000)
    words.append(0x00000002)
    
    entry_point_name = "main"
    name_words = []
    for i in range(0, len(entry_point_name), 4):
        word = 0
        for j in range(4):
            if i + j < len(entry_point_name):
                word |= ord(entry_point_name[i + j]) << (j * 8)
            else:
                break
        name_words.append(word)
    
    words.append((3 + len(name_words) << 16) | 15)
    words.append(0x00000005)
    words.append(0x0000000B)
    words.extend(name_words)
    
    words.append((5 << 16) | 16)
    words.append(0x0000000B)
    words.append(0x00000011)
    words.append(0x00000100)
    words.append(0x00000001)
    words.append(0x00000001)
    
    words.append((2 << 16) | 19)
    words.append(0x00000001)
    
    words.append((4 << 16) | 33)
    words.append(0x00000002)
    words.append(0x00000001)
    words.append(0x00000001)
    
    words.append((5 << 16) | 59)
    words.append(0x00000002)
    words.append(0x00000003)
    words.append(0x00000007)
    
    words.append((2 << 16) | 21)
    words.append(0x00000004)
    words.append(0x00000020)
    words.append(0x00000001)
    
    words.append((4 << 16) | 32)
    words.append(0x00000005)
    words.append(0x0000000C)
    words.append(0x00000004)
    
    words.append((5 << 16) | 59)
    words.append(0x00000005)
    words.append(0x00000006)
    words.append(0x0000000C)
    
    words.append((4 << 16) | 32)
    words.append(0x00000007)
    words.append(0x0000000C)
    words.append(0x00000004)
    
    words.append((5 << 16) | 59)
    words.append(0x00000007)
    words.append(0x00000008)
    words.append(0x0000000C)
    
    words.append((2 << 16) | 38)
    words.append(0x00000009)
    words.append(0x0000000B)
    
    words.append((4 << 16) | 71)
    words.append(0x00000006)
    words.append(0x00000021)
    words.append(0x00000000)
    words.append(0x00000000)
    
    words.append((4 << 16) | 71)
    words.append(0x00000006)
    words.append(0x00000022)
    words.append(0x00000000)
    
    words.append((4 << 16) | 71)
    words.append(0x00000008)
    words.append(0x00000021)
    words.append(0x00000000)
    words.append(0x00000001)
    
    words.append((4 << 16) | 71)
    words.append(0x00000008)
    words.append(0x00000022)
    words.append(0x00000000)
    
    words.append((5 << 16) | 5)
    words.append(0x00000006)
    
    name_str = "inputBuffer"
    name_words = []
    for i in range(0, len(name_str), 4):
        word = 0
        for j in range(4):
            if i + j < len(name_str):
                word |= ord(name_str[i + j]) << (j * 8)
            else:
                break
        name_words.append(word)
    words.extend(name_words)
    
    words.append((5 << 16) | 5)
    words.append(0x00000008)
    
    name_str = "outputBuffer"
    name_words = []
    for i in range(0, len(name_str), 4):
        word = 0
        for j in range(4):
            if i + j < len(name_str):
                word |= ord(name_str[i + j]) << (j * 8)
            else:
                break
        name_words.append(word)
    words.extend(name_words)
    
    data = struct.pack(f'<{len(words)}I', *words)
    
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'wb') as f:
        f.write(data)
    
    print(f"Generated sample compute shader: {output_path}")
    print(f"Size: {len(data)} bytes")


def main():
    parser = argparse.ArgumentParser(description="Generate sample SPIR-V binary files")
    parser.add_argument("--output-dir", type=Path, default=Path("./samples"),
                        help="Output directory for sample files")
    
    args = parser.parse_args()
    
    output_dir = Path(args.output_dir)
    
    generate_sample_vertex_shader(output_dir / "vertex_shader.spv")
    generate_sample_fragment_shader(output_dir / "fragment_shader.spv")
    generate_compute_shader(output_dir / "compute_shader.spv")
    
    print("\nAll sample shaders generated successfully!")


if __name__ == "__main__":
    main()
