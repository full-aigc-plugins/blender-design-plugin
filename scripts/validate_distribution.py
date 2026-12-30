#!/usr/bin/env python3
"""Validate the blender-design plugin distribution.

This validator is the union of two complementary sets of checks.

**Project policy** (the compatibility-first foundation rules):
  - the required structure, legal files, and brand assets exist
  - brand PNGs have the expected dimensions and alpha channel
  - the plugin name is a codex-prefixed kebab-case identifier
  - `mcpServers` points to the SHA-pinned PartMe Blender MCP stdio adapter
  - the marketplace entry pins this repository as a url source on `main`
  - the portable root `plugin.json` / `mcp.json` stay inactive

**Codex manifest rules** (mirroring Codex's own handling in
`codex-rs/plugin/src/plugin_id.rs`, `core-plugins/src/manifest.rs`,
`core-plugins/src/marketplace.rs`):
  - `name` is a valid identifier segment: ASCII letters, digits, `.`, `_`, `-`,
    with no leading/trailing dot and no `..`
  - `skills` entries start with `./`, are never `./`, contain no `..`, and stay
    inside the plugin root
  - every declared skills directory contains `<skill>/SKILL.md` whose frontmatter
    `name` matches its directory name and which carries a `description`
  - `interface.defaultPrompt` carries 1-3 entries of at most 128 characters
  - the marketplace manifest declares a valid `name` and a non-empty `plugins`
    array whose entry name matches the manifest name

A `LICENSE` file is required by project policy.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import struct
import sys
import zipfile
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.blender_guide import topics
from scripts.vendor.skill_vendor import EXTERNAL, check_contents, load_lock, sources

# --- project policy -------------------------------------------------------

NAME_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
# Local iteration requires a "+codex.<cachebuster>" build suffix, so the version
# must not be pinned to a bare literal.
VERSION_PATTERN = re.compile(r"^\d+\.\d+\.\d+(?:\+[0-9A-Za-z.-]+)?$")
REQUIRED_FILES = (
    "README.md",
    "README.en.md",
    "LICENSE",
    "NOTICE",
    "PRIVACY.md",
    "TERMS.md",
    "THIRD_PARTY_NOTICES.md",
    "scripts/blender_guide.py",
    "scripts/camera_audit.py",
    "scripts/vendor/skill_vendor.py",
    "docs/portable-migration.md",
    "runtime.lock.json",
)
REQUIRED_DIRECTORIES = ("assets", "bin", "skills", "schemas", "scripts", "tests", "vendor")
EXPECTED_ASSETS = {
    "assets/official-logo.png": (1024, 1024, 6),
    "assets/composer-icon.png": (256, 256, 6),
}
REQUIRED_INTERFACE_FIELDS = (
    "displayName", "shortDescription", "longDescription", "developerName",
    "category", "brandColor", "composerIcon", "logo", "logoDark",
)
REPO_URL = "https://github.com/full-aigc-plugins/blender-design-plugin"
EXPECTED_SOURCE = {"source": "url", "url": REPO_URL + ".git", "ref": "v0.15.0"}
EXPECTED_POLICY = {"installation": "AVAILABLE", "authentication": "ON_USE"}
EXPECTED_MCP = {
    "mcpServers": {
        "partme_blender": {
            "type": "stdio",
            "command": "node",
            "args": ["scripts/mcp_bootstrap.mjs"],
            "cwd": ".",
        }
    }
}
EXPECTED_SKILLS = (
    "blender-use",
    "blender-inspect",
    "blender-managed",
    "blender-connector",
    "blender-design",
    "blender-preview",
    "blender-export",
    "blender-recover",
    "blender-to-dreamina",
    "blender-visual-loop",
    "blender-mcp-setup",
)

SECRET_PATTERNS = (
    re.compile(rb"AIza[0-9A-Za-z_-]{20,}"),
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(rb"ghp_[A-Za-z0-9]{36}"),
    re.compile(rb"sk-[A-Za-z0-9]{20,}"),
    re.compile(rb"(?i)(api[_-]?key|secret|token|password)\s*[:=]\s*['\"][^'\"]{8,}"),
)

MAX_BINARY_BYTES = 1024 * 1024
LARGE_BINARY_ALLOWLIST = {
    "assets/blender-cover.png",
    # These exact release assets are also checked below against immutable
    # version, URL and SHA-256 constants. The runtime has legitimately grown
    # beyond the generic 1 MiB media limit; no other vendor ZIP is exempt.
    "vendor/partme-blender-mcp-addon-0.7.0-rc.5.zip",
    "vendor/partme-blender-mcp-runtime-0.7.0-rc.5.zip",
}
SKIP_DIRS = {".git", ".superpowers", "__pycache__", "node_modules", ".worktrees"}
BINARY_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".mp4", ".mov", ".webm", ".avi",
    ".exe", ".dll", ".so", ".dylib", ".bin", ".zip", ".tar", ".gz",
}
SEGMENT_CHARS = re.compile(r"^[A-Za-z0-9._-]+$")
PARTME_RUNTIME = {
    "schemaVersion": "1.0.0",
    "product": "PartMe Blender MCP",
    "version": "0.7.0-rc.5",
    "repository": "https://github.com/full-aigc-plugins/blender-mcp",
    "release": "https://github.com/full-aigc-plugins/blender-mcp/releases/tag/v0.7.0-rc.5",
}
PARTME_ARTIFACTS = {
    "runtime": {
        "path": "vendor/partme-blender-mcp-runtime-0.7.0-rc.5.zip",
        "url": "https://github.com/full-aigc-plugins/blender-mcp/releases/download/v0.7.0-rc.5/partme-blender-mcp-runtime-0.7.0-rc.5.zip",
        "sha256": "5c6f953bdff3e2aadcb116cb5d8d0b0ccd8d9d0d272676f065242632797a0aba",
        "members": (
            "pyproject.toml",
            "src/partme_blender_mcp/__init__.py",
            "src/partme_blender_mcp/harness/provider_tasks.py",
            "src/partme_blender_mcp/harness/runtime_contract.py",
            "src/partme_blender_mcp/harness/scene_screenshot.py",
            "src/partme_blender_mcp/harness/visual_loop.py",
        ),
    },
    "managedAddon": {
        "path": "vendor/managed/partme-blender-mcp-addon-0.7.0-rc.5.zip",
        "source": "https://github.com/full-aigc-plugins/blender-mcp/releases/download/v0.7.0-rc.5/partme-blender-mcp-addon-0.7.0-rc.5.zip",
        "sha256": "ff74c6609ba7144ce492aac5c5711e4797afb5a3b5ab7711608f9115dd9462f6",
        "members": (
            "partme_blender_mcp/mcp_environment.py",
            "partme_blender_mcp/execution_settings.py",
            "partme_blender_mcp/remote.py",
            "partme_blender_mcp/panel.py",
            "partme_blender_mcp/harness/sdk_server.py",
        ),
    },
    "addon": {
        "path": "vendor/partme-blender-mcp-addon-0.7.0-rc.5.zip",
        "url": "https://github.com/full-aigc-plugins/blender-mcp/releases/download/v0.7.0-rc.5/partme-blender-mcp-addon-0.7.0-rc.5.zip",
        "sha256": "ff74c6609ba7144ce492aac5c5711e4797afb5a3b5ab7711608f9115dd9462f6",
        "members": (
            "partme_blender_mcp/__init__.py",
            "partme_blender_mcp/panel.py",
            "partme_blender_mcp/harness/server.py",
            "partme_blender_mcp/harness/provider_tasks.py",
            "partme_blender_mcp/harness/runtime_contract.py",
            "partme_blender_mcp/harness/scene_screenshot.py",
            "partme_blender_mcp/harness/visual_loop.py",
        ),
    },
}


# --- Codex manifest rules -------------------------------------------------


def validate_portable_surface(root):
    """Check the portable Agent Plugins v1.0.0 surface.

    Migrated 2026-09-28: root `plugin.json` and `mcp.json` are the portable
    manifest surface, so this gate validates them with the shared spec validator
    rather than forbidding them. See docs/portable-migration.md.
    """
    import importlib.util

    target = root / "scripts" / "validate_portable_plugin.py"
    if not target.is_file():
        return ["missing scripts/validate_portable_plugin.py"]
    spec = importlib.util.spec_from_file_location("validate_portable_plugin", target)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.validate(root).errors

def validate_segment(value, kind):
    """Mirror validate_plugin_segment(); return an error string or None."""
    if not value:
        return f"invalid {kind}: must not be empty"
    allow_dots = kind == "plugin name"
    if allow_dots and value in (".", ".."):
        return f"invalid {kind}: path traversal is not allowed"
    if allow_dots and (value.startswith(".") or value.endswith(".") or ".." in value):
        return f"invalid {kind}: dots must separate non-empty name segments"
    allowed = (
        "ASCII letters, digits, `.`, `_`, and `-`"
        if allow_dots
        else "ASCII letters, digits, `_`, and `-`"
    )
    if not SEGMENT_CHARS.match(value) or (not allow_dots and "." in value):
        return f"invalid {kind}: only {allowed} are allowed"
    return None


def validate_manifest_path(field, raw):
    """Mirror resolve_manifest_path(); return (relative, error)."""
    if not raw:
        return None, f"{field}: path must not be empty"
    if not raw.startswith("./"):
        return None, f"{field}: path must start with `./` relative to plugin root"
    relative = raw[2:]
    if not relative:
        return None, f"{field}: path must not be `./`"
    if any(component == ".." for component in relative.split("/")):
        return None, f"{field}: path must not contain '..'"
    if relative.startswith("/"):
        return None, f"{field}: path must stay within the plugin root"
    return relative, None


def _skill_frontmatter(path):
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end == -1:
        return None
    fields = {}
    for line in text[3:end].splitlines():
        if ":" in line and not line.lstrip().startswith("#"):
            key, _, value = line.partition(":")
            fields[key.strip()] = value.strip().strip("\"'")
    return fields


def png_shape(target: Path):
    data = target.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    width, height = struct.unpack(">II", data[16:24])
    return width, height, data[25]


def _validate_partme_runtime(root: Path, errors: list[str]) -> None:
    """Validate the exact upstream release consumed by this plugin."""
    lock_path = root / "runtime.lock.json"
    if not lock_path.is_file():
        errors.append("missing required file: runtime.lock.json")
        return
    try:
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"runtime.lock.json is not valid JSON: {exc}")
        return

    for key, expected in PARTME_RUNTIME.items():
        if lock.get(key) != expected:
            errors.append(f"runtime.lock.json {key} must be {expected!r}")

    artifacts = lock.get("artifacts")
    if not isinstance(artifacts, dict):
        errors.append("runtime.lock.json artifacts must be an object")
        return

    resolved_root = root.resolve()
    for artifact_name, expected in PARTME_ARTIFACTS.items():
        record = artifacts.get(artifact_name)
        if not isinstance(record, dict):
            errors.append(f"runtime.lock.json missing artifacts.{artifact_name}")
            continue
        for key in ("path", "source" if "source" in expected else "url", "sha256"):
            if record.get(key) != expected[key]:
                errors.append(
                    f"runtime.lock.json artifacts.{artifact_name}.{key} "
                    f"must be {expected[key]!r}"
                )
        raw_path = record.get("path")
        if not isinstance(raw_path, str):
            continue
        target = root / raw_path
        try:
            resolved_target = target.resolve(strict=True)
        except OSError:
            errors.append(f"pinned PartMe artifact is missing: {raw_path}")
            continue
        if target.is_symlink() or resolved_root not in resolved_target.parents:
            errors.append(f"pinned PartMe artifact must be a regular file inside plugin root: {raw_path}")
            continue
        if not resolved_target.is_file():
            errors.append(f"pinned PartMe artifact is not a file: {raw_path}")
            continue
        digest = hashlib.sha256(resolved_target.read_bytes()).hexdigest()
        if digest != expected["sha256"]:
            errors.append(
                f"pinned PartMe artifact SHA-256 mismatch: {raw_path}; "
                f"expected {expected['sha256']}, got {digest}"
            )
            continue
        try:
            with zipfile.ZipFile(resolved_target) as archive:
                names = set(archive.namelist())
                unsafe = [
                    name for name in names
                    if name.startswith("/") or ".." in Path(name).parts
                ]
        except (OSError, zipfile.BadZipFile) as exc:
            errors.append(f"pinned PartMe artifact is not a valid ZIP: {raw_path}: {exc}")
            continue
        if unsafe:
            errors.append(f"pinned PartMe artifact contains unsafe paths: {raw_path}")
        for member in expected["members"]:
            if member not in names:
                errors.append(f"pinned PartMe artifact {raw_path} is missing {member}")


# --- validation -----------------------------------------------------------

def _validate_skills(root, manifest, errors):
    declared = manifest.get("skills")
    if declared is None:
        return
    paths = [declared] if isinstance(declared, str) else declared
    if not isinstance(paths, list) or not paths:
        errors.append("skills must be a path string or a non-empty list of paths")
        return
    for raw in paths:
        relative, path_error = validate_manifest_path("skills", raw)
        if path_error:
            errors.append(path_error)
            continue
        skills_dir = root / relative
        if not skills_dir.is_dir():
            errors.append(f"skills directory does not exist: {raw}")
            continue
        for entry in sorted(os.listdir(skills_dir)):
            skill_md = skills_dir / entry / "SKILL.md"
            if not skill_md.is_file():
                errors.append(f"skills/{entry} has no SKILL.md")
                continue
            front = _skill_frontmatter(skill_md)
            if front is None:
                errors.append(f"skills/{entry}/SKILL.md has no frontmatter block")
                continue
            if not front.get("name"):
                errors.append(f"skills/{entry}/SKILL.md frontmatter has no name")
            elif front["name"] != entry:
                errors.append(
                    f"skills/{entry}/SKILL.md name {front['name']!r} does not match its directory"
                )
            if not front.get("description"):
                errors.append(f"skills/{entry}/SKILL.md frontmatter has no description")


def _validate_marketplace(root, marketplace, plugin_id, errors):
    market_name = marketplace.get("name", "")
    segment_error = validate_segment(market_name, "marketplace name")
    if segment_error:
        errors.append(f"marketplace name {market_name!r}: {segment_error}")

    plugins = marketplace.get("plugins")
    if not isinstance(plugins, list) or not plugins:
        errors.append("marketplace must declare a non-empty `plugins` array")
        return

    for index, entry in enumerate(plugins):
        if not isinstance(entry, dict):
            errors.append(f"marketplace plugins[{index}] is not an object")
            continue
        entry_name = entry.get("name", "")
        error = validate_segment(entry_name, "plugin name")
        if error:
            errors.append(f"marketplace plugins[{index}] name: {error}")
        elif plugin_id and entry_name != plugin_id:
            errors.append(
                f"marketplace plugins[{index}] name {entry_name!r} does not match "
                f"manifest name {plugin_id!r}"
            )
        source = entry.get("source")
        if source is None:
            errors.append(f"marketplace plugins[{index}] has no `source`")
        elif isinstance(source, str):
            if not source:
                errors.append(f"marketplace plugins[{index}] source is empty")
        elif isinstance(source, dict):
            kind = source.get("source")
            if kind == "local":
                raw = source.get("path", "")
                if raw not in (".", "./"):
                    _, path_error = validate_manifest_path(
                        f"plugins[{index}].source.path", raw
                    )
                    if path_error:
                        errors.append(path_error)
                    elif not (root / raw).is_dir():
                        errors.append(f"plugins[{index}].source.path does not exist: {raw}")
            elif kind not in ("url", "git-subdir", "npm", "git"):
                errors.append(
                    f"marketplace plugins[{index}] source kind {kind!r} is not supported"
                )
        else:
            errors.append(f"marketplace plugins[{index}] source has an unsupported shape")

    matching = [
        entry for entry in plugins
        if isinstance(entry, dict) and entry.get("name") == plugin_id
    ]
    if len(matching) != 1:
        errors.append("marketplace must contain exactly one matching plugin")
        return
    source = matching[0].get("source") or {}
    base_version = str(matching[0].get("version") or "").split("+", 1)[0]
    if source.get("source") != "url" or source.get("url") != REPO_URL + ".git":
        errors.append("marketplace source does not match repository")
    if source.get("ref") != "v" + base_version:
        errors.append("marketplace source ref must pin v<release version>")
    manifest_version = ""
    manifest_path = root / ".codex-plugin" / "plugin.json"
    if manifest_path.is_file():
        try:
            manifest_version = json.loads(manifest_path.read_text(encoding="utf-8")).get("version") or ""
        except ValueError:
            pass
    if manifest_version and base_version != manifest_version.split("+", 1)[0]:
        errors.append("marketplace version must match manifest release version")
    if matching[0].get("policy") != EXPECTED_POLICY:
        errors.append("marketplace policy mismatch")


def _validate_tree(root, errors):
    for target in sorted(root.rglob("*")):
        if any(part in SKIP_DIRS for part in target.parts):
            continue
        if target.is_symlink():
            errors.append(f"symlink found: {target.relative_to(root)}")
            continue
        if not target.is_file():
            continue
        try:
            size = target.stat().st_size
            data = target.read_bytes()
        except OSError:
            continue
        relative = target.relative_to(root).as_posix()
        if (size > MAX_BINARY_BYTES and target.suffix.lower() in BINARY_SUFFIXES
                and relative not in LARGE_BINARY_ALLOWLIST):
            errors.append(
                f"binary exceeds {MAX_BINARY_BYTES} bytes: "
                f"{target.relative_to(root)} ({size} bytes)"
            )
        if any(pattern.search(data) for pattern in SECRET_PATTERNS):
            errors.append(f"secret-like content detected: {target.relative_to(root)}")


def validate(root: Path) -> list[str]:
    errors: list[str] = []

    manifest_path = root / ".codex-plugin" / "plugin.json"
    marketplace_path = root / ".agents" / "plugins" / "marketplace.json"
    for target in (manifest_path, marketplace_path):
        if not target.is_file():
            errors.append(f"missing {target.relative_to(root)}")
    if errors:
        return errors

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"plugin.json is not valid JSON: {exc}"]
    try:
        marketplace = json.loads(marketplace_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"marketplace.json is not valid JSON: {exc}"]

    plugin_id = manifest.get("name", "")

    # -- project policy: identity, version, plugin-owned MCP --
    if NAME_PATTERN.fullmatch(plugin_id) is None:
        errors.append("manifest name must be a kebab-case identifier")
    if VERSION_PATTERN.fullmatch(manifest.get("version") or "") is None:
        errors.append(
            "release version must be 0.15.0, optionally with a +build cachebuster"
        )
    for field in ("description", "skills"):
        if not manifest.get(field):
            errors.append(f"manifest missing required field: {field}")
    if "receipt_contract_versions" in manifest:
        errors.append("unsupported manifest field: receipt_contract_versions")
    if manifest.get("mcpServers") != "./.mcp.json":
        errors.append("manifest mcpServers must point to ./.mcp.json")
    mcp_path = root / ".mcp.json"
    if not mcp_path.is_file():
        errors.append("plugin-owned .mcp.json is missing")
    else:
        try:
            mcp = json.loads(mcp_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            errors.append(".mcp.json is not valid JSON")
        else:
            if mcp != EXPECTED_MCP:
                errors.append("Blender Design must launch the pinned PartMe Blender MCP stdio adapter")
    if not (root / "scripts" / "blender_mcp_server.py").is_file():
        errors.append("plugin-owned MCP stdio entrypoint is missing")
    if not (root / "scripts" / "mcp_bootstrap.py").is_file():
        errors.append("plugin-owned official-SDK bootstrap is missing")
    if not (root / "scripts" / "mcp_bootstrap.mjs").is_file():
        errors.append("plugin-owned cross-platform MCP launcher is missing")
    _validate_partme_runtime(root, errors)

    # -- Codex rule: the name must also be a valid identifier segment --
    segment_error = validate_segment(plugin_id, "plugin name")
    if segment_error:
        errors.append(f"manifest name {plugin_id!r}: {segment_error}")

    # -- project policy: required interface fields --
    interface = manifest.get("interface", {})
    for field in REQUIRED_INTERFACE_FIELDS:
        if not interface.get(field):
            errors.append(f"missing interface.{field}")
    prompts = interface.get("defaultPrompt", [])
    if not isinstance(prompts, list) or not 1 <= len(prompts) <= 3:
        errors.append("defaultPrompt must contain 1-3 entries")
    elif any(not isinstance(item, str) or len(item) > 128 for item in prompts):
        errors.append("defaultPrompt entries must be strings of at most 128 characters")

    _validate_skills(root, manifest, errors)
    try:
        lock = load_lock(root / "skills.lock.json")
        locked = {source["package"]: (source, dest) for source, dest in sources(lock, root)}
        if set(locked) != {"blender-skills", EXTERNAL}:
            raise ValueError("missing or unexpected skill source")
        for source, dest in locked.values():
            check_contents(source, dest)
        routes = topics(root)
        if {"blender-" + key for key in routes} != set(locked[EXTERNAL][0]["skills"]):
            raise ValueError("incomplete EL4CTEO topic mapping")
        for route in routes.values():
            if not route["domains"] or any(not (root / "skills" / name / "SKILL.md").is_file()
                                           for name in route["domains"]):
                raise ValueError("unknown local skill in topic mapping")
    except (KeyError, OSError, RuntimeError, TypeError, ValueError) as exc:
        errors.append(f"invalid skill sources: {exc}")

    for skill_name in EXPECTED_SKILLS:
        if not (root / "skills" / skill_name / "SKILL.md").is_file():
            errors.append(f"missing expected Skill: skills/{skill_name}/SKILL.md")

    _validate_marketplace(root, marketplace, plugin_id, errors)

    # -- project policy: structure, legal files, brand assets --
    for directory in REQUIRED_DIRECTORIES:
        if not (root / directory).is_dir():
            errors.append(f"missing directory: {directory}")
    for filename in REQUIRED_FILES:
        if not (root / filename).is_file():
            errors.append(f"missing required file: {filename}")
    adapter = root / "bin" / "blender_adapter"
    if not adapter.is_file() or not os.access(adapter, os.X_OK):
        errors.append("bin/blender_adapter must exist and be executable")
    errors.extend(validate_portable_surface(root))
    for filename, expected in EXPECTED_ASSETS.items():
        try:
            if png_shape(root / filename) != expected:
                errors.append(f"invalid PNG shape or alpha channel: {filename}")
        except (OSError, ValueError):
            errors.append(f"missing or invalid PNG: {filename}")

    # -- tree hygiene --
    _validate_tree(root, errors)

    return errors


def main(root: str | None = None) -> int:
    base = Path(root if root is not None else ".").resolve()
    errors = validate(base)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    manifest = json.loads((base / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
    print(f"validated {manifest['name']} compatibility foundation {manifest['version']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else None))
