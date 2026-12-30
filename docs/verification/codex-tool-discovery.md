# Codex 默认会话工具发现检查

## 先检查当前会话

在安装或升级市场包后，新开一个 Codex 会话，保持平时使用的插件和模型设置。先试下面的请求。

> 只读检查我当前打开的 Blender 场景。告诉我当前帧、帧范围、对象名称、相机和灯光数量。结合插件提供的构图指南，给两条在右侧留广告文案的取景建议。区分实测值和建议，不修改或保存场景。

核对调用记录中的 `blender_scene_inspect` 和 `blender_skill_guide`。场景值应与 Blender 一致，构图建议应注明来源。再对有活动 UV 层的网格询问顶点数、面数、活动 UV 层名称及越界和退化情况。核对 `blender_mesh_inspect` 和 `blender_uv_inspect` 的实际返回值。模型可能采用其他等效的只读路径。

## 区分服务注册、模型可见性和调用结果

1. **服务注册**。用 Codex app-server 的 `mcpServerStatus/list` 读取当前线程的 `partme_blender` 工具表。使用 MCP 客户端时，按 `tools/list` 的 `nextCursor` 取完所有页。保留原始名称及输入约束。
2. **模型可见性**。在新会话中请模型用 `functions.exec` 仅运行以下清单统计，不执行任何 Blender 工具。服务启动后复查一次，按名称集合与上一步逐项比较，检查重复、缺失和多余项。

   ```js
   const prefix = "mcp__partme_blender__";
   const names = ALL_TOOLS.map(item => item.name)
     .filter(name => name.startsWith(prefix))
     .map(name => name.slice(prefix.length)).sort();
   text(names.join("|"));
   text([names.length, new Set(names).size]);
   ```

3. **实际调用**。执行前面的只读请求，核对工具状态、返回值、场景修订号和对象属性。对写入、外部服务和付费工具只检查契约。任何实际执行仍需满足相应的权限和事务条件。

## 如何判断故障位置

在 Codex 0.180.0 和 Blender Design 0.19.0 的对照试验中，服务注册了 184 个运行时工具和 6 个插件工具。与日常配置相同的会话只列出 55 个，最后一个是 `blender_grease_pencil_create`。其他环境的截断位置可能不同。启用本地审计或缺少专题索引时，应以当前服务的实际目录为准。

该版本的 Codex 会优先解析根 `plugin.json`。市场的 `scripts/host_preview.py` 对 `plugins/codex/blender-design` 单独生成仅含原生插件入口的副本，由 `.codex-plugin/plugin.json` 引用 `.codex-plugin/mcp.json`。标准多宿主包继续提供根清单。使用修复后的市场副本时，默认会话能够按原名发现全部 190 个工具，无需添加第二个 MCP 服务。已安装的旧缓存要在更新市场包并新开会话后才能获得此修复。

如果两个名称集合已经相同，普通活动会话中的只读 UV 或网格查询仍返回 `STALE_SCENE_REVISION` 或 `TRANSACTION_NOT_FOUND`，请检查 Blender 实际加载的加载项是否包含 `fix-read-tool-transactions`。该修复允许已核实的查询使用会话内对象引用。保持原来的审批和写入保护。

如果 `blender_transaction_begin` 返回 `ADDON_RUNTIME_CAPABILITY_MISMATCH`，请检查加载项是否包含 `fix-transaction-capability-discovery`。有事务管理器的会话应同时声明 `transaction.begin`、`transaction.commit` 和 `transaction.rollback`。仅在独立测试场景中验证改名、提交、再次改名和回滚。回滚后名称与修订号都应恢复为第一次提交的状态。
