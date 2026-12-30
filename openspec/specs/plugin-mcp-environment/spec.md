# plugin-mcp-environment Specification

## Purpose
设计插件与 Blender Add-on 共用环境发现规则，复用兼容依赖，安全提供只读检查和主动修复。

## Requirements

### Requirement: 启动环境复用
插件 MUST 校验锁定运行时与候选依赖，复用兼容的独立安装器、已有 Python 或插件环境，保留虚拟环境路径。

#### Scenario: 已有可用环境
- **WHEN** 启动插件并发现满足运行时依赖的已有解释器
- **THEN** 无需重新安装即可提供 stdio 服务，仍从锁定产物加载 PartMe 代码

#### Scenario: 缺少依赖
- **WHEN** 仅请求状态或请求修复
- **THEN** 状态只读且不联网，修复在私有环境准备依赖，校验通过才启用，安装日志不污染协议输出

### Requirement: 分发与接入
插件 SHALL 为自动设置提供包含检测和修复能力的可校验 Add-on，传递可用的运行环境并保留用户的有效覆盖。

#### Scenario: 配套使用
- **WHEN** 安装配套包或通过自动设置启动 Blender
- **THEN** 配套包来源和摘要可核验，真实 Blender 可复用插件环境，无需用户手填 Python

### Requirement: 配套安装包升级兼容
插件 MUST 使用校验过的配套 Add-on 支持执行设置持久化、自动启动和旧托管路径回退，保留原有已发布的制品及用户配置。

#### Scenario: 升级和重装
- **WHEN** 自动安装或导出配套包再安装，且已有旧执行设置和失效的缓存偏好
- **THEN** 旧设置在重启后仍可用，原始发行包校验值不变，旧缓存路径不会阻止发现可用 Python，普通手动配置不被清除

### Requirement: 设计插件与前台启动一致
插件 SHALL 在启动 Blender 时复用 Add-on 的恢复逻辑，保留用户选择的执行策略并避免重复启动。

#### Scenario: 目录优先级
- **WHEN** 自动设置启动 Blender 且已有保存的执行设置
- **THEN** 未提供目录时沿用保存的目录，显式传入目录时只覆盖输出目录，已启动的会话不重建
