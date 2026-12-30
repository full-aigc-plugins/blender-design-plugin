# Blender MCP 运行环境与三种连接验收

2026-12-29 在 macOS arm64、Blender 5.2.1 LTS 上验证 Blender Design 0.18.0 本地候选版。所有测试都使用隔离配置，MCP Python 保持空白。配套 Add-on 的 SHA-256 与 `runtime.lock.json` 的 `managedAddon` 一致，原发行版 Runtime 与 Add-on 归档保留。

## 前台 Blender

通过自动设置模块安装配套 Add-on，启用并保存偏好。重启后读取到插件入口和可用的插件环境。另开真实前台窗口，使用官方 SDK 同时启动 stdio、Streamable HTTP 和 SSE 客户端。三个客户端均完成初始化，调用 `blender_connection_status` 返回的会话 ID 均与前台窗口一致。面板显示 stdio 已就绪，两个远程监听器各有一个在线客户端。

![真实 Blender 接入面板](mcp-environment-live.png)

## 运行环境与连接

| 验收场景 | 实际使用的环境 | 结果 |
| --- | --- | --- |
| 独立 Add-on 自动查找系统环境 | Python 3.13.0，SDK 1.30.0 | 三种连接各列出 184 个工具 |
| Blender 一键修复后，设计插件复用该环境 | Python 3.12.12，SDK 2.4.1 | 三种连接各列出 190 个工具 |
| 设计插件准备私有环境后，Blender 复用该环境 | Python 3.13.0，SDK 2.4.1 | 三种连接各列出 190 个工具 |
| 插件与独立入口分别在首帧额外等待 5.5 秒 | Python 3.13.0，SDK 2.4.1 | 两轮均返回 PNG，工具数分别为 190 和 184 |

每轮均校验了五个客户端的分页工具清单、参数定义、连接状态与真实的 32×24 PNG 响应。HTTP 和 SSE 同时在线时分别建立两个和一个客户端。缺少或使用错误的令牌均返回 401。HTTP 断开后计数归零，重连成功，单独停用 HTTP 时 SSE 继续运行。结束后检查前台和五轮后台使用的 12 个端口，均无残留监听。

首次并发截图曾超过旧客户端的 5 秒等待时间，同一主线程上的状态查询也会排队。修正后只为截图和会话状态提供更长的响应等待。延迟场景只在测试进程中让第一次截图额外等待 5.5 秒，随后执行真实渲染。

## 一键修复与复用

- 在独立 Blender 进程中将候选范围限制为没有 SDK 的临时 Python 和修复后的缓存。实际调用面板操作符，经过真实的虚拟环境创建、安装和复检，状态由不可用变为已就绪。再次修复使用相同解释器，原始环境仍未安装 SDK。
- 插件检查空缓存时报告 SDK 不兼容，首次主动修复创建私有环境。禁用包索引后再次检测与修复均复用已有环境。另以真实虚拟环境模拟安装器的版本目录，清空 PATH 后检测结果为 `installer`，没有执行平台安装器。
- 远程测试限于本机回环地址和临时 Bearer 鉴权。未验证公网、TLS、Windows 或 Linux 实机。个人 Blender 配置未被替换。

## 复验入口

在插件仓库根目录执行以下命令。将 `BLENDER` 设置为 Blender 可执行文件的绝对路径。示例使用临时配置，修复会按需下载依赖。

```bash
work="$(mktemp -d /tmp/blender-mcp-test.XXXXXXXX)"
export PARTME_BLENDER_MCP_CACHE="$work/cache" PARTME_BLENDER_RUNTIME_DIR="$work/session"
export BLENDER_USER_CONFIG="$work/config" BLENDER_USER_SCRIPTS="$work/scripts"
export BLENDER_USER_DATAFILES="$work/data" TMPDIR="$work"
unset PARTME_BLENDER_MCP_PYTHON PARTME_BLENDER_MCP_ENTRYPOINT PARTME_BLENDER_DESCRIPTOR
mkdir -p "$work/session" "$work/config" "$work/scripts" "$work/data"
python3.13 scripts/package_connector.py --managed "$work/companion.zip"
python3.13 -m zipfile -e "$work/companion.zip" "$work/addons"
node scripts/mcp_bootstrap.mjs --bootstrap-status
node scripts/mcp_bootstrap.mjs --repair
PARTME_SMOKE_PLUGIN="$PWD" "$BLENDER" --background --factory-startup --disable-autoexec \
  --python-exit-code 1 --python ../blender-mcp/tests/runtime/remote_transport_smoke.py -- "$work/addons"
"$BLENDER" --background --factory-startup --disable-autoexec --python-exit-code 1 \
  --python ../blender-mcp/tests/runtime/mcp_environment_repair.py -- "$work/addons" "$(command -v python3.13)"
```

移除第一条 Blender 命令前的 `PARTME_SMOKE_PLUGIN` 可验证独立入口。复验后仅清理本次创建的临时目录。

[查看脱敏结果，含配套包摘要、每轮工具清单摘要、图像响应和断连状态](mcp-environment-results.json)
