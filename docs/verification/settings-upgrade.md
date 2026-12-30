# Blender MCP 配套包升级与连接验证

2026-12-29 在 macOS arm64 的 Blender 5.2.1 LTS 上，以独立用户配置验证 Blender Design 0.19.0 和 `0.7.0-rc.2+environment.2`。源码重新打包、插件锁定的配套包和 `package_connector.py --managed` 导出结果逐字节一致。原始发行 Add-on 和 Runtime 校验值保持不变。

[实测数据与配套包摘要](settings-upgrade-results.json) · [自动启动后的接入面板](settings-upgrade.png)

## 两条升级路径

- 从上一版 `+environment.1` 配套包升级。预置旧版五项设置、已经清理的托管 Python 和 ZCode 入口，以及非默认端口。升级后直接打开 Blender，本地服务自动启动，原始偏好和文件修改时间未变。场景、会话策略、授权目录和磁盘设置一致。应用新目录和策略后同一会话立即生效，提交无效目录未破坏有效设置，再次启动仍恢复上次保存的值。
- 从原始 `0.7.0-rc.2` 发行包升级。独立回归脚本先验证保存的只读模式，再应用交互模式，随后通过设计插件的启动脚本重新打开 Blender，核对执行策略和目录。两个前台进程分别报告 `SETTINGS_OK=upgrade` 和 `SETTINGS_OK=restart`。

同版重装后，输出目录、素材目录、执行策略、端口和旧路径偏好仍然保留，设置文件内容和修改时间不变。再将两项路径改成不存在的自定义位置，安装器报告不可用，重启后保留了原始输入。

用户正在使用的 Blender 全程保持运行。验证调用了实际安装、启用、运行环境配置和启动脚本，未通过会拒绝并发启用的 `blender_auto_setup` 在正在使用的配置上重装。

## 启动与撤销

| 操作 | Blender 实测结果 |
|---|---|
| 无设置文件 | 自动创建用户目录内的 `blender/design-outputs` 和 `blender/assets` |
| 插件拉起，无指定目录 | 采用保存的目录和策略，只有一个本地会话 |
| 插件拉起，明确指定输出目录 | 只更新输出目录，下次独立启动继续生效 |
| 关闭本地自动启动 | 恢复设置，服务保持停止 |
| 启动前撤销、加载另一个文件、直接打开已有工程 | 不会自动重新授权 |
| 设置文件损坏 | 提示错误，保留原文件，服务保持停止 |
| 正常启动 | 远程监听默认关闭，接入面板显示 stdio 就绪 |

## 真实协议连接

在禁用包索引且旧托管路径不存在的条件下，分别运行独立 Add-on 和设计插件。官方 SDK 客户端完成初始化、分页列举工具、查询 Blender 连接状态和获取 PNG 截图。每组的三个协议返回同一份工具目录。

| 服务入口 | Python | MCP SDK | stdio | Streamable HTTP | SSE | 工具数 |
|---|---|---|---|---|---|---:|
| Add-on 内置入口 | 系统 3.13.0 | 1.30.0 | 通过 | 通过 | 通过 | 184 |
| Blender Design | 插件环境 3.13.0 | 2.4.1 | 通过 | 通过 | 通过 | 190 |

两组都同时连接两个 HTTP 客户端和一个 SSE 客户端，HTTP 断开再连接成功，关闭 HTTP 后 SSE 保持运行。HTTP 和 SSE 缺少令牌或传入错误令牌均被拒绝，返回 401。测试结束关闭监听并撤销会话。远程测试只覆盖本机回环地址和临时鉴权，未验证公网、TLS 或 Windows、Linux 实机。

## 复验

在插件根目录运行 `python3 tests/runtime/settings_upgrade.py`。该脚本在临时配置中安装、升级、启动并关闭两个验证用的 Blender 窗口，结束后清理临时目录。可用 `PARTME_BLENDER_BIN` 选择可执行文件。

三种连接沿用[环境与协议验收步骤](mcp-environment.md#复验入口)，另设 `PARTME_SMOKE_STALE_CACHE=1` 模拟已清理的旧缓存。在隔离用户目录中运行 `blender-mcp/tests/runtime/remote_transport_smoke.py`，分别清空和设置 `PARTME_SMOKE_PLUGIN`，即可验证内置入口和设计插件入口。
