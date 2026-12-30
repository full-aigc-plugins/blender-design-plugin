"""离线相机构图检查只允许已审核的参数。"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import camera_audit

ROOT = Path(__file__).resolve().parents[1]


class CameraAuditTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.scene = Path(temp.name, "a shot.blend")
        self.scene.write_bytes(b"test")
        self.args = ["--blend", str(self.scene), "--objects", "Hero", "--camera", "Lens",
                     "--start", "1", "--end", "48", "--safe", "0.05", "0.1", "0.65", "0.95"]

    def test_reject_write_flags_before_blender(self):
        for option in ("--save", "--create", "--activate", "--python", "--script", "--tool"):
            process = subprocess.run([sys.executable, camera_audit.__file__, *self.args, option, "x"],
                                     text=True, capture_output=True, check=False)
            self.assertEqual(process.returncode, 2)
            self.assertIn("unrecognized arguments", process.stderr)

    @patch("scripts.camera_audit.discover_blender", return_value=Path("/fake/blender"))
    @patch("scripts.camera_audit.subprocess.run")
    def test_closed_command_returns_measured_failure(self, run, _):
        data = {"ok": True, "pass": False, "created": False, "failed_count": 3, "samples": 48,
                "subjects": ["Hero"], "camera": "Lens"}
        run.side_effect = [subprocess.CompletedProcess([], 0, "Blender 5.2.1 LTS"),
                           subprocess.CompletedProcess([], 0, "log\n@@JSON@@" + json.dumps(data))]
        result = camera_audit.audit(camera_audit.parser().parse_args(self.args))
        args = run.call_args.args[0]
        self.assertLess(args.index("--disable-autoexec"), args.index(str(self.scene.resolve())))
        self.assertIn("--factory-startup", args)
        self.assertIn("--vertices", args)
        self.assertIn("1-48", args)
        self.assertFalse(set(args) & {"--save", "--create", "--activate"})
        self.assertFalse(result["pass"])
        self.assertEqual(result["failed_count"], 3)

    @patch("scripts.camera_audit.discover_blender", return_value=Path("/fake/blender"))
    @patch("scripts.camera_audit.subprocess.run")
    def test_version_and_no_result_fail_closed(self, run, _):
        args = camera_audit.parser().parse_args(self.args)
        run.return_value = subprocess.CompletedProcess([], 0, "Blender 4.5.1")
        with self.assertRaisesRegex(RuntimeError, "5.2"):
            camera_audit.audit(args)
        self.assertEqual(run.call_count, 1)
        run.side_effect = [subprocess.CompletedProcess([], 0, "Blender 5.2.1 LTS"),
                           subprocess.CompletedProcess([], 0, "finished")]
        with self.assertRaises(RuntimeError):
            camera_audit.audit(args)

    @patch("scripts.camera_audit.subprocess.run")
    def test_invalid_selection_fails_without_execution(self, run):
        for extra in (["--start", "51"], ["--safe", "0", "0", "nan", "1"],
                      ["--min-fill", "2"], ["--blend", "/missing/file.blend"]):
            with self.assertRaises((OSError, ValueError)):
                camera_audit.audit(camera_audit.parser().parse_args(self.args + extra))
        run.assert_not_called()

    def test_mcp_requires_local_scope_and_rejects_file_escape(self):
        from scripts.partme_runtime import activate_runtime
        from scripts.plugin_mcp_adapter import build_plugin_adapter
        activate_runtime(ROOT)
        from partme_blender_mcp.harness.mcp_adapter import McpAdapter
        tool = "blender_camera_audit"
        payload = {"blend": self.scene.name, "objects": ["Hero"], "camera": "Lens", "start": 1, "end": 48,
                   "safe": [0.05, 0.1, 0.65, 0.95]}
        def names(adapter):
            cursor = None
            while True:
                page = adapter.list_tools(cursor=cursor)
                yield from (item["name"] for item in page["tools"])
                cursor = page.get("nextCursor")
                if not cursor:
                    break
        disabled = build_plugin_adapter(McpAdapter)
        self.assertNotIn(tool, list(names(disabled)))
        self.assertTrue(disabled.call_tool(tool, payload)["isError"])
        root = self.scene.parent.resolve()
        adapter = build_plugin_adapter(McpAdapter, audit_root=root)
        self.assertIn(tool, list(names(adapter)))
        with patch("scripts.camera_audit.audit", return_value={"ok": True, "pass": False}) as check:
            for bad in ({"blend": "../other.blend"}, {"blend": "/other.blend"}, {"save": "x"},
                        {"start": True}, {"safe": "1234"}, {"objects": "any"}, {"camera": None}):
                self.assertTrue(adapter.call_tool(tool, {**payload, **bad})["isError"])
            if sys.platform != "win32":
                (root / "link.blend").symlink_to(self.scene)
                self.assertTrue(adapter.call_tool(tool, {**payload, "blend": "link.blend"})["isError"])
            check.assert_not_called()
            result = adapter.call_tool(tool, payload)
            self.assertFalse(result["isError"])
            self.assertFalse(result["structuredContent"]["pass"])
            self.assertEqual(check.call_args.args[0].blend, root / self.scene.name)
