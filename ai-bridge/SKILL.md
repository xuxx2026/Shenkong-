---
name: shenkong-pet
description: 安装、验收并管理 Shenkong- 仓库中的 MateEngineX-Custom 双平台桌宠：从 GitHub 下载安装、创建桌面快捷方式、校验运行、启动/停止桌宠、读写 AI 人设提示词、查看云端 AI 配置与豆包/GPT/WorkBuddy 接入预设。当用户要求安装 Shenkong- 桌宠、创建桌面快捷方式、提到桌宠/Shenkong/MateEngineX 或配置桌宠 AI 时使用。
---

# Shenkong- 桌宠安装与管理 Skill

## 适用范围

本 Skill 对应 https://github.com/xuxx2026/Shenkong- 的 Windows 64 位与 macOS 便携版桌宠，内含 15 个自制 Q 版 VRM 角色（已用 `DuckCat.vrm`「小鸭猫猫」替换原 `祁煜QQ人.vrm`），以及 `ai-bridge/` 对接层。

## 标准流程：安装 + 创建桌面快捷方式 + 验收

当用户说「帮我安装 github 上的 Shenkong-，并创建桌面快捷方式」时，按顺序执行：

### 1. 一键安装（自动含桌面快捷方式与验收）

Windows：
```powershell
powershell -ExecutionPolicy Bypass -File install.ps1 -Launch
```
macOS：
```bash
bash install.sh --launch
```

若已克隆仓库，也可在仓库根目录执行：
```bash
python ai-bridge/setup.py --platform <windows|macos> --launch
```

脚本行为：从 GitHub 下载 zipball → 仅解压所需平台的便携版与 ai-bridge（跳过 Unity 源码）→ 安装到 `%LOCALAPPDATA%\Programs\Shenkong-`（Windows）或 `~/Applications/Shenkong-`（macOS）→ 创建名为 `Shenkong- 桌宠` 的桌面快捷方式 → 启动并等待 3 秒确认进程存活 → 输出 JSON 验收报告。重复执行不会覆盖用户已有的 `settings.json`、`AI_prompt.txt` 与存档。

### 2. 验收判定

验收命令：
```bash
python ai-bridge/install_helper.py verify --platform <windows|macos>
```
返回 JSON 中 `ok: true` 表示安装成功，需同时满足：
- `executable_exists: true`
- `missing_required_files: []`
- `vrm_count: 15`、`duckcat_present: true`、`old_model_removed: true`
- `shortcut_exists: true`
- 启动后 `running_pids` 非空或 `launch.alive_after_3s: true`

### 3. 常见故障处理

- **下载失败 / 代理超时**：让用户浏览器打开 `https://github.com/xuxx2026/Shenkong-/archive/refs/heads/main.zip` 下载后，改用 `powershell -ExecutionPolicy Bypass -File install.ps1 -ZipPath <本地zip> -Launch`。
- **macOS 提示「无法打开，来自身份不明的开发者」**：执行 `xattr -rd com.apple.quarantine ~/Applications/Shenkong-` 后重新双击桌面快捷方式（安装脚本已自动尝试清除）。
- **快捷方式丢失**：调用 MCP 工具 `pet_create_shortcut` 或执行 `python ai-bridge/install_helper.py shortcut`。
- **桌宠未显示角色**：确认 `StreamingAssets/CustomAvatars` 下有 `DuckCat.vrm` 与 `DuckCat_thumb.png`，在 Settings 中重新选择角色。

## 推荐调用方式（MCP）

在支持 MCP 的客户端中注册 `ai-bridge/mcp_server.py`：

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

工具列表（共 10 个）：`pet_install`、`pet_create_shortcut`、`pet_verify`、`pet_status`、`pet_start`、`pet_stop`、`pet_get_persona`、`pet_set_persona`、`pet_config_info`、`pet_list_presets`。

## 命令行直接调用

```bash
python ai-bridge/mcp_server.py --root <root> --once pet_status
python ai-bridge/install_helper.py install --root <root>
python ai-bridge/install_helper.py shortcut
python ai-bridge/install_helper.py verify
python ai-bridge/openai_compatible_proxy.py --preset doubao_ark --config ai-bridge/configs/local.json
```

## 重要约束

- **不要修改原程序 DLL、Unity 资源与许可文件**（`LICENSE.md`、`NOTICE.txt`）。
- **不要把任何 API Key、Token 写进仓库文件**；密钥仅通过环境变量或本机未纳入版本控制的文件传入。
- 程序内置 Cloud AI 的 OpenAI 端点固定为 `https://api.openai.com/v1`。豆包方舟等其他 OpenAI 兼容服务需要 `openai_compatible_proxy.py` 本地网关，或安装支持自定义 Base URL 的社区 Mod。
- 桌宠程序与素材遵循 `LICENSE.md`（MateEngine Pro License v2.1 / AGPL），仅供个人非商业使用，禁止商用与单独转售素材。`DuckCat.vrm` 的 VRM 元数据标注 `Redistribution_Prohibited` / 内部自用，公开分享前请确认授权范围。
