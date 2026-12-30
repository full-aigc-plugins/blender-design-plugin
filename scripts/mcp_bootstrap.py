#!/usr/bin/env python3
"""Provision and launch the pinned official-SDK PartMe Blender MCP runtime.

Reuse a compatible SDK or create a private versioned environment on first use.
Only the verified archive supplies the runtime. --bootstrap-status is read-only.
All diagnostics go to stderr because stdout belongs exclusively to MCP stdio.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
import zipimport
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(PLUGIN_ROOT))

from scripts.partme_runtime import RuntimeIntegrationError, locked_artifact

SUPPORTED_MIN = (3, 11)
SUPPORTED_MAX = (3, 14)
LOCK_TIMEOUT_SECONDS = 180


class BootstrapError(RuntimeError):
    """The isolated official-SDK runtime could not be prepared."""


def _load_lock(plugin_root: Path) -> tuple[dict, Path, str]:
    lock_path = plugin_root / "runtime.lock.json"
    try:
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        artifact = lock["artifacts"]["runtime"]
        relative = Path(artifact["path"])
        expected = artifact["sha256"]
    except (OSError, KeyError, TypeError, json.JSONDecodeError) as error:
        raise BootstrapError("runtime.lock.json is missing or invalid") from error
    if relative.is_absolute() or ".." in relative.parts:
        raise BootstrapError("runtime archive path escapes the plugin")
    candidate = plugin_root / relative
    if candidate.is_symlink():
        raise BootstrapError("pinned runtime archive is missing or unsafe")
    archive = candidate.resolve()
    if not archive.is_relative_to(plugin_root) or not archive.is_file():
        raise BootstrapError("pinned runtime archive is missing or unsafe")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if digest != expected:
        raise BootstrapError("pinned runtime archive failed SHA-256 verification")
    return lock, archive, digest


def _environment(plugin_root=PLUGIN_ROOT):
    """从已校验的配套 Add-on 读取同一份标准库模块，不导入 bpy。"""
    path, _ = locked_artifact(Path(plugin_root), "managedAddon")
    loader = zipimport.zipimporter(str(path / "partme_blender_mcp"))
    spec = loader.find_spec("mcp_environment")
    if spec is None:
        raise BootstrapError("managed Add-on has no environment detector")
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def _cache_root(version: str) -> Path:
    return _environment().cache_root(version)


def _python_version(command: list[str]) -> tuple[int, int] | None:
    try:
        result = subprocess.run(
            [*command, "-c", "import sys;print(f'{sys.version_info[0]}.{sys.version_info[1]}')"],
            capture_output=True, text=True, timeout=15, check=False,
        )
        parts = result.stdout.strip().split(".")
        version = (int(parts[0]), int(parts[1]))
        return version if result.returncode == 0 and SUPPORTED_MIN <= version < SUPPORTED_MAX else None
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


def _compatible_python() -> list[str]:
    commands: list[list[str]] = []
    explicit = os.environ.get("PARTME_BLENDER_MCP_PYTHON")
    if explicit:
        commands.append([explicit])
    commands.append([sys.executable])
    for name in ("python3.13", "python3.12", "python3.11"):
        resolved = shutil.which(name)
        if resolved:
            commands.append([resolved])
    if os.name == "nt" and shutil.which("py"):
        commands.extend([["py", "-3.13"], ["py", "-3.12"], ["py", "-3.11"]])
    seen = set()
    for command in commands:
        key = tuple(command)
        if key not in seen and _python_version(command) is not None:
            return command
        seen.add(key)
    raise BootstrapError("PartMe Blender MCP requires Python 3.11, 3.12, or 3.13")


def detect_runtime(plugin_root: Path = PLUGIN_ROOT) -> dict:
    """检测依赖和锁定的运行时代码，不触发安装。"""
    plugin_root = Path(plugin_root).resolve()
    lock, archive, _ = _load_lock(plugin_root)
    version = lock["version"]
    env = _environment(plugin_root)
    result = env.discover(version, archive / "src", plugin=True, current=sys.executable)
    return {**result, "version": version, "installed": False, "cache": str(env.cache_root(version)),
            "message": env.MESSAGES[result["code"]]}


def _acquire_lock(path: Path):
    deadline = time.monotonic() + LOCK_TIMEOUT_SECONDS
    while True:
        try:
            descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.write(descriptor, str(os.getpid()).encode("ascii"))
            return descriptor
        except FileExistsError:
            try:
                owner = int(path.read_text(encoding="ascii").strip())
                os.kill(owner, 0)
            except ProcessLookupError:
                try:
                    path.unlink()
                except FileNotFoundError:
                    pass
                continue
            except (OSError, ValueError):
                # An unreadable/partial lock can still belong to a live writer;
                # only reclaim it after the normal lock timeout has elapsed.
                try:
                    stale = time.time() - path.stat().st_mtime >= LOCK_TIMEOUT_SECONDS
                except FileNotFoundError:
                    continue
                if stale:
                    try:
                        path.unlink()
                    except FileNotFoundError:
                        pass
                    continue
            if time.monotonic() >= deadline:
                raise BootstrapError("timed out waiting for another MCP runtime installation")
            time.sleep(0.25)


def ensure_runtime(plugin_root: Path = PLUGIN_ROOT) -> dict:
    plugin_root = Path(plugin_root).resolve()
    status = detect_runtime(plugin_root)
    if status["state"] == "ready":
        return status
    lock, archive, digest = _load_lock(plugin_root)
    version = lock["version"]
    env = _environment(plugin_root)
    root = env.cache_root(version)
    root.mkdir(parents=True, exist_ok=True)
    lock_path = root / "install.lock"
    descriptor = _acquire_lock(lock_path)
    try:
        status = detect_runtime(plugin_root)
        if status["state"] == "ready":
            return status
        command = _compatible_python()
        print(f"PartMe Blender MCP: preparing isolated SDK runtime {version}...", file=sys.stderr, flush=True)
        env.install_sdk(version, command=command, archive=archive, digest=digest)
        status = detect_runtime(plugin_root)
        if status["state"] != "ready":
            raise BootstrapError("installed runtime failed final check: " + status["message"])
        return {**status, "installed": True}
    except (OSError, subprocess.SubprocessError, RuntimeError) as error:
        raise BootstrapError("failed to prepare private MCP runtime: " + str(error)) from error
    finally:
        os.close(descriptor)
        lock_path.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        if argv in (["--bootstrap-status"], ["--repair"]):
            runtime = detect_runtime() if argv == ["--bootstrap-status"] else ensure_runtime()
            print(json.dumps(runtime, sort_keys=True))
            return 0
        runtime = ensure_runtime()
        server = PLUGIN_ROOT / "scripts/blender_mcp_server.py"
        os.execv(runtime["python"], [runtime["python"], str(server), *argv])
    except (BootstrapError, RuntimeIntegrationError, ImportError, OSError) as error:
        print(f"PartMe Blender MCP bootstrap failed: {error}", file=sys.stderr, flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
