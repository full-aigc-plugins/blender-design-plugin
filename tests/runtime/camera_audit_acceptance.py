"""创建一个只有第 24 帧侵入广告区的临时工程，用真实 Blender 检查构图。"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def make_shot():
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = 1080, 1920
    scene.render.resolution_percentage = 100
    scene.frame_start, scene.frame_end = 1, 48
    bpy.ops.object.camera_add(location=(0, 0, 10))
    camera = bpy.context.object
    camera.name = "Campaign"
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 16
    scene.camera = camera
    bpy.ops.mesh.primitive_cube_add(size=2)
    obj = bpy.context.object
    obj.name = "Product"
    for frame, x in [(1, -1), (23, -1), (24, 1), (25, -1), (48, -1)]:
        obj.location.x = x
        obj.keyframe_insert(data_path="location", frame=frame)
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])


def verify():
    sys.path.insert(0, str(ROOT))
    from scripts.auto_setup import discover_blender

    blender = discover_blender()
    if not blender:
        raise RuntimeError("Set PARTME_BLENDER_BIN to Blender 5.2 or 5.3")
    with tempfile.TemporaryDirectory() as work:
        scene = Path(work) / "shot.blend"
        subprocess.run([str(blender), "--background", "--factory-startup", "--disable-autoexec",
                        "--python-exit-code", "1", "--python", str(Path(__file__).resolve()),
                        "--", "--make-shot", str(scene)], check=True)
        before = hashlib.sha256(scene.read_bytes()).digest()
        for right, subject, expected in [("0.95", "Product", 0), ("0.65", "Product", 3),
                                         ("0.65", "Missing", 1)]:
            command = [sys.executable, str(ROOT / "scripts/camera_audit.py"), "--blend", str(scene),
                       "--camera", "Campaign", "--objects", subject, "--start", "1", "--end", "48",
                       "--safe", "0.05", "0.1", right, "0.95"]
            result = subprocess.run(command, text=True, capture_output=True, check=False)
            print(result.stdout)
            assert result.returncode == expected, result.stderr
            data = json.loads(result.stdout)
            assert data["ok"] == (expected != 1)
            if expected == 1:
                assert subject in data["error"]
            else:
                assert data["samples"] == 48 and data["method"] == "vertices"
                assert data["pass"] == (expected == 0)
                failures = [(item["frame"], item["issues"]) for item in data["failures"]]
                assert failures == ([(24, ["right"])] if expected == 3 else [])
            assert hashlib.sha256(scene.read_bytes()).digest() == before
        assert os.listdir(work) == [scene.name]
        subprocess.run([sys.executable, "scripts/vendor/skill_vendor.py", "check", "--offline"],
                       cwd=ROOT, check=True)


if __name__ == "__main__":
    if "--make-shot" in sys.argv:
        make_shot()
    else:
        verify()
