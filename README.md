# Shenkong- · 自制 3D 桌宠（Windows / macOS 双平台，DuckCat 版）

本项目基于开源桌宠 [shinyflvre/Mate-Engine](https://github.com/shinyflvre/Mate-Engine)（Windows）与 [CJackHwang/Mate-Engine-Mac-X](https://github.com/CJackHwang/Mate-Engine-Mac-X)（macOS 原生移植版）二次开发：

- 已彻底移除官方受版权保护的内置角色（Zome / Aldina / Lazuli / Ayrina）；
- 内置 15 个自制 Q 版 VRM 角色模型及缩略图；
- **已用 `DuckCat.vrm`（小鸭猫猫）替换原 `祁煜QQ人.vrm`**，同步替换缩略图 `DuckCat_thumb.png`，Windows 与 macOS 两个平台均已生效；
- 无本机硬编码路径，解压到任意目录均可运行，默认中文界面，支持自由添加 `.vrm` 角色；
- 仓库同时提供 `ai-bridge/` 对接层，供豆包、WorkBuddy、GPT / OpenAI 等 AI 软件安装、验收与调用。

> **版权与许可**：程序本体及原始资源遵循根目录 [LICENSE.md](./LICENSE.md)（MateEngine Pro License v2.1 / AGPL）与 [NOTICE.txt](./NOTICE.txt)，仅限个人非商业使用，严禁商用或上架商业应用商店；`ai-bridge/` 为独立新增代码（MIT）。`DuckCat.vrm` 元数据标注为「内部自用 / Redistribution_Prohibited」，对外二次分发前请确认授权。

---

## 一、他人如何安装（含桌面快捷方式与自动验收）

### 方式 A：一条命令（Windows）

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1 -Launch
```

### 方式 B：一条命令（macOS，需已安装 Python 3）

```bash
bash install.sh --launch
```

脚本会自动从 GitHub 下载仓库 → 只解压当前平台的便携程序 → 安装到 `%LOCALAPPDATA%\Programs\Shenkong-`（Windows）或 `~/Applications/Shenkong-`（macOS）→ 创建名为 **Shenkong- 桌宠** 的桌面快捷方式 → 启动并等待 3 秒确认进程存活 → 打印验收 JSON（`ok: true` 即成功）。重复安装不会覆盖已有的 `settings.json`、`AI_prompt.txt` 与存档。

### 方式 C：让 AI 软件执行

把下面这句话发给豆包 / WorkBuddy / GPT 等支持命令执行的 AI 即可：

> 请帮我安装 github 上的 Shenkong-，并创建桌面快捷方式，然后验证桌宠能正常运行。

AI 应读取 `ai-bridge/manifest.json` 或 `ai-bridge/SKILL.md`，执行上述一键命令，并调用 `python ai-bridge/install_helper.py verify` 检查验收结果。

### 手动验收

```bash
python ai-bridge/install_helper.py verify          # Windows
python3 ai-bridge/install_helper.py verify --platform macos
```

`ok: true` 需同时满足：主程序存在、必需资源齐全、15 个 VRM 含 `DuckCat.vrm`、桌面快捷方式存在、启动后进程存活。

### 安装失败怎么办

- **下载超时 / 代理问题**：浏览器打开 `https://github.com/xuxx2026/Shenkong-/archive/refs/heads/main.zip` 下载后执行
  `powershell -ExecutionPolicy Bypass -File install.ps1 -ZipPath <本地zip路径> -Launch`。
- **macOS 提示「已损坏」或「无法验证开发者」**：终端执行 `xattr -rd com.apple.quarantine ~/Applications/Shenkong-`，然后双击桌面快捷方式（安装脚本已自动尝试清除）。
- **快捷方式误删**：执行 `python ai-bridge/install_helper.py shortcut` 重建。

---

## 二、直接运行与自定义角色

- **Windows**：进入 `App-Windows-Portable/`，双击 `MateEngineX.exe`。
- **macOS**：支持 Apple Silicon 与 Intel（Universal 通用二进制），打开 `App-macOS-Portable/MateEngineX.app`；首次打开若被 Gatekeeper 拦截，按上节 `xattr` 命令放行。
- **手动添加新角色**（无需重新编译）：把 `.vrm` 放进 `StreamingAssets/CustomAvatars/`，可选将 `模型名_thumb.png` 放进 `Thumbnails/`，重启程序自动识别。
  - Windows 路径：`App-Windows-Portable/MateEngineX_Data/StreamingAssets/CustomAvatars/`
  - macOS 路径：右键 `MateEngineX.app` → 显示包内容 → `Contents/Resources/Data/StreamingAssets/CustomAvatars/`

---

## 三、让不同 AI 软件使用这个桌宠

程序内置的 Cloud AI 端点在编译时固定为官方地址（OpenAI `https://api.openai.com/v1`、Groq `https://api.groq.com/openai/v1`、Claude `https://api.anthropic.com/v1`），面板未开放 Base URL 自定义。

| AI 软件 | 推荐方式 | 说明 |
| --- | --- | --- |
| **GPT / OpenAI** | 桌宠 Settings → AI → OpenAI，填入 OpenAI API Key | 原生支持，可直接选用 GPT 模型对话 |
| **豆包（火山方舟 Ark）** | 运行 `ai-bridge/openai_compatible_proxy.py` 本地网关，或安装支持自定义 Base URL 的社区 Mod | 方舟提供 OpenAI 兼容端点，通过 `http://127.0.0.1:17890/v1` 桥接 |
| **WorkBuddy** | 导入 `ai-bridge/SKILL.md` 作 Skill，或注册 `ai-bridge/mcp_server.py` 为 MCP Server | 10 个工具：安装、快捷方式、验收、状态、启停、人设、配置引导、预设 |
| **其他支持 MCP 的 AI** | 接入 `ai-bridge/mcp_server.py`（stdio）或读取 `ai-bridge/manifest.json` | 统一工具接口，无需改动原程序二进制 |

### MCP 注册示例

```json
{
  "mcpServers": {
    "shenkong-pet": {
      "command": "python",
      "args": ["<仓库或安装目录绝对路径>/ai-bridge/mcp_server.py", "--root", "<仓库或安装目录绝对路径>"]
    }
  }
}
```

### 豆包 / DeepSeek / Ollama 本地网关

```bash
python ai-bridge/openai_compatible_proxy.py \
  --upstream-base https://ark.cn-beijing.volces.com/api/v3 \
  --upstream-key "%ARK_API_KEY%" \
  --upstream-model doubao-seed-1-6-250615 \
  --port 17890
```

参数模板见 `ai-bridge/configs/providers.example.json`。网关只监听 `127.0.0.1`，不会把密钥写入仓库。要让桌宠本体将对话请求发到网关，需安装支持自定义 Base URL 的社区 Mod 并将 Base URL 指向 `http://127.0.0.1:17890/v1`。

---

## 四、目录结构

```text
Shenkong-/
├── README.md / LICENSE.md / NOTICE.txt
├── install.ps1                       # Windows 一键安装 + 快捷方式 + 验收
├── install.sh                        # macOS 一键安装 + 快捷方式 + 验收
├── App-Windows-Portable/             # Windows 便携版（含 DuckCat.vrm）
├── App-macOS-Portable/               # macOS 便携版（含 DuckCat.vrm）
└── ai-bridge/
    ├── manifest.json                 # 机器可读清单（供 AI 软件读取）
    ├── SKILL.md                      # AI Skill：安装/验收/管理标准流程
    ├── setup.py                      # 下载+解压+安装+快捷方式+验收
    ├── install_helper.py             # 安装、快捷方式、验收核心逻辑
    ├── mcp_server.py                 # MCP Server（10 个工具，零第三方依赖）
    ├── openai_compatible_proxy.py    # 本地 OpenAI 兼容网关（含 SSE 流式）
    └── configs/providers.example.json
```

> 本仓库仅收录两套可直接运行的便携版与 AI 对接层，未包含约 3.66GB 的 Unity `SourceCode/` 工程，以符合 GitHub 仓库体积限制。

## 五、许可与致谢

- 上游桌宠：[shinyflvre/Mate-Engine](https://github.com/shinyflvre/Mate-Engine)、[CJackHwang/Mate-Engine-Mac-X](https://github.com/CJackHwang/Mate-Engine-Mac-X)
- 内置本地模型：Qwen 2.5 1.5B（Apache 2.0）；第三方声明见 `NOTICE.txt`
- 本仓库不含任何 API 密钥，请勿提交密钥
