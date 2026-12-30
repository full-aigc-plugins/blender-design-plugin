# Proposal

## Why

Blender Design 0.19.0 随附的 184 个运行时工具和 6 个插件工具均已注册。Codex 0.180.0 新建默认会话后，模型只能发现按名称排序的前 55 个，导致场景盘点和构图请求无法调用所需工具。只验证连接和注册数量会漏掉这种故障。

## What Changes

- 修复默认会话中工具清单的交付方式，使模型可按任务发现并调用全部已启用工具。
- 保留现有名称、参数规则、只读标记、审批边界和原始执行结果。无需用户手动添加 MCP 服务或维护白名单。
- 以真实 Codex 的模型可见清单、自然语言查询及 Blender 返回值验收，覆盖原先不可见的工具。

## Capabilities

### New Capabilities

- `codex-tool-discovery` 负责将 Blender Design 的有效工具目录提供给 Codex 默认会话并按需调用。

### Modified Capabilities

无。

## Impact

变更涉及 full-aigc-plugins 的 Codex 包生成、清单校验和设计插件的验收说明。多宿主包、已发布的版本元数据和锁定的上游技能保持不变。现场验证发现的只读事务问题由 blender-mcp 的 fix-read-tool-transactions 管理。
