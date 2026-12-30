## Purpose

设计插件与 Blender Add-on 共用环境发现规则，复用兼容依赖，安全提供只读检查和主动修复。

## ADDED Requirements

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
