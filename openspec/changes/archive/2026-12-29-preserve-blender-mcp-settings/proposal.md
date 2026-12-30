## Why

设计插件的自动设置会安装整份 Add-on，启动脚本还会强制设置输出目录和执行模式。只保留本机改动无法保证用户在下一次升级后仍能使用原来的设置和连接。

## What Changes

- 打包并锁定同名 blender-mcp 变更构建的配套 Add-on。
- 自动设置保留已有有效偏好，启动时复用配套包的设置恢复和启动逻辑。
- 验证真实升级、插件启动及重复安装，更新本地版本和使用说明。

## Capabilities

### Modified Capabilities
- `plugin-mcp-environment` 增加配套升级和启动参数优先级约定。

## Impact

涉及自动设置、配套包及其摘要、分发检查和版本清单。保留已发布的 Runtime 和 Add-on 归档，不变更只读技能来源。
