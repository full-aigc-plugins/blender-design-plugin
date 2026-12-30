# Third-Party Notices

Blender and other product names identify interoperability targets. Their trademarks and
software remain the property of their respective owners.

This repository does not redistribute Blender, ffmpeg, a vendor uploader, or another product's
private runtime. Users install Blender separately from its official distribution.

This plugin redistributes the open-source **PartMe Blender MCP 0.7.0-rc.3** runtime and Blender Add-on
from <https://github.com/full-aigc-plugins/blender-mcp> as unmodified, SHA-256-pinned release artifacts.
They remain governed by the license and notices included in those archives. The pinned version,
release URLs, file paths, and checksums are recorded in `runtime.lock.json`.

The `managedAddon` entry uses a byte-identical copy of the released Add-on for
automatic setup and managed export. Both entry points pin the same upstream
release URL and SHA-256 digest. No local patch is applied.

## EL4CTEO/blender-skills

The 28 specialist guides, references, and associated scripts under
[`vendor/upstream/el4cteo-blender-skills/skills/`](vendor/upstream/el4cteo-blender-skills/skills/)
are a byte-identical snapshot of [EL4CTEO/blender-skills](https://github.com/EL4CTEO/blender-skills).
Copyright (c) 2026 EL4CTEO. The [original MIT License](vendor/upstream/el4cteo-blender-skills/LICENSE)
is included. See the `el4cteo-blender-skills` entry in [skills.lock.json](skills.lock.json) for
the exact release, commit, license digest and per-skill digests. The plugin maintains the
routing and guarded integration separately.

## full-aigc-skills/blender-skills

This plugin vendors skills from **full-aigc-skills/blender-skills v1.2.0**, pinned to commit
`fe78ce4a2463d5b6ef31475c849481b77bd1f8a6` in `skills.lock.json`. That package includes adapted
workflow documentation derived from `modengsir/blender-video-workflows`, reviewed at commit
`8dbcdc4`, under the following MIT License:

MIT License

Copyright (c) 2026 Blender Video Workflows contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
