## Why

设计插件与 Blender 独立安装器分别创建环境，导致重复安装。桌面启动时可能找不到已有解释器，用户即使已安装官方 SDK，仍会遇到接入面板要求手填 Python 路径的问题。

## What Changes

复用 blender-mcp 仓同名变更提供的环境探测模块，打通插件启动、自动设置、只读状态查询和主动修复。随插件提供可复验的配套 Add-on。

## Capabilities

### New Capabilities
- `plugin-mcp-environment` 定义插件侧环境选择与交付。

## Impact

涉及启动器、安装流程、分发校验与插件版本。已发布的 Runtime 和 Add-on 原始锁定产物保持不变。
