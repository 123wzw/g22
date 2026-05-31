# Shader Manager API

一个用于管理OpenGL/Vulkan着色器程序的纯后端API服务，支持SPIR-V解析、热更新和版本回滚。

## 功能特性

- **SPIR-V解析器**: 解析上传的SPIR-V二进制文件，提取元数据（入口点、输入输出变量、uniform缓冲区布局）
- **热更新**: 在线更新运行时绑定的着色器，无需重启图形应用
- **版本回滚**: 存储每次上传的着色器历史版本，支持按版本号快速回滚
- **WebSocket通信**: 实时推送着色器更新到订阅的客户端

## 项目结构

```
g22/
├── app/
│   ├── __init__.py
│   ├── config.py          # 配置管理
│   ├── database.py        # 数据库连接
│   ├── models.py          # SQLAlchemy数据模型
│   ├── schemas.py         # Pydantic数据模型
│   ├── spirv_parser.py    # SPIR-V二进制解析器
│   ├── version_store.py   # 版本存储管理
│   ├── hot_reload.py      # 热更新/WebSocket管理
│   └── main.py            # FastAPI主应用
├── tools/
│   └── generate_sample_spirv.py  # 生成示例SPIR-V文件
├── tests/
│   └── test_api.py        # API测试脚本
├── examples/
│   └── websocket_client.py       # WebSocket客户端示例
├── uploads/               # 上传文件存储目录
├── requirements.txt       # Python依赖
├── run.py                 # 启动脚本
└── README.md
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 生成示例SPIR-V文件

```bash
python tools/generate_sample_spirv.py
```

这将在 `samples/` 目录下生成三个示例着色器文件：
- `vertex_shader.spv` - 顶点着色器
- `fragment_shader.spv` - 片段着色器  
- `compute_shader.spv` - 计算着色器

### 3. 启动服务

```bash
python run.py
```

服务将在 `http://localhost:8000` 启动。

### 4. 访问API文档

打开浏览器访问 `http://localhost:8000/docs` 查看Swagger API文档。

## API接口

### 着色器程序管理

| 方法 | 路径 | 描述 |
|------|------|------|
| POST | `/programs` | 创建新的着色器程序 |
| GET | `/programs` | 列出所有着色器程序 |
| GET | `/programs/{id}` | 获取指定程序信息 |
| DELETE | `/programs/{id}` | 删除着色器程序 |

### 着色器版本管理

| 方法 | 路径 | 描述 |
|------|------|------|
| POST | `/programs/{id}/upload` | 上传新的着色器版本 |
| GET | `/programs/{id}/versions` | 列出程序的所有版本 |
| GET | `/programs/{id}/versions/{n}` | 获取指定版本信息 |
| GET | `/programs/{id}/current` | 获取当前使用的版本 |
| GET | `/programs/{id}/versions/{n}/download` | 下载SPIR-V二进制 |
| POST | `/programs/{id}/rollback` | 回滚到指定版本 |

### 热更新

| 方法 | 路径 | 描述 |
|------|------|------|
| POST | `/programs/{id}/hot-reload` | 触发热更新，推送给所有订阅客户端 |
| WS | `/ws/{client_id}` | WebSocket连接端点 |

### WebSocket消息格式

#### 客户端发送

**订阅着色器更新**:
```json
{
  "type": "subscribe",
  "program_id": 1
}
```

**取消订阅**:
```json
{
  "type": "unsubscribe",
  "program_id": 1
}
```

**心跳**:
```json
{
  "type": "ping"
}
```

**确认更新**:
```json
{
  "type": "ack_update",
  "version_id": 5,
  "status": "success"
}
```

#### 服务器推送

**着色器更新**:
```json
{
  "type": "shader_update",
  "program_id": 1,
  "version_id": 5,
  "version_number": 3,
  "spirv_binary": "<base64-encoded-spirv>",
  "metadata": {
    "entry_points": [...],
    "inputs": [...],
    "outputs": [...],
    "uniforms": [...]
  },
  "timestamp": "2024-01-01T00:00:00"
}
```

## 使用示例

### 完整工作流测试

```bash
# 生成示例SPIR-V文件
python tools/generate_sample_spirv.py

# 启动服务
python run.py

# 在另一个终端运行测试
python tests/test_api.py
```

### 使用WebSocket客户端

```bash
# 交互式客户端
python examples/websocket_client.py

# 自动订阅模式
python examples/websocket_client.py --auto 1
```

## SPIR-V元数据解析

解析器提取以下元数据：

- **入口点 (Entry Points)**: 着色器的执行模型和入口函数
- **输入变量 (Inputs)**: 顶点属性等输入变量及其位置
- **输出变量 (Outputs)**: 片段颜色等输出变量
- **Uniforms**: uniform缓冲区和纹理采样器
- **存储缓冲区 (Storage Buffers)**: SSBO等可读写缓冲区

## 版本管理

每个着色器程序可以有多个版本：
- 上传时自动递增版本号
- 支持回滚到任意历史版本
- 当前版本跟踪
- 完整的元数据存储

## 热更新流程

1. 客户端通过WebSocket连接并订阅着色器程序
2. 服务端收到上传或回滚请求后更新当前版本
3. 调用 `hot-reload` 接口触发推送
4. 服务端向所有订阅客户端推送新的着色器二进制
5. 客户端接收后更新GPU上的着色器模块

## 数据库表结构

- `shader_programs`: 着色器程序基本信息
- `shader_versions`: 着色器版本历史和二进制数据
- `shader_deployments`: 部署记录

## 配置选项

在 `app/config.py` 中可以配置：

- `DATABASE_URL`: SQLite数据库路径
- `UPLOAD_DIR`: 上传文件存储目录
- `MAX_SHADER_SIZE`: 最大文件大小（默认10MB）
- `API_PORT`: API服务端口

## 技术栈

- **FastAPI**: Web框架
- **SQLAlchemy**: ORM
- **SQLite**: 数据库
- **WebSocket**: 实时通信
- **Pydantic**: 数据验证

## 注意事项

1. SPIR-V解析器实现了基础的指令解析，对于复杂着色器可能需要扩展
2. 实际的图形应用集成需要在客户端实现着色器重新编译逻辑
3. 生产环境建议使用更健壮的数据库（PostgreSQL）
4. 建议添加认证和授权机制
