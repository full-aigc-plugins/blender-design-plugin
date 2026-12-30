"""插件与 Blender 共享探测，查询不应安装或写缓存。"""
import io
import json
import os
import runpy
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from scripts import auto_setup
from scripts import mcp_bootstrap as boot
from scripts.partme_runtime import locked_artifact

ROOT = Path(__file__).resolve().parents[1]


def run_expression(source):
    """用固定测试输入执行发往 Blender 的完整启动脚本。"""
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "bootstrap.py"
        script.write_text(source, encoding="utf-8")
        runpy.run_path(str(script))


class SharedEnvironmentTests(unittest.TestCase):
    def test_status_does_not_install_or_create_cache(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"PARTME_BLENDER_MCP_CACHE": tmp}), \
                patch.object(boot, "ensure_runtime", side_effect=AssertionError("install")), \
                redirect_stdout(io.StringIO()) as output:
            self.assertEqual(boot.main(["--bootstrap-status"]), 0)
            self.assertIn("state", json.loads(output.getvalue()))
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_reuse_compatible_python_without_install(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"PARTME_BLENDER_MCP_CACHE": tmp}), \
                patch.object(boot, "detect_runtime", return_value={
                    "version":"0.7.0-rc.4","state":"ready","source":"installer","python":sys.executable,
                    "installed":False}), patch.object(boot, "_acquire_lock", side_effect=AssertionError):
            self.assertEqual(boot.ensure_runtime()["python"], sys.executable)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_auto_setup_uses_verified_managed_addon(self):
        addon, lock = locked_artifact(ROOT, "managedAddon")
        self.assertEqual(auto_setup.bundled_addon_zip(ROOT), addon)
        self.assertNotEqual(addon, ROOT / lock["artifacts"]["addon"]["path"])
        # 两种导出入口独立校验，自 rc.3 起都直接采用同一上游发布内容。
        self.assertEqual(addon.read_bytes(), locked_artifact(ROOT, "addon")[0].read_bytes())
        self.assertEqual(lock["artifacts"]["managedAddon"]["source"], lock["artifacts"]["addon"]["url"])
        with zipfile.ZipFile(addon) as package:
            self.assertIn("partme_blender_mcp/mcp_environment.py", package.namelist())
            self.assertIn("partme_blender_mcp/execution_settings.py", package.namelist())

    def test_plugin_launch_delegates_restore_and_overrides_only_explicit_output(self):
        for override in (None, Path("/tmp/override")):
            scene = SimpleNamespace(partme_blender_execution_mode="review_only", partme_blender_output_root="saved")
            bpy = Mock()
            bpy.context.scene = scene
            bpy.ops.partme_blender.start_connector.return_value = {"FINISHED"}
            panel = Mock()
            with patch.dict(sys.modules, {"bpy": bpy, "partme_blender_mcp": SimpleNamespace(panel=panel)}):
                run_expression(auto_setup.autostart_expression(override))
            panel.schedule_auto_start.assert_called_once()
            options = panel.schedule_auto_start.call_args.kwargs
            self.assertEqual(str(options["default_output_root"]), str(auto_setup.DEFAULT_OUTPUT_ROOT))
            options["launcher"]()
            self.assertEqual(scene.partme_blender_execution_mode, "review_only")
            self.assertEqual(scene.partme_blender_output_root, str(override) if override else "saved")
            bpy.ops.partme_blender.start_connector.assert_called_once()

    def test_install_reports_saved_output_without_forcing_an_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "config/partme_blender_mcp_settings.json"
            path.parent.mkdir()
            path.write_text(json.dumps({"output_root": str(root / "saved")}))
            with patch.dict(os.environ, {"PARTME_BLENDER_OUTPUT_ROOT": "", "BLENDER_USER_CONFIG": str(path.parent)}), \
                    patch.object(auto_setup, "discover_blender", return_value=Path("blender")), \
                    patch.object(auto_setup, "blender_running", return_value=False), \
                    patch.object(auto_setup, "resolve_scripts_root", return_value=root / "scripts/addons"), \
                    patch.object(auto_setup, "enable_addon_persistently", return_value=True), \
                    patch.object(auto_setup, "configure_partme_runtime", return_value=True), \
                    patch.object(auto_setup, "launch_connected", return_value=SimpleNamespace(pid=1)) as launch:
                result = auto_setup.run_auto_setup(ROOT)
                self.assertEqual(result["outputRoot"], str(root / "saved"))
                self.assertIsNone(launch.call_args.args[1])
                self.assertFalse((root / "saved").exists())
                path.write_text("{")
                self.assertFalse(auto_setup.run_auto_setup(ROOT)["ok"])
                launch.assert_called_once()
                self.assertEqual(path.read_text(), "{")

    def test_failed_manual_configuration_is_never_silently_removed(self):
        prefs = SimpleNamespace(mcp_python="/manual/unavailable", mcp_entrypoint="/private/entry")
        bpy = Mock()
        bpy.context.preferences.addons.get.return_value.preferences = prefs
        manager = Mock()
        manager.probe_stdio.return_value = {"state": "unavailable"}
        def invoke(argv, **kwargs):
            with patch.dict(sys.modules, {"bpy": bpy, "partme_blender_mcp.remote":
                            SimpleNamespace(manager=lambda: manager)}), redirect_stdout(io.StringIO()) as output, \
                    patch("traceback.print_exc"):
                run_expression(argv[-1])
            return SimpleNamespace(stdout=output.getvalue())
        with patch.object(auto_setup.subprocess, "run", side_effect=invoke):
            self.assertFalse(auto_setup.configure_partme_runtime(Path("blender"), Path("python"), Path("new")))
        manager.probe_stdio.assert_called_once()
        self.assertEqual((prefs.mcp_python, prefs.mcp_entrypoint), ("/manual/unavailable", "/private/entry"))
        bpy.ops.wm.save_userpref.assert_not_called()

    def test_repair_has_explicit_command_and_status(self):
        with patch.object(boot, "ensure_runtime", return_value={"state":"ready"}) as install, \
             patch.object(os, "execv", side_effect=AssertionError), redirect_stdout(io.StringIO()) as output:
            self.assertEqual(boot.main(["--repair"]), 0)
            install.assert_called_once()
            self.assertEqual(json.loads(output.getvalue())["state"], "ready")

    def test_connector_packaging_supports_managed_addon(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "managed.zip"
            result = subprocess.run([sys.executable, str(ROOT / "scripts/package_connector.py"),
                                     "--managed", str(path)], text=True, capture_output=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(path.read_bytes(), locked_artifact(ROOT, "managedAddon")[0].read_bytes())

    def test_plugin_screenshot_bridge_uses_render_deadline(self):
        from scripts.partme_runtime import activate_runtime
        from scripts.plugin_mcp_adapter import build_plugin_adapter
        activate_runtime(ROOT)
        from partme_blender_mcp.harness.mcp_adapter import DescriptorBridge, McpAdapter
        from partme_blender_mcp.harness.transport import Endpoint
        endpoint = Endpoint("tcp", ("127.0.0.1", 1))
        with patch("socket.create_connection") as dial, patch.object(McpAdapter, "_active_bridge",
                return_value=DescriptorBridge(descriptor_path=ROOT / "unused")):
            dial.return_value.recv.return_value = b"{}\n"
            adapter = build_plugin_adapter(McpAdapter)
            adapter._active_bridge().sender(endpoint, "local", {"command": "scene.inspect"})
            dial.assert_called_with(endpoint.address, timeout=5.0)
            adapter._active_bridge().sender(endpoint, "local", {"command": "scene.screenshot"})
            dial.assert_called_with(endpoint.address, timeout=35.0)
            adapter._active_bridge().sender(endpoint, "local", {"command": "session.status"})
            dial.assert_called_with(endpoint.address, timeout=35.0)

    def test_managed_setup_never_overrides_archive_with_unreviewed_release(self):
        with patch.object(auto_setup, "_release_payload", side_effect=AssertionError):
            path, source = auto_setup.resolve_addon_zip(ROOT, managed=True)
        self.assertEqual(path, locked_artifact(ROOT, "managedAddon")[0])
        self.assertIn("managed", source)
