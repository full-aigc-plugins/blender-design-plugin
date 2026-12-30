# EL4CTEO 第二技能来源验收

本次在 macOS arm64 的本地 Blender Design 0.17.0 工作副本上验证。上游为 [EL4CTEO/blender-skills v2.1.3](https://github.com/EL4CTEO/blender-skills/tree/d26a1324ab74b5e1b952b1f7d5e776231d3aae8e)。[调用记录摘要](el4cteo-host-trace.json) 由真实宿主事件和 Blender 输出提取，保留输入、文档摘要、判定和工程哈希。未收录完整会话和机器配置。

## 可用性与真实触发

| 验收范围 | 观测结果 |
| --- | --- |
| 上游一致性 | 双来源在线复核通过。第二来源的 155 个技能目录内文件和 MIT 许可逐文件比对一致。原有 24 个锁定技能与 14 个插件自有入口依然可见。 |
| 干净副本的 MCP stdio | 通过 Node 启动器列出专题，分别调用 `blender_skill_guide`，核对 28 份正文和 19 份参考文档的原始字节。3 个越界或脚本请求被拒绝。默认未开放工程检查。 |
| Codex CLI 0.180.0 逐帧验收 | 自然语言给出工程、对象、帧范围、留白要求。宿主读了本地 `blender-quality-validation`，再查 `camera-framing` 并调用 `blender_camera_audit`。正确定位第 24 帧右侧越界。 |
| Claude Code 2.1.312 逐帧验收 | 本地插件模式发现 38 个技能。收到像素和百分比混合的留白要求后读取同一专题，先测 1 至 48 帧，再复查 18 至 30 帧。两次都定位到第 24 帧。附带的连接状态和场景查看请求被测试权限拒绝。 |
| Codex 的 GLB 动画保真咨询 | 提示按本地专业指南核对，未指定技能名。先读 `export-pipelines`，再读 `verify-delivery.md`。回答区分逐帧双向最近点比较和唯一配对后的顶点追踪，指出 `positions.worst_frame` 等字段。未启动 Blender 或实测 GLB。 |
| Codex 的无关算术题 | 返回 120，没有工具调用。 |

Codex 用隔离项目的 38 个技能和显式注册的插件 MCP，测试时仅暴露专业资料、连接状态和构图检查。Claude Code 使用本地 `--plugin-dir` 和独立 stdio 配置。两者都使用真实聊天 CLI，无需全局安装。测试目录已明确授权。两条构图提示均未指定技能名或工具名。返回的专题内容摘要已与上游对应文件核对。

普通方法咨询有时会被宿主直接回答。需要稳定查阅时，可明确说“按本地 Blender 专业指南核对”，或直接指定专题。以上未逐项测试 28 类自然语言触发，也未验证市场安装、其他宿主、Windows 或 Blender 5.3。早期 Codex 在命令沙箱直接启动 Blender 时初始化失败，最终实测走限定目录的本地 stdio 适配器。

## 真实 Blender 复验

使用 Blender 5.2.1 LTS、1080×1920 正交相机和有关键帧的立方体。测试工程用于验证网格投影边界，不包含商品外观和广告文字。构图例中的安全区采用左、下、右、上四个归一化坐标。右侧预留 35% 对应右界 0.65，即 702 像素。第 24 帧主体延伸到 0.722222，约 780 像素，侵入约 78 像素。两份宿主输入的 SHA-256 在检查前后一致。

| 输入变化 | 实际输出 |
| --- | --- |
| 右界为 0.95 | 48 帧全部通过，退出码 0 |
| 右界为 0.65 | 检查成功，1 帧右侧越界，退出码 3 |
| 对象改为 Missing | 明确返回对象不存在，退出码 1 |

可从插件根目录执行以下检查。最后一条会新建临时测试工程并校验前后哈希。需要 Blender 5.2 或 5.3，可用 `PARTME_BLENDER_BIN` 指定可执行文件。

```bash
python3.13 scripts/validate_distribution.py .
python3.13 scripts/vendor/skill_vendor.py check --offline
python3.13 -m unittest discover -s tests -p 'test_blender_guide.py'
python3.13 tests/runtime/camera_audit_acceptance.py
```

复验聊天时，先在新建的临时目录生成测试工程。将本地 stdio 的 `PARTME_BLENDER_AUDIT_ROOT` 设为该目录绝对路径，重启该服务，在该目录发出[调用记录](el4cteo-host-trace.json)中的提示。检查工具返回值和顺序，单看最终回复无法证明实际加载。

```bash
shot_dir="$(mktemp -d)"
blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
  --python tests/runtime/camera_audit_acceptance.py -- --make-shot "$shot_dir/shot.blend"
printf '%s\n' "$shot_dir"
```

## 回归与更新

- Python 3.13 的 pytest 运行通过 652 项、跳过 1 项 Windows 命名管道测试。unittest 运行同一测试集，结果一致。Node 9 项通过。
- 同步流程核对两份上游的实际锁定提交。用临时来源测试较新稳定标签、重复同步、标签漂移、许可变化及目录异常。用模拟的 GitHub CLI 验证有标签、无标签、已有 PR 三条分支。未发起远程 PR，未运行 GitHub Actions。
- 两个技能工作流通过 actionlint。Blender 矩阵中原有 macOS 找不到可执行文件时的诊断命令仍有 SC2012 提示，基线复现。本地已执行新增的相机检查。
