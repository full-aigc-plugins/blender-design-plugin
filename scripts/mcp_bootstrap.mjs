#!/usr/bin/env node
/** Launch the Python MCP bootstrap with a portable interpreter lookup.
 *
 * Codex, ZCode, and Kimi all run plugin MCP commands through Node-capable
 * hosts, while the name of a system Python executable differs by platform.
 * This launcher keeps that platform decision out of the plugin manifests and
 * forwards stdio byte-for-byte to the official-SDK Python runtime.
 */

import { spawn, spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import path from "node:path";
import os from "node:os";
import { readFileSync } from "node:fs";

const pluginRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const bootstrap = path.join(pluginRoot, "scripts", "mcp_bootstrap.py");
const requested = process.env.PARTME_BLENDER_MCP_PYTHON;

// 桌面宿主的 PATH 可能没有 Python。这里只负责找到启动解释器，依赖校验由共用模块完成。
function desktopInterpreters() {
  const home = os.homedir();
  const windows = process.platform === "win32";
  const mac = process.platform === "darwin";
  const local = process.env.LOCALAPPDATA || path.join(home, "AppData", "Local");
  const cacheHome = process.env.XDG_CACHE_HOME || path.join(home, ".cache");
  const data = windows ? local : path.join(home, mac ? "Library/Application Support" : ".local/share");
  const cache = process.env.PARTME_BLENDER_MCP_CACHE ||
    (windows ? path.join(local, "PartMe/BlenderDesign") : mac ?
      path.join(home, "Library/Caches/PartMe/BlenderDesign") : path.join(cacheHome, "partme/blender-design"));
  const version = JSON.parse(readFileSync(path.join(pluginRoot, "runtime.lock.json"), "utf8")).version;
  if (!/^[0-9]+[.][0-9]+[.][0-9]+([-\.][a-z0-9]+)*$/.test(version)) throw Error("Invalid runtime version");
  const root = path.join(cache, "runtime", version);
  const binary = windows ? "Scripts/python.exe" : "bin/python";
  const paths = [path.join(root, "venv", binary)];
  try {
    const { directory } = JSON.parse(readFileSync(path.join(root, "sdk.json"), "utf8"));
    if (typeof directory === "string" && /^sdk-[a-z0-9_]+$/.test(directory)) {
      paths.push(path.join(root, directory, binary));
    }
  } catch { /* 未创建专用环境时继续查找安装器和系统 Python。 */ }
  paths.push(path.join(data, "PartMe/BlenderMCP", version, "venv", binary));
  for (const v of ["3.13", "3.12", "3.11"]) {
    if (windows) {
      const folder = "Python" + v.replace(".", "");
      paths.push(path.join(local, "Programs/Python", folder, "python.exe"),
        path.join(process.env.ProgramFiles || "C:/Program Files", folder, "python.exe"));
    } else {
      const dirs = mac ? ["/opt/homebrew/bin", "/usr/local/bin",
        "/Library/Frameworks/Python.framework/Versions/" + v + "/bin"] :
        ["/usr/local/bin", "/usr/bin", path.join(home, ".local/bin")];
      paths.push(...dirs.map((dir) => path.join(dir, "python" + v)));
    }
  }
  return paths.map((command) => ({command, args: []}));
}

const candidates = [
  ...(requested ? [{ command: requested, args: [] }] : []),
  ...desktopInterpreters(),
  { command: "python3.13", args: [] },
  { command: "python3.12", args: [] },
  { command: "python3.11", args: [] },
  { command: "python3", args: [] },
  { command: "python", args: [] },
  { command: "py", args: ["-3.13"] },
  { command: "py", args: ["-3.12"] },
  { command: "py", args: ["-3.11"] },
];

function supportsRuntime(candidate) {
  const probe = spawnSync(
    candidate.command,
    [...candidate.args, "-I", "-B", "-c", "import sys;print(f'{sys.version_info.major}.{sys.version_info.minor}')"],
    { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"], windowsHide: true, timeout: 8000 },
  );
  if (probe.error || probe.status !== 0) return false;
  const match = /^(\d+)\.(\d+)$/.exec(probe.stdout.trim());
  if (!match) return false;
  const version = [Number(match[1]), Number(match[2])];
  return version[0] === 3 && version[1] >= 11 && version[1] < 14;
}

const python = candidates.find(supportsRuntime);
if (!python && process.argv[2] === "--bootstrap-status") {
  process.stdout.write(JSON.stringify({state: "unavailable", code: "missing_python",
    message: "请安装 Python 3.11 至 3.13 后重新检测", installed: false}) + "\n");
  process.exit(0);
}
if (!python) {
  process.stderr.write(
    "PartMe Blender MCP requires Python 3.11, 3.12, or 3.13. " +
    "Set PARTME_BLENDER_MCP_PYTHON to a compatible interpreter.\n",
  );
  process.exit(1);
}

const child = spawn(
  python.command,
  [...python.args, "-B", bootstrap, ...process.argv.slice(2)],
  { cwd: pluginRoot, env: process.env, stdio: "inherit", windowsHide: true },
);

for (const signal of ["SIGINT", "SIGTERM"]) {
  process.on(signal, () => {
    if (!child.killed) child.kill(signal);
  });
}

child.on("error", (error) => {
  process.stderr.write(`PartMe Blender MCP launcher failed: ${error.message}\n`);
  process.exitCode = 1;
});

child.on("exit", (code, signal) => {
  if (signal) {
    process.stderr.write(`PartMe Blender MCP stopped by ${signal}.\n`);
    process.exitCode = 1;
    return;
  }
  process.exitCode = code ?? 1;
});
