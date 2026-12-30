#!/usr/bin/env python3
"""Vendor skills from source skill packages into this repository.

The source of truth for skill bodies is the upstream skill package repository
(for example full-aigc-skills/processon-skills). This repository carries a
vendored snapshot plus skills.lock.json so that the main branch is always
complete and installable without network access.

Commands:
  update  Fetch the pinned sources, replace managed skill directories
          wholesale, and refresh the digests in the lockfile.
  check   Verify the in-tree managed skills match the lockfile digests and,
          unless --offline, that each source ref still resolves to the locked
          commit. Exits 1 on any mismatch.

Lockfile schema (version 1):
  {
    "version": 1,
    "sources": [
      {
        "package": "processon-skills",
        "repo": "https://github.com/full-aigc-skills/processon-skills.git",
        "ref": "v1.0.0",
        "sha": "<resolved commit>",
        "skills": ["processon-use", "..."],
        "dest": "skills/",
        "sha256": {"processon-use": "<digest>", "...": "..."}
      }
    ]
  }
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

EXTERNAL = "el4cteo-blender-skills"
EXTERNAL_REPO = "https://github.com/EL4CTEO/blender-skills.git"
EXTERNAL_DEST = "vendor/upstream/el4cteo-blender-skills/skills/"
STABLE = re.compile(r"v(\d+)\.(\d+)\.(\d+)")
SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def fail(message: str) -> None:
    print(f"ERROR: {message}")


def hash_skill_dir(skill_dir: Path) -> str:
    """Deterministic digest over every file in a skill directory."""
    digest = hashlib.sha256()
    paths = list(skill_dir.rglob("*"))
    if skill_dir.is_symlink() or any(p.is_symlink() for p in paths):
        raise RuntimeError(f"linked files are not allowed: {skill_dir}")
    files = sorted(p for p in paths if p.is_file())
    for path in files:
        rel = path.relative_to(skill_dir).as_posix()
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).hexdigest().encode("ascii"))
        digest.update(b"\n")
    return digest.hexdigest()


def resolve_ref(repo: str, ref: str) -> str:
    out = subprocess.run(
        # the explicit peel pattern makes annotated tags also list their
        # refs/tags/<ref>^{} line, whose commit sha is what we lock on
        ["git", "ls-remote", repo, ref, f"{ref}^{{}}"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    if not out:
        raise RuntimeError(f"{repo}: ref '{ref}' not found")
    # annotated tags produce two lines (refs/tags/<ref> and its peeled
    # refs/tags/<ref>^{}); the peeled commit sha wins
    sha = None
    for line in out.splitlines():
        candidate, _, name = line.partition("\t")
        short = name.removeprefix("refs/tags/").removeprefix("refs/heads/")
        if short == f"{ref}^{{}}" or short == ref and sha is None:
            sha = candidate
    if sha is None:
        raise RuntimeError(f"{repo}: could not resolve ref '{ref}'")
    return sha


def fetch_checkout(repo: str, ref: str, workdir: Path) -> Path:
    checkout = workdir / "checkout"
    subprocess.run(["git", "init", "--quiet", str(checkout)], check=True)
    subprocess.run(["git", "-C", str(checkout), "remote", "add", "origin", repo], check=True)
    subprocess.run(
        ["git", "-C", str(checkout), "fetch", "--quiet", "--depth", "1", "origin", ref],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(checkout), "-c", "core.autocrlf=false", "checkout", "--quiet", "--detach", "FETCH_HEAD"],
        check=True,
    )
    head = subprocess.run(
        ["git", "-C", str(checkout), "rev-parse", "HEAD"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    print(f"fetched {repo}@{ref} -> {head}")
    return checkout


def load_lock(path: Path) -> dict:
    lock = json.loads(path.read_text())
    if lock.get("version") != 1:
        raise RuntimeError(f"unsupported lockfile version: {lock.get('version')}")
    return lock


def validate_source(source: dict, root: Path) -> Path:
    for key in ("package", "repo", "ref", "skills", "dest"):
        if not source.get(key):
            raise RuntimeError(f"source {source.get('package', '?')}: missing key '{key}'")
    package = source["package"]
    if not SKILL_NAME_RE.fullmatch(package):
        raise RuntimeError(f"illegal package name: {package}")
    for name in source["skills"]:
        if not SKILL_NAME_RE.fullmatch(name):
            raise RuntimeError(f"{package}: illegal skill name '{name}'")
    if package == EXTERNAL:
        if (source["dest"] != EXTERNAL_DEST or source["repo"] != EXTERNAL_REPO
                or source.get("license", {}).get("spdx") != "MIT"
                or not STABLE.fullmatch(source["ref"])):
            raise RuntimeError("invalid EL4CTEO source, release, license or destination")
    elif source["dest"].rstrip("/") != "skills":
        raise RuntimeError(f"{package}: unexpected destination")
    dest = root / source["dest"]
    if dest.resolve() != dest:
        raise RuntimeError(f"{package}: destination contains a link")
    return dest


def sources(lock: dict, root: Path):
    packages, targets = set(), set()
    for source in lock["sources"]:
        dest = validate_source(source, root)
        package = source["package"]
        if package in packages:
            raise RuntimeError(f"duplicate source: {package}")
        packages.add(package)
        for name in source["skills"]:
            target = dest / name
            if target in targets or target.is_symlink():
                raise RuntimeError(f"conflicting or linked skill: {target}")
            targets.add(target)
        yield source, dest


def source_checkout(source: dict, overrides: dict, workdir: Path) -> tuple[Path, str]:
    package = source["package"]
    if package in overrides:
        checkout = Path(overrides[package]).resolve()
        expected = None
    else:
        expected = resolve_ref(source["repo"], source["ref"])
        checkout = fetch_checkout(source["repo"], source["ref"], workdir / package)
    head = subprocess.run(["git", "-C", str(checkout), "rev-parse", "HEAD"],
                          check=True, capture_output=True, text=True).stdout.strip()
    if expected and head != expected:
        raise RuntimeError(f"{package}: fetched HEAD differs from resolved ref")
    if package == EXTERNAL and package in overrides:
        dirty = subprocess.check_output(["git", "-C", str(checkout), "status", "--porcelain",
                                         "--ignored", "--", "skills", "LICENSE"])
        if dirty:
            raise RuntimeError("local EL4CTEO override contains uncommitted files")
    return checkout, head


def license_digest(path: Path) -> str:
    if path.is_symlink() or not path.is_file() or not path.read_bytes().startswith(b"MIT License"):
        raise RuntimeError(f"missing or unexpected license: {path}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(source: dict, directory: Path) -> dict:
    if directory.is_symlink() or not directory.is_dir():
        raise RuntimeError(f"missing or linked directory: {directory}")
    if source["package"] == EXTERNAL and set(source["skills"]) != {p.name for p in directory.iterdir()}:
        raise RuntimeError("EL4CTEO skill inventory differs from lock, review routing before updating")
    digests = {}
    for name in source["skills"]:
        path = directory / name
        if not (path / "SKILL.md").is_file():
            raise RuntimeError(f"skill {name} is missing from the tree: {directory}")
        digests[name] = hash_skill_dir(path)
    return digests


def check_contents(source: dict, directory: Path):
    if (source["package"] == EXTERNAL
            and license_digest(directory.parent / "LICENSE") != source["license"].get("sha256")):
        raise RuntimeError("EL4CTEO license differs from lock")
    actual = snapshot(source, directory)
    if actual != source.get("sha256"):
        changed = [n for n, digest in actual.items() if digest != source.get("sha256", {}).get(n)]
        raise RuntimeError(f"{source['package']}: content differs from the lockfile digest: {changed}")


def newer_release(current: str, candidate: dict) -> str | None:
    """Only stable GitHub releases can change the reviewed EL4CTEO tag."""
    tag = candidate.get("tag_name", "")
    old, new = STABLE.fullmatch(current), STABLE.fullmatch(tag)
    if (old and new and not (candidate.get("draft") or candidate.get("prerelease"))
            and tuple(map(int, new.groups())) > tuple(map(int, old.groups()))):
        return tag
    return None


def cmd_update(lock_path: Path, overrides: dict, *, candidate: dict | None = None) -> int:
    root = lock_path.parent
    lock = load_lock(lock_path)
    # 在替换任何目录前校验两个来源，先准备好全部变更。
    inputs = list(sources(lock, root))
    with tempfile.TemporaryDirectory(prefix="skill-vendor-") as tmp:
        changes = []
        for source, dest in inputs:
            external = source["package"] == EXTERNAL
            release = newer_release(source["ref"], candidate) if external and candidate else None
            if release:
                source["ref"] = release
                validate_source(source, root)
            checkout, sha = source_checkout(source, overrides, Path(tmp))
            if external:
                if not release and source.get("sha") and source["sha"] != sha:
                    raise RuntimeError("EL4CTEO tag moved, refusing to change the locked commit")
                license_path = checkout / "LICENSE"
                digest = license_digest(license_path)
                if source["license"].get("sha256", digest) != digest:
                    raise RuntimeError("EL4CTEO license changed, manual review required")
                source["license"]["sha256"] = digest
                if (dest.parent / "LICENSE").is_symlink():
                    raise RuntimeError("linked license destination")
                changes.append((license_path, dest.parent / "LICENSE"))
            source["sha"] = sha
            source["sha256"] = snapshot(source, checkout / "skills")
            for name, digest in source["sha256"].items():
                target = dest / name
                if target.is_dir() and hash_skill_dir(target) == digest:
                    continue
                changes.append((checkout / "skills" / name, target))

        for src, target in changes:
            target.parent.mkdir(parents=True, exist_ok=True)
            if src.is_file():
                shutil.copyfile(src, target)
            else:
                if target.exists():
                    shutil.rmtree(target)
                shutil.copytree(src, target)
        for source, dest in inputs:
            check_contents(source, dest)
        lock_path.write_text(json.dumps(lock, indent=2, ensure_ascii=False) + "\n")
    print(f"lockfile updated: {lock_path}")
    return 0


def cmd_check(lock_path: Path, offline: bool, overrides: dict) -> int:
    root = lock_path.parent
    lock = load_lock(lock_path)
    with tempfile.TemporaryDirectory(prefix="skill-vendor-") as tmp:
        for source, dest in sources(lock, root):
            check_contents(source, dest)
            if not offline:
                checkout, sha = source_checkout(source, overrides, Path(tmp))
                if sha != source.get("sha"):
                    raise RuntimeError(f"{source['package']}: {source['ref']} moved to {sha[:12]}")
                check_contents(source, checkout / "skills")
    print("skill vendor check: all managed skills match the lockfile" +
          (" (offline)" if offline else ""))
    return 0


def parse_overrides(pairs: list[str]) -> dict:
    overrides = {}
    for pair in pairs or []:
        package, sep, path = pair.partition("=")
        if not sep:
            raise SystemExit(f"--source-path expects PKG=PATH, got '{pair}'")
        overrides[package] = path
    return overrides


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("update", "check"))
    parser.add_argument("--lock", default="skills.lock.json",
                        help="path to the lockfile (default: skills.lock.json)")
    parser.add_argument("--release-json", type=Path,
                        help="update only: latest GitHub release metadata for EL4CTEO")
    parser.add_argument("--offline", action="store_true",
                        help="check only the in-tree snapshot, skip upstream resolution")
    parser.add_argument("--source-path", action="append", default=[],
                        metavar="PKG=PATH", help="use a local checkout for a source package")
    args = parser.parse_args()
    lock_path = Path(args.lock).resolve()
    if not lock_path.is_file():
        fail(f"lockfile not found: {lock_path}")
        return 1
    overrides = parse_overrides(args.source_path)
    try:
        if args.command == "update":
            candidate = json.loads(args.release_json.read_text()) if args.release_json else None
            return cmd_update(lock_path, overrides, candidate=candidate)
        return cmd_check(lock_path, args.offline, overrides)
    except (RuntimeError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        fail(str(exc))
        return 1


if __name__ == "__main__":
    sys.exit(main())
