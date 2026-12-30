"""真实前台升级回归。使用临时配置，不需要退出正在编辑的 Blender。

运行 python3 tests/runtime/settings_upgrade.py。可用 PARTME_BLENDER_BIN 选择 Blender。
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import auto_setup


def verify_in_blender():
    """仅由此脚本启动的临时 Blender 进程调用。"""
    import bpy
    from partme_blender_mcp import panel, runtime

    root = Path(os.environ["PARTME_UPGRADE_TEST"]).resolve()
    if Path(bpy.utils.user_resource("CONFIG")).resolve() != root / "config":
        raise RuntimeError("Blender 未使用隔离配置")
    bpy.context.preferences.use_preferences_save = False
    bpy.context.preferences.view.show_splash = False
    config = root / "config/partme_blender_mcp_settings.json"
    stage = os.environ["PARTME_UPGRADE_STAGE"]
    expected = json.loads(config.read_text(encoding="utf-8"))
    original_time = config.stat().st_mtime_ns
    prefs = bpy.context.preferences.addons["partme_blender_mcp"].preferences

    def check():
        if bpy.app.timers.is_registered(panel._auto_start_tick):
            return 0.2
        try:
            assert runtime.is_running(), panel._startup_error
            assert prefs.http_port == 29356 and not prefs.remote_auto_start_http and not prefs.remote_auto_start_sse
            handle = runtime.current()
            assert all(getattr(bpy.context.scene, "partme_blender_" + k) == v for k, v in expected.items())
            assert config.stat().st_mtime_ns == original_time
            descriptor = json.loads(handle.descriptor_path.read_text(encoding="utf-8"))
            assert descriptor["outputRoot"] == str(Path(expected["output_root"]).resolve())
            assert descriptor["assetRoots"] == [str(Path(expected["asset_root"]).resolve())]
            assert handle.session.execution_policy.mode.value == expected["execution_mode"]
            if stage == "upgrade":
                assert bpy.ops.partme_blender.start_connector() == {"FINISHED"}
                assert runtime.current() is handle
                updated = {"output_root": str(root / "new-output"), "asset_root": str(root / "new-assets"),
                           "execution_mode": "interactive", "asset_strategy": "disabled"}
                assert bpy.ops.partme_blender.execution_settings(**updated) == {"FINISHED"}
                assert json.loads(config.read_text(encoding="utf-8")) == {**updated, "allow_proxies": True}
                assert handle.session.execution_policy.mode.value == "interactive"
            assert bpy.ops.partme_blender.revoke_connector() == {"FINISHED"} and not runtime.is_running()
            print("SETTINGS_OK=" + stage + " " + bpy.app.version_string, flush=True)
        finally:
            bpy.ops.wm.quit_blender()
        return None

    bpy.app.timers.register(check, first_interval=3.0)


def main():
    blender = auto_setup.discover_blender()
    if not blender:
        raise RuntimeError("找不到 Blender")
    # macOS 的 Unix 套接字有路径长度限制，使用 mkdtemp 创建权限为 0700 的短目录。
    short_root = "/tmp" if sys.platform == "darwin" else None
    with tempfile.TemporaryDirectory(prefix="partme-settings-", dir=short_root) as temp:
        root = Path(temp).resolve()
        for folder in ("config", "scripts/addons", "data", "extensions", "home", "tmp"):
            (root / folder).mkdir(parents=True)
        env = {
            "PARTME_UPGRADE_TEST": str(root), "BLENDER_USER_CONFIG": str(root / "config"),
            "BLENDER_USER_SCRIPTS": str(root / "scripts"), "BLENDER_USER_DATAFILES": str(root / "data"),
            "BLENDER_USER_EXTENSIONS": str(root / "extensions"), "HOME": str(root / "home"),
            "PARTME_BLENDER_RUNTIME_DIR": str(root / "runtime"), "TMPDIR": str(root / "tmp"),
            "PARTME_BLENDER_MCP_CACHE": str(root / "cache"), "PARTME_BLENDER_REMOTE_TOKEN": "",
        }
        with patch.dict(os.environ, env):
            addons = auto_setup.scripts_root_via_cli(blender)
            if not addons or addons.resolve() != root / "scripts":
                raise RuntimeError("Blender 未使用隔离脚本目录")
            # 从最后一个公开版本取升级输入，避免用同版重装冒充升级。
            old = root / "partme-blender-mcp-addon-0.7.0-rc.4.zip"
            original = os.environ.get("PARTME_PREVIOUS_ADDON")
            data = Path(original).read_bytes() if original else subprocess.check_output(
                ["git", "show", f"v0.19.1:vendor/{old.name}"], cwd=ROOT)
            if hashlib.sha256(data).hexdigest() != "cd3693fe0387a6be13b734ad3f6c3b5e77904d7413a46610587c819194d985c3":
                raise RuntimeError("升级基线与 v0.19.1 不一致")
            old.write_bytes(data)
            auto_setup.install_addon(addons / "addons", old)
            seed = (
                "import bpy, pathlib\n"
                f"assert pathlib.Path(bpy.utils.user_resource('CONFIG')).resolve() == pathlib.Path({str(root / 'config')!r})\n"
                "bpy.ops.preferences.addon_enable(module='partme_blender_mcp')\n"
                "bpy.context.preferences.addons['partme_blender_mcp'].preferences.http_port = 29356\n"
                "bpy.ops.wm.save_userpref()\n"
            )
            subprocess.run([str(blender), "--background", "--disable-autoexec", "--python-exit-code", "1",
                            "--python-expr", seed], check=True, timeout=90, cwd=root)
            data = {"output_root": str(root / "作品"), "asset_root": str(root / "素材"),
                    "execution_mode": "review_only", "asset_strategy": "search_only", "allow_proxies": True}
            config = root / "config/partme_blender_mcp_settings.json"
            config.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            managed, _ = auto_setup.resolve_addon_zip(ROOT, managed=True)
            auto_setup.install_addon(addons / "addons", managed)
            if not auto_setup.enable_addon_persistently(blender):
                raise RuntimeError("升级启用失败")
            for stage in ("upgrade", "restart"):
                args = [str(blender), "--no-window-focus", "--disable-autoexec", "--python-exit-code", "1"]
                if stage == "restart":
                    args += ["--python-expr", auto_setup.autostart_expression(None)]
                result = subprocess.run([*args, "--python", str(Path(__file__).resolve())], timeout=90, cwd=root,
                                        env={**os.environ, "PARTME_UPGRADE_STAGE": stage},
                                        capture_output=True, text=True, check=True)
                if "SETTINGS_OK=" + stage not in result.stdout:
                    raise RuntimeError(f"升级验证失败 {stage} {result.stderr[-500:]}")
                print(next(line for line in result.stdout.splitlines() if line.startswith("SETTINGS_OK=")))


if __name__ == "__main__":
    if "bpy" in sys.modules:
        verify_in_blender()
    else:
        main()
