# PyPhone-MCP-Server

[中文](#中文说明) | [English](#english)

---

<a name="中文说明"></a>
## 中文说明

PyPhone-MCP-Server 是专为 Android / Termux 环境构建的轻量级、高性能 Model Context Protocol (MCP) HTTP 服务端。项目基于 Python 3 标准库实现，实现零外部运行时依赖，使各类 AI 客户端能够安全、可控地调度 Termux 本地开发环境与系统工具。

### 核心特性

- **零外部运行时依赖**：基于 Python 3 标准库构建，无需安装 pip 依赖包。
- **MCP Streamable HTTP 协议**：遵循 MCP 2024-11-05 规范，采用 SSE 长连接机制，支持跨会话状态自愈与心跳维持。
- **多层安全沙箱保护**：
  - 路径严格限制在 Termux 沙箱（`/data/data/com.termux/files/home`）内，阻断 `..` 相对越界与非法绝对路径访问。
  - `git` / `gh` 工具完全开放母命令与子命令，破坏性操作由会话中人工确认约束。
- **专职工程工具集**：提供结构化文件修改（行范围/全量覆写/代码大纲）、代码全文搜索、免 root 进程/端口探查及 GitHub 操作工具。

### 运行环境

- Android 设备（搭载 Termux 环境）
- Python 3.10 或更高版本：`pkg install python`
- Git：`pkg install git`
- 可选：`daemonize`（`py-mcp.sh` 后台守护）、`pytest`（`make check`）

### 快速开始

#### 1. 克隆与目录就绪

```bash
git clone https://github.com/mgyanik/PyPhone-MCP-Server.git
cd PyPhone-MCP-Server
```

#### 2. 服务管理

使用内置脚本管理 MCP 主服务与 WebUI 进程：

```bash
chmod +x py-mcp.sh

# 启动服务
./py-mcp.sh start

# 查看运行状态与端点
./py-mcp.sh status

# 停止服务
./py-mcp.sh stop

# 重启服务
./py-mcp.sh restart
```

默认端点：
- MCP 接口服务：`http://<手机IP>:3000/mcp`
- 未设置 `MCP_AUTH_TOKEN` 时仅接受回环地址（`127.0.0.1`）；设置后需携带 `Authorization: Bearer <token>`

### 客户端接入配置

以 Claude Desktop 或兼容客户端为例，在配置文件（如 `claude_desktop_config.json`）中添加：

```json
{
  "mcpServers": {
    "phone": {
      "url": "http://<手机IP>:3000/mcp"
    }
  }
}
```

### 工具清单

| 工具名称 | 功能描述 |
| :--- | :--- |
| `read_file_or_outline` | 读取文件文本、代码大纲或指定行号区间内容 |
| `patch_file` | 支持行号范围替换、符号替换、搜索替换及新建覆盖 |
| `list_directory` | 并发遍历目录结构并返回文件元数据 |
| `search_codebase` | 高性能代码检索，自动跳过版本控制与缓存目录 |
| `move_or_delete_file` | 安全移动、复制或移除受控沙箱内的文件与目录 |
| `inspect_file_meta` | 查看文件大小、权限模式、最后修改时间及 SHA-256 哈希 |
| `find_process` | 免 root 解析 `/proc` 表，探查本地监听端口与对应进程 |
| `take_github` | 统一 Git 与 GitHub CLI 接口，完全开放 git 与 gh 母命令与子命令执行权限 |
| `read_foreground` | 读取前台应用包名、活动名与 UI 节点树（只读，`su -c` 已授权） |
| `control_foreground` | 对前台应用执行受控点击，**默认需审核**：两段式一次性令牌 + 包名白名单 + 前台校验。代码就绪，待 `ALLOWED_PACKAGE` 配置后启用；系统应用拒绝待实现 |

#### 前台控制配置

`control_foreground` 需要显式配置白名单包名，否则一律拒绝：

```bash
export ALLOWED_PACKAGE=com.example.app   # 留空 = 全部拒绝
export CONTROL_TOKEN_TTL_SECONDS=120     # 令牌有效期，单次有效
export UIAUTOMATOR_DUMP_TIMEOUT_SECONDS=10
```

调用流程为两段式：第一次不带 `token` 调用返回 `{status:"pending", token, expires_in_seconds, issued_at}`，第二次携带该 `token` 才执行；令牌单次有效，过期或复用均拒绝。

### 许可证

MIT License. 详见 [LICENSE](LICENSE) 文件。

---

<a name="english"></a>
## English

PyPhone-MCP-Server is a lightweight, high-performance Model Context Protocol (MCP) HTTP server engineered specifically for Android / Termux environments. Built entirely on the Python 3 standard library with zero external dependencies, it allows AI clients to safely interface with Termux development toolchains.

### Features

- **Zero External Dependencies**: Implemented purely using Python 3 standard library modules.
- **MCP Streamable HTTP Transport**: Compliant with the MCP 2024-11-05 specification with Server-Sent Events (SSE) and session auto-recovery.
- **Multi-layer Security Sandbox**:
  - Confined strictly to the Termux root path (`/data/data/com.termux/files/home`), blocking relative path traversal (`..`) and absolute path escape.
  - Fully open `git` / `gh` subcommands; destructive operations are bounded by in-session user confirmation.
- **Comprehensive Toolset**: Includes range-based file editors, codebase search, rootless process discovery, and controlled GitHub operations.

### Prerequisites

- Android device with Termux installed
- Python 3.10+: `pkg install python`
- Git: `pkg install git`

### Quick Start

#### 1. Clone Repository

```bash
git clone https://github.com/mgyanik/PyPhone-MCP-Server.git
cd PyPhone-MCP-Server
```

#### 2. Process Management

Manage background daemons using the control script:

```bash
chmod +x py-mcp.sh

# Start services
./py-mcp.sh start

# Check service status
./py-mcp.sh status

# Stop services
./py-mcp.sh stop

# Restart services
./py-mcp.sh restart
```

Endpoints:
- MCP Server: `http://<PHONE_IP>:3000/mcp`
- Without `MCP_AUTH_TOKEN` only loopback is accepted; when set, requests must send `Authorization: Bearer <token>`

### Client Configuration

Add the server to your MCP client configuration (e.g., `claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "phone": {
      "url": "http://<PHONE_IP>:3000/mcp"
    }
  }
}
```

### License

MIT License. See [LICENSE](LICENSE) for details.
