"""真实锁文件、按需读取与 MCP 工具边界。"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.partme_runtime import activate_runtime
from scripts.plugin_mcp_adapter import build_plugin_adapter

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts/blender_guide.py"
LOCK = json.loads((ROOT / "skills.lock.json").read_text())["sources"][1]
SNAPSHOT = ROOT / LOCK["dest"]


class GuideTest(unittest.TestCase):
    def test_topic_inventory_and_routing(self):
        result = subprocess.run([sys.executable, str(CLI), "--list"], cwd=ROOT.parent,
                                text=True, capture_output=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        topics = json.loads(result.stdout)
        self.assertEqual({"blender-" + topic for topic in topics}, set(LOCK["skills"]))
        for route in topics.values():
            self.assertTrue(route["when"])
            for owner in route["domains"]:
                self.assertTrue((ROOT / "skills" / owner / "SKILL.md").is_file(), owner)
        self.assertIn("blender-cinematography", topics["camera-framing"]["domains"])
        self.assertIn("blender-character-rigging", topics["character-rigging"]["domains"])

    def test_every_skill_and_reference_returns_unchanged_text(self):
        from scripts.blender_guide import read_guide
        for name in LOCK["skills"]:
            skill = SNAPSHOT / name
            for file in [skill / "SKILL.md", *(skill / "references").glob("*.md")]:
                ref = None if file.name == "SKILL.md" else file.name
                result = read_guide(ROOT, name[8:], ref)
                self.assertEqual(result["content"], file.read_text())
                self.assertEqual(result["sha"], LOCK["sha"])
                self.assertEqual(result["skill"], name)
                self.assertEqual(result["path"], file.relative_to(ROOT).as_posix())

    def test_load_only_selected_subject(self):
        from scripts.blender_guide import read_guide
        from scripts.vendor.skill_vendor import hash_skill_dir
        with patch("scripts.blender_guide.hash_skill_dir", wraps=hash_skill_dir) as check:
            result = read_guide(ROOT, "camera-framing")
        check.assert_called_once_with(SNAPSHOT / "blender-camera-framing")
        self.assertIn("tightest_frames", result["content"])

    def test_mcp_discovery_and_read_without_session(self):
        activate_runtime(ROOT)
        from partme_blender_mcp.harness.mcp_adapter import McpAdapter
        adapter = build_plugin_adapter(McpAdapter, plugin_root=ROOT)
        catalog = []
        page = adapter.list_tools()
        while True:
            catalog.extend(page["tools"])
            if "nextCursor" not in page:
                break
            page = adapter.list_tools(cursor=page["nextCursor"])
        tool, = [item for item in catalog if item["name"] == "blender_skill_guide"]
        self.assertTrue(tool["annotations"]["readOnlyHint"])
        with patch.object(adapter, "_active_bridge", side_effect=AssertionError):
            result = adapter.call_tool(tool["name"], {"topic": "export-pipelines",
                                                       "reference": "verify-delivery.md"})
            self.assertFalse(result["isError"])
            self.assertIn("track-vertices", result["structuredContent"]["content"])
            for invalid in ({}, {"topic": "../core"}, {"topic": []},
                            {"topic": "core", "reference": "../SKILL.md"},
                            {"topic": "core", "reference": "run_in_blender.py"},
                            {"topic": "core", "execute": True}):
                self.assertTrue(adapter.call_tool(tool["name"], invalid)["isError"])

    def test_refuse_tampered_missing_or_linked_content(self):
        from scripts.blender_guide import read_guide
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            for f in ("skills.lock.json", "config/upstream-skill-routing.json"):
                (root / f).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(ROOT / f, root / f)
            dest = root / LOCK["dest"]
            shutil.copytree(SNAPSHOT / "blender-core", dest / "blender-core")
            shutil.copy(SNAPSHOT.parent / "LICENSE", dest.parent / "LICENSE")
            with self.assertRaises((OSError, RuntimeError, ValueError)):
                read_guide(root, "simulation")
            file = dest / "blender-core/SKILL.md"
            file.write_text("not the reviewed text")
            with self.assertRaises(RuntimeError):
                read_guide(root, "core")
            if sys.platform != "win32":
                file.unlink()
                file.symlink_to(SNAPSHOT / "blender-core/SKILL.md")
                with self.assertRaises(RuntimeError):
                    read_guide(root, "core")
