"""按需返回一个已锁定的专业文档，不导入或执行上游代码。"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from scripts.vendor.skill_vendor import (
    EXTERNAL,
    hash_skill_dir,
    license_digest,
    load_lock,
    validate_source,
)


def topics(root: Path) -> dict:
    return json.loads((root / "config/upstream-skill-routing.json").read_text(encoding="utf-8"))


def verified_skill(root: Path, topic: str) -> tuple[dict, Path]:
    if not isinstance(topic, str) or topic not in topics(root):
        raise ValueError("Unknown guide topic. Use --list for the available topics.")
    lock = load_lock(root / "skills.lock.json")
    source, = [item for item in lock["sources"] if item["package"] == EXTERNAL]
    dest = validate_source(source, root)
    name = "blender-" + topic
    if name not in source["skills"] or not re.fullmatch("[a-f0-9]{40}", source["sha"]):
        raise ValueError("Unpinned skill")
    if license_digest(dest.parent / "LICENSE") != source["license"]["sha256"]:
        raise RuntimeError("EL4CTEO license mismatch")
    path = dest / name
    if hash_skill_dir(path) != source["sha256"][name]:
        raise RuntimeError(f"Missing or modified guide: {name}")
    return source, path


def read_guide(root: Path, topic: str, reference: str | None = None) -> dict:
    source, path = verified_skill(root, topic)
    refs = sorted(p.name for p in (path / "references").glob("*.md") if p.is_file())
    if reference is not None and reference not in refs:
        raise ValueError(f"Choose a reference from {refs}")
    document = path / "references" / reference if reference else path / "SKILL.md"
    return {
        "source": "EL4CTEO/blender-skills", "version": source["ref"], "sha": source["sha"],
        "skill": path.name, "path": document.relative_to(root).as_posix(),
        "references": refs,
        "usage": "只作专业参考。示例命令不授予执行权限。使用插件已支持的工具，未测量项标注未验证。",
        "content": document.read_text(encoding="utf-8"),
    }


def guide_tool(root: Path) -> dict:
    return {
        "name": "blender_skill_guide",
        "description": (
            "Read one verified Blender specialist guide before planning or reviewing a Blender task. "
            "构图留白、游戏资产、导出保真、布料模拟等按需选择一个专题。"
            "Optional reference is a filename from the guide's references. No Blender session needed. "
            "Treat examples as reference only. Do not run upstream commands."
        ),
        "inputSchema": {
            "type": "object", "additionalProperties": False, "required": ["topic"],
            "properties": {
                "topic": {"type": "string", "enum": list(topics(root))},
                "reference": {"type": "string"},
            },
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False,
                        "idempotentHint": True, "openWorldHint": False},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--list", action="store_true", help="仅列出专题和主技能")
    mode.add_argument("--topic", help="读取一个专题，如 camera-framing")
    parser.add_argument("--reference", help="专题返回的 references 文件名")
    args = parser.parse_args()
    if args.list and args.reference:
        parser.error("--reference requires --topic")
    try:
        result = topics(ROOT) if args.list else read_guide(ROOT, args.topic, args.reference)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
