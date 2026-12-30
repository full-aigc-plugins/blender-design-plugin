## Why

现有 Blender 受控工作流需要更细的构图、资产质量与动画交付指导。引入第三方原始技能可复用其专业知识，避免分叉维护或覆盖本地同名技能。

## What Changes

- 同步 EL4CTEO/blender-skills v2.1.3 的 28 个完整技能和 MIT 许可，独立锁定、核验和更新。
- 现有插件入口按场景读取原文，保留现有 38 个可发现技能和受控执行路径。
- 让已批准文件可接受限定的离线检查，区分实际测量与方法建议。用自然语言和真实 Blender 验证效果。
- 自动检测稳定发行版并提出升级 PR，保留人工合入。

## Capabilities

### New Capabilities
- `blender-skill-sources`：外部技能的只读分发、按需读取与受控使用。

### Modified Capabilities

## Impact

影响插件内技能路由、vendor 同步、锁文件、分发与 CI。保留原 MCP、会话、事务与权限接口，不写入上游、不自动安装宿主依赖。
