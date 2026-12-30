"""对指定的已保存工程做逐帧安全区检查。禁止创建、保存或切换摄像机。"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.auto_setup import discover_blender
from scripts.blender_guide import ROOT, verified_skill

CAMERA_TOOL = {
    "name": "blender_camera_audit",
    "description": (
        "Read-only Blender shot audit for a saved file within the configured project directory. "
        "先查 blender_skill_guide 的 camera-framing 专题，再逐帧测量网格的安全区。"
        "The blend path must be relative to the approved directory. No live scene or writes."
    ),
    "inputSchema": {
        "type": "object", "additionalProperties": False,
        "required": ["blend", "objects", "camera", "start", "end", "safe"],
        "properties": {
            "blend": {"type": "string"},
            "objects": {"type": "array", "minItems": 1, "items": {"type": "string"}},
            "camera": {"type": "string"},
            "start": {"type": "integer", "minimum": 0},
            "end": {"type": "integer", "minimum": 0},
            "safe": {"type": "array", "minItems": 4, "maxItems": 4,
                     "items": {"type": "number", "minimum": 0, "maximum": 1},
                     "description": "normalized left, bottom, right, top"},
            "min_fill": {"type": "number", "minimum": 0, "maximum": 1},
        },
    },
    "annotations": {"readOnlyHint": True, "destructiveHint": False,
                    "idempotentHint": True, "openWorldHint": False},
}


def approved_root(value: str | None) -> Path | None:
    if value and Path(value).is_absolute():
        root = Path(value).resolve()
        if root != root.parent and root.is_dir():
            return root
    return None


def audit_request(root: Path, fields: dict) -> dict:
    """只允许服务启动方批准的工程子路径，调用者不能自行设置目录。"""
    schema = CAMERA_TOOL["inputSchema"]
    if (not isinstance(fields, dict) or set(fields) - set(schema["properties"])
            or not set(schema["required"]) <= fields.keys()):
        raise ValueError("invalid camera audit arguments")
    if (not isinstance(fields["blend"], str) or not isinstance(fields["camera"], str)
            or not isinstance(fields["objects"], list) or not fields["objects"]
            or not all(isinstance(name, str) for name in fields["objects"])
            or not all(type(fields[key]) is int for key in ("start", "end"))
            or not isinstance(fields["safe"], list) or len(fields["safe"]) != 4
            or not all(type(n) in (float, int) for n in [*fields["safe"], fields.get("min_fill", 0)])):
        raise ValueError("invalid camera audit types")
    relative = Path(fields["blend"])
    if relative.anchor or ".." in relative.parts:
        raise ValueError("expected a file relative to the approved directory")
    target = root / relative
    if target.resolve() != target or not target.is_relative_to(root):
        raise ValueError("linked or out-of-scope input")
    return audit(argparse.Namespace(**{"min_fill": None, **fields, "blend": target}))


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--blend", type=Path, required=True)
    cli.add_argument("--objects", nargs="+", required=True, help="要逐帧检查的网格对象名称")
    cli.add_argument("--camera", required=True)
    cli.add_argument("--start", type=int, required=True)
    cli.add_argument("--end", type=int, required=True)
    cli.add_argument("--safe", type=float, nargs=4, required=True, metavar=("L", "B", "R", "T"))
    cli.add_argument("--min-fill", type=float)
    return cli


def audit(args: argparse.Namespace) -> dict:
    scene = args.blend.resolve(strict=True)
    if not scene.is_file() or scene.suffix.lower() != ".blend":
        raise ValueError("expected a saved .blend file")
    left, bottom, right, top = args.safe
    if not (0 <= left < right <= 1 and 0 <= bottom < top <= 1):
        raise ValueError("invalid safe rectangle")
    if args.min_fill is not None and not 0 <= args.min_fill <= 1:
        raise ValueError("invalid minimum fill")
    if not 0 <= args.start <= args.end <= 1048574:
        raise ValueError("invalid frame range")
    if any(not name.strip() or name.startswith("-") for name in [*args.objects, args.camera]):
        raise ValueError("expected explicit subject and camera names")

    source, folder = verified_skill(ROOT, "camera-framing")
    binary = discover_blender()
    if not binary:
        raise RuntimeError("Blender not found")
    info = subprocess.run([str(binary), "--version"], text=True, capture_output=True,
                          timeout=15, check=True)
    version = re.search(r"^Blender (5\.[23]\.\d+)\b", info.stdout, re.MULTILINE)
    if not version:
        raise RuntimeError("camera-framing requires Blender 5.2 or 5.3")
    # 仅执行已锁定的检查脚本，明确指定网格与相机，绝不透传附加参数。
    cmd = [str(binary), "--background", "--factory-startup", "--disable-autoexec",
           "--python-exit-code", "1", str(scene),
           "--python-expr", "import sys; sys.dont_write_bytecode = True",
           "--python", str(folder / "scripts/camera_frame.py"), "--",
           "--objects", *args.objects, "--camera", args.camera, "--vertices",
           "--frames", f"{args.start}-{args.end}", "--safe", *map(str, args.safe)]
    if args.min_fill is not None:
        cmd.extend(["--min-fill", str(args.min_fill)])
    with tempfile.TemporaryDirectory(prefix="blender-camera-audit-") as work:
        run = subprocess.run(cmd, text=True, capture_output=True, encoding="utf-8",
                             errors="replace", timeout=180, cwd=work, check=False)
    records = [json.loads(line[8:]) for line in run.stdout.splitlines() if line.startswith("@@JSON@@")]
    if len(records) != 1 or not isinstance(records[0], dict):
        raise RuntimeError(f"Blender exited {run.returncode} without a unique check result")
    result = records[0]
    if run.returncode or result.get("ok") is not True:
        raise RuntimeError(result.get("error", "camera_frame failed"))
    if (result.get("created") is not False or "saved" in result or type(result.get("pass")) is not bool
            or result.get("samples") != args.end - args.start + 1 or result.get("camera") != args.camera
            or result.get("subjects") != list(dict.fromkeys(args.objects))):
        raise RuntimeError("unexpected output or incomplete frame coverage")
    return {**result, "blender": version.group(1), "source": source["ref"],
            "frames": [args.start, args.end]}


def main() -> int:
    try:
        result = audit(parser().parse_args())
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        print(json.dumps({"ok": False, "error": str(error)}, ensure_ascii=False))
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["pass"] else 3


if __name__ == "__main__":
    sys.exit(main())
