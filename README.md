# Blender（三维建模）

> 建模、绑定、材质、动画、渲染与导出

**版本**：0.19.4 · **许可证**：Apache-2.0 · **技能**：38 个

[English](README.en.md) · [安装](#安装) · [快速开始](#快速开始) · [项目结构](#项目结构)

## 项目定位

受控 Blender 操作，含里程碑截图、事务回滚、白模预演与多格式校验导出。

本插件属于研发工具线，面向需要在真实仓库或真实服务上完成操作、并保留可核验结果的用户。

## 一眼看懂

```text
仓库 / 服务 / 配置 / 请求
        │
        ▼
Blender（三维建模） 技能（检查 → 计划 → 执行 → 核验）
        │
        ├── MCP 服务
        └── 固定 CLI / API
        │
        ▼
变更结果 + 证据 + 回退路径
```

## 可核验能力计数

运行时登记表 records 196 commands（Managed 模式，18 at L1）；Connector 模式登记 201 条命令，23 at L1。两种模式分别统计，不合并为一个总数。数据见 [capability-counts.json](docs/verification/capability-counts.json)。

## 能力与边界

| 能力 | 说明 | 边界 |
|---|---|---|
| 检查 | 读取当前状态与配置 | 不修改未授权目标 |
| 计划 | 说明将执行的步骤与影响 | 高风险操作需明确确认 |
| 执行 | 通过 MCP 或固定工具完成操作 | 不绕过权限与审计 |
| 核验 | 回读结果、日志与状态 | 命令成功不等于目标达成 |
| 恢复 | 保留回退路径与证据 | 不确定时不自动重放 |

## 架构与核心流程

```text
宿主 / Agent
   │  调用技能
   ▼
skills/blender-*  ──►  MCP 服务 / 固定 CLI
                              │
                              ▼
                     目标系统 / 仓库
                              │
                              ▼
                     回读、核验、报告
```

原则：

1. 先只读检查，再计划，再执行。
2. 明确目标、范围、凭据和回退方式。
3. 执行后回读真实现场，不只看退出码。
4. 不确定时停止并报告，不自动重试有副作用的操作。

## 兼容性

| 项目 | 状态 |
|---|---|
| 宿主 | 支持 MCP 的宿主 |
| 运行时 | 以插件清单与实际安装环境为准 |
| 平台 | 以发行说明与目标系统为准 |

## 安装

```bash
codex plugin marketplace add partme-ai/full-aigc-plugins
codex plugin add blender-design@full-aigc-plugins
```

安装后重启宿主，先做只读检查。若 Codex 能连接 Blender，却找不到场景、UV 或专题工具，请按[默认会话工具发现检查](docs/verification/codex-tool-discovery.md)核对安装来源和模型可见清单。

## 快速开始

1. 确认目标、环境、权限和影响范围。
2. 只读检查现状，记录基线。
3. 执行一次有界变更。
4. 回读目标状态、日志和关键指标。
5. 保存证据；失败时按回退路径恢复。

## 自动配置 MCP 运行环境

首次启动插件会优先复用已有的兼容环境。通过 `blender_auto_setup` 安装本版配套 Add-on 后，打开 Blender 的 **PartMe MCP → 接入**，将 MCP Python 留空即可。配套 Add-on 与 Runtime 均为 0.7.0-rc.7。回滚保留未引用材质和事务前的编辑，已保存工程保留原路径，未命名工程保留空路径。遇到 `ROLLBACK_FAILED` 请先重新检查场景。若 Blender 仍运行 rc.4 或更早版本，请先保存工程，升级配套 Add-on 并重启 Blender。

- **重新检测** 只检查环境。面板显示来源、Python 和 SDK 版本，保留可用的手动路径。
- **一键修复** 先查找可复用环境。缺少依赖时，修复或插件首次启动会联网创建用户专用虚拟环境，验证成功后才启用。系统 Python 和 Blender 内置 Python 保持原样。如果机器上没有 Python 3.11–3.13，先安装其中一个版本再检测。
- 本地 stdio 无需开启远程服务。需要远程接入时，先配置鉴权，再分别开启 Streamable HTTP 或 SSE。

插件检查官方 MCP SDK `>=2.2,<3` 和对应的腾讯云依赖。可在插件目录执行 `node scripts/mcp_bootstrap.mjs --bootstrap-status` 做离线检查，或执行 `node scripts/mcp_bootstrap.mjs --repair` 主动修复。配套包由 `runtime.lock.json` 的 `managedAddon` 锁定，可用 `python3 scripts/package_connector.py --managed /tmp/partme-addon.zip` 导出。见[真实 Blender 验收结果](docs/verification/mcp-environment.md)。

### 升级后保留执行设置

回滚确认后，事务前只读查询返回的临时 `objectId` 可以在同一会话直接复用。已保存和未命名工程均保留追加素材留下的空 Library 记录。

配套加载项在事务开始时备份生成图像的全部像素，回滚后重新读取所有颜色和透明度通道。只有像素、图像编辑标记和工程状态全部匹配才返回 `confirmed`。收到 `ROLLBACK_FAILED` 时应先重新检查场景和图像，原事务无法再提交。

0.19.4 的配套包使用 Blender 用户配置目录中的 `partme_blender_mcp_settings.json`。输出目录、素材目录、执行模式、素材策略和代理模型选项会在升级后恢复。`blender_auto_setup` 优先使用明确传入的 `outputRoot` 或环境变量 `PARTME_BLENDER_OUTPUT_ROOT`，其次使用已保存目录，首次使用才默认选择 `~/partme/blender/design-outputs`。指定输出目录不会改变只读模式。

正常前台启动默认开启本地 MCP。可在 **偏好设置 → 插件 → PartMe Blender MCP** 关闭自动启动。失效的旧托管缓存会自动跳过，手动指定的路径仍保留。后台运行或直接打开已有工程时需手动连接。详见[升级与连接实测](docs/verification/settings-upgrade.md)。

## 按需查阅 Blender 专业技能

`blender-use` 在制作和验收时按当前步骤选择一个专题。例如“检查商品旋转 48 帧时是否始终留出右侧 35% 的文案区”对应 `camera-framing`。“角色 GLB 在重导入后手肘错位”对应 `export-pipelines`，还可继续查阅 `verify-delivery.md`。无需另装 EL4CTEO 插件。只查连接状态或恢复会话时无需读取专业资料。

38 个对外技能中，24 个来自自有技能仓，14 个随插件维护。另有 [EL4CTEO/blender-skills](https://github.com/EL4CTEO/blender-skills) 的 28 个只读专题，包含原始参考资料和脚本，独立存放在 `vendor/upstream/`。同名的角色绑定和模拟技能不会覆盖现有入口。查看[专题与本地技能对照表](config/upstream-skill-routing.json)。

MCP 工具 `blender_skill_guide` 一次读取一个已校验文档，参数为 `topic` 及可选的 `reference`。无需连接 Blender。宿主没自动选中专题时，可以说“按本地 Blender 专业指南核对”，也可以从插件根目录运行以下命令。

```bash
python3 scripts/blender_guide.py --list
python3 scripts/blender_guide.py --topic camera-framing
python3 scripts/blender_guide.py --topic export-pipelines --reference verify-delivery.md
```

## 检查已保存的动画构图

仅适用于 Blender 5.2 或 5.3、指定的已保存工程、现有相机和网格。关闭自动执行，在独立后台进程按求值后的顶点逐帧投影。示例使用左下角为原点，依次指定左、下、右、上边界。右边界 0.65 表示右侧留出 35%。

```bash
python3 scripts/camera_audit.py --blend /absolute/shot.blend --camera Campaign \
  --objects Product --start 1 --end 48 --safe 0.05 0.10 0.65 0.95
```

- 默认自动查找 Blender。可通过 `PARTME_BLENDER_BIN` 指定可执行文件。
- 本地 stdio MCP 仅在启动端设置 `PARTME_BLENDER_AUDIT_ROOT` 为获准工程目录的绝对路径时开放 `blender_camera_audit`。传入相对此目录的 `blend`、`objects` 数组、`camera`、`start`、`end`、`safe` 数组及可选的 `min_fill`。禁止越界路径、符号链接跳转及保存参数。远程服务不提供此工具。
- CLI 返回 0 表示通过，3 表示成功测量但未达标，其他错误表示未验证。查看 `pass`、`failed_count`、前 20 条 `failures` 和 `tightest_frames`。本检查不证明无遮挡、无镜头切换或最终渲染视觉合格。未保存的修改请使用 Connector。
- 上游 45 个工具随快照保留。本版仅适配 `camera_frame` 的检查模式。其余脚本示例不能授予执行权限，MCP 事务、接管和导出约束照常生效。

本地实测覆盖 Codex、Claude Code 和 Blender 5.2.1，详见[触发与构图验收](docs/verification/el4cteo-skills.md)。

### 来源更新

[锁文件](skills.lock.json) 记录两个来源的版本、提交和摘要。只在插件侧维护映射和适配。禁止手改快照或向其中写入缓存。日常使用不拉取上游。同步任务检测新的稳定版本，核验后提交待审 PR。许可或专题集合变化时需单独复核。回退时一起恢复前一版本的快照、锁文件与适配。

```bash
python3 scripts/vendor/skill_vendor.py check --offline
python3 scripts/vendor/skill_vendor.py check
python3 tests/runtime/camera_audit_acceptance.py
```

## 配置

按插件文档配置 MCP 地址、认证方式和目标环境。不要把令牌、密码或私钥写入仓库。

## 扩展契约

新增技能时应使用 `blender-design-` 前缀，声明触发条件、权限边界和失败处理，通过 MCP 或固定工具执行，并在变更后回读核验。

## 重试、幂等与恢复

- 失败后先检查目标当前状态。
- 不自动重放已产生副作用的操作。
- 重试前确认幂等条件与回退路径。
- 保留命令、日志和结果证据。

## 数据与状态

- 凭据只从安全配置读取。
- 变更前后的状态分别记录。
- 不把生产数据复制到不受控目录。

## 安全

- 遵循最小权限原则。
- 高风险操作必须明确确认。
- 发现凭据泄露先轮换，再清理痕迹。
- 不绕过审计、权限或分支保护。

## 可观测性与运行

记录命令、目标、时间、结果和关键指标；交付前回读一次真实状态。

## 开发与验证

```bash
node --test
python3 -m pytest
```

## 打包与发布

版本与清单、市场、tag 一致；发布后重新安装并做一次只读检查。

## 升级与迁移

升级前备份配置与状态；确认兼容性；迁移后重新核验连接和权限。

## 故障排查

| 现象 | 检查 |
|---|---|
| 连接失败 | 地址、网络、认证 |
| 权限不足 | 账号角色与令牌范围 |
| 操作无效果 | 回读目标状态与日志 |
| 结果不确定 | 停止重试，先核对现场 |

## 项目结构

```text
blender-design-plugin/
├── .zcode-plugin/      # ZCode 清单
├── .codex-plugin/      # Codex 清单
├── skills/             # 38 个技能
├── docs/               # 架构与验证记录
└── assets/             # 图标与静态资源
```

## 贡献与支持

提交问题时附上插件版本、宿主、目标环境、命令、日志和预期结果。不要附凭据或生产数据。

## 许可证

Apache-2.0，见 [LICENSE](LICENSE)。
