# Blender（三维建模）

> Modeling, rigging, materials, animation, rendering and export

**Version**: 0.19.4 · **License**: Apache-2.0 · **Skills**: 38

[简体中文](README.md) · [Install](#installation) · [Quick start](#quick-start) · [Project layout](#project-layout)

## Positioning

Controlled Blender operations with milestone screenshots, transaction rollback, previs and verified multi-format export.

This plugin belongs to the engineering-tools line and is for users who need a real operation on a repository or service with verifiable results.

## At a glance

```text
repository / service / config / request
        │
        ▼
Blender（三维建模） skill (inspect → plan → execute → verify)
        │
        ├── MCP server
        └── pinned CLI / API
        │
        ▼
change + evidence + rollback path
```

## Verified capability counts

The runtime registry records 196 commands in Managed mode (18 at L1) and 201 commands in Connector mode (23 at L1). These are separate mode totals; see [capability-counts.json](docs/verification/capability-counts.json).

## Capabilities and boundaries

| Capability | What it does | Boundary |
|---|---|---|
| Inspect | Read current state and configuration | No edits without authorization |
| Plan | State steps and impact | High-risk actions need explicit confirmation |
| Execute | Operate through MCP or pinned tools | No bypassing permissions or audit |
| Verify | Read back results, logs, and state | Exit code 0 is not goal completion |
| Recover | Keep a rollback path and evidence | No automatic replay when uncertain |

## Architecture and core flow

```text
Host / agent
   │  invokes a skill
   ▼
skills/blender-*  ──►  MCP server / pinned CLI
                              │
                              ▼
                     target system / repository
                              │
                              ▼
                     read back, verify, report
```

Rules:

1. Inspect read-only, then plan, then execute.
2. State the target, scope, credentials, and rollback.
3. Read the real target after execution; do not trust only the exit code.
4. Stop and report when uncertain; never auto-retry side effects.

## Compatibility

| Item | Status |
|---|---|
| Host | Hosts with MCP support |
| Runtime | Follow the plugin manifest and actual environment |
| Platforms | Follow release notes and the target system |

## Installation

```bash
codex plugin marketplace add partme-ai/full-aigc-plugins
codex plugin add blender-design@full-aigc-plugins
```

Restart the host and start read-only. If Codex connects to Blender but cannot find scene, UV or guide tools, [check the package source and the tools visible in a fresh session](docs/verification/codex-tool-discovery.md).

## Quick start

1. Confirm target, environment, permissions, and impact.
2. Inspect current state and record a baseline.
3. Make one bounded change.
4. Read back target state, logs, and key metrics.
5. Keep evidence; recover through the rollback path on failure.

## Automatic MCP environment setup

The plugin reuses compatible Python environments on startup. Install the companion Add-on with `blender_auto_setup`, then open **PartMe MCP → Access** in Blender and leave MCP Python blank. The bundled Add-on and Runtime both use 0.7.0-rc.7. Rollback preserves unused materials, earlier edits and the saved or untitled file identity. Inspect the scene again after `ROLLBACK_FAILED`. If Blender still runs rc.4 or earlier, save your work, upgrade the companion Add-on and restart Blender.

- **Recheck** reports the environment source, Python version and SDK version without installing anything. Valid manual overrides take priority.
- **Repair** first looks for a reusable environment. If dependencies are missing, repair or initial plugin startup can download them into a private virtual environment. It becomes active only after verification. System and Blender Python installations remain untouched. If no supported Python exists, install Python 3.11–3.13 and recheck.
- Local stdio works with remote listeners off. Configure authentication before enabling Streamable HTTP or SSE individually.

The plugin checks the official MCP SDK `>=2.2,<3` and matching Tencent Cloud dependencies. Run `node scripts/mcp_bootstrap.mjs --bootstrap-status` for an offline check or `node scripts/mcp_bootstrap.mjs --repair` to repair. Use `python3 scripts/package_connector.py --managed /tmp/partme-addon.zip` to export the `managedAddon` pinned in `runtime.lock.json`. See [Blender verification](docs/verification/mcp-environment.md).

### Upgrading with saved settings

After a confirmed rollback, reuse temporary `objectId` values from before the transaction within the same session. Saved and untitled projects retain empty Library records from appended assets.

The companion Add-on snapshots generated images at transaction start and reads back every color and alpha channel after rollback. It reports `confirmed` only when the pixels, image edit flags and project state match. After `ROLLBACK_FAILED`, inspect the scene and images again. The original transaction can no longer be committed.

The 0.19.4 companion restores the output and asset directories, execution mode, asset strategy and proxy setting from `partme_blender_mcp_settings.json` in Blender's user configuration directory. The output directory precedence is `outputRoot`, `PARTME_BLENDER_OUTPUT_ROOT`, the saved directory, then `~/partme/blender/design-outputs`. A directory override preserves read-only mode.

Local MCP starts on normal foreground launches. To disable it, open **Preferences → Add-ons → PartMe Blender MCP**. Deleted managed caches are skipped while manual paths are preserved. Background processes and existing files require an explicit connection. See the [upgrade and connection checks](docs/verification/settings-upgrade.md).

## Specialist guides

The 38 public skills include 24 locked skills from our upstream and 14 plugin-owned skills.
A second source, [EL4CTEO/blender-skills](https://github.com/EL4CTEO/blender-skills),
ships 28 read-only specialist guides under `vendor/upstream/`. They use a separate
namespace, including for rigging and simulation. No additional plugin is needed.

For a product shot with text space, `blender-use` can consult `camera-framing`.
For GLB deformation, it can read `export-pipelines` and then `verify-delivery.md`.
The `blender_skill_guide` MCP tool reads a single verified document using `topic`
and optional `reference`, without a Blender session. If the host skips the guide,
ask for the local Blender guidance or use the CLI from the plugin root.

```bash
python3 scripts/blender_guide.py --list
python3 scripts/blender_guide.py --topic camera-framing
python3 scripts/blender_guide.py --topic export-pipelines --reference verify-delivery.md
python3 scripts/camera_audit.py --blend /absolute/shot.blend --camera Campaign \
  --objects Product --start 1 --end 48 --safe 0.05 0.10 0.65 0.95
```

The camera check uses saved meshes and an existing camera in Blender 5.2 or 5.3.
Bounds are normalized left, bottom, right, top. Exit 0 means pass, 3 means a measured
failure. Other errors leave the check unverified. Review occlusion and cuts separately.
Use Connector for unsaved edits. Set `PARTME_BLENDER_BIN` to select a Blender executable.
Local stdio exposes `blender_camera_audit` only with an absolute approved
`PARTME_BLENDER_AUDIT_ROOT`. Supply a relative blend path, mesh names, camera, start,
end, safe rectangle and optionally min_fill. Remote transport has no audit endpoint.

Only the check mode of `camera_frame` is integrated for execution. The 45 shipped
tools do not imply permission to execute arbitrary scripts. Maintain only the plugin's
[topic mapping](config/upstream-skill-routing.json) and adapters. Do not edit the
snapshot. Stable updates go through review with the license, snapshot and lockfile.
Verify offline with `python3 scripts/vendor/skill_vendor.py check --offline`
and run `python3 tests/runtime/camera_audit_acceptance.py` with Blender.

See the [local host and camera checks](docs/verification/el4cteo-skills.md) for the tested inputs, results and limits.

## Configuration

Configure the MCP endpoint, authentication, and target environment per plugin docs. Never commit tokens, passwords, or private keys.

## Extension contract

New skills use the `blender-design-` prefix, declare triggers, permission boundaries, and failure handling, operate through MCP or pinned tools, and read back after every change.

## Retry, idempotency, and recovery

- Inspect the current target state after a failure.
- Do not replay operations with side effects.
- Confirm idempotency and rollback before retrying.
- Keep command, log, and result evidence.

## Data and state

- Read credentials only from secure configuration.
- Record state before and after the change.
- Do not copy production data to uncontrolled directories.

## Security

- Follow least privilege.
- Require explicit confirmation for high-risk actions.
- On a suspected credential leak, rotate before cleaning traces.
- Never bypass audit, permissions, or branch protection.

## Observability and operation

Record command, target, time, result, and key metrics; read back real state before delivery.

## Development and verification

```bash
node --test
python3 -m pytest
```

## Packaging and release

Version matches manifests, marketplace, and tag; after release, reinstall and run one read-only inspection.

## Upgrade and migration

Back up configuration and state; confirm compatibility; reverify connectivity and permissions after migration.

## Troubleshooting

| Symptom | Check |
|---|---|
| Connection fails | Endpoint, network, authentication |
| Permission denied | Role and token scope |
| No effect | Read back target state and logs |
| Uncertain result | Stop retrying and inspect the target |

## Project layout

```text
blender-design-plugin/
├── .zcode-plugin/      # ZCode manifest
├── .codex-plugin/      # Codex manifest
├── skills/             # 38 skills
├── docs/               # architecture and verification
└── assets/             # icons and static assets
```

## Contributing and support

Include plugin version, host, target environment, command, log, and expected result. Do not attach credentials or production data.

## License

Apache-2.0. See [LICENSE](LICENSE).
