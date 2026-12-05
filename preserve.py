#!/usr/bin/env python3
"""Create a deterministic SHA-256 inventory for the current Git repository."""
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(os.environ.get("GITHUB_WORKSPACE", ".")).resolve()
REPOSITORY = os.environ.get("GITHUB_REPOSITORY", "unknown/unknown")
OUT = ROOT / "preservation"
MANIFEST = OUT / "manifest.json"
PROOF = OUT / "manifest.json.ots"
GENERATED = {
    "preservation/manifest.json",
    "preservation/manifest.json.ots",
    "preservation/manifest.sha256",
}

def hash_file(path: Path):
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
            size += len(chunk)
    return h.hexdigest(), size

entries = []
for base, dirs, files in os.walk(ROOT, followlinks=False):
    dirs[:] = sorted(d for d in dirs if d != ".git")
    for filename in sorted(files):
        path = Path(base) / filename
        rel = path.relative_to(ROOT).as_posix()
        if rel in GENERATED:
            continue
        if path.is_symlink():
            raw = os.readlink(path).encode("utf-8", "surrogateescape")
            digest = hashlib.sha256(raw).hexdigest()
            size = len(raw)
            kind = "symlink"
        else:
            digest, size = hash_file(path)
            kind = "file"
        stable = hashlib.sha256(
            (REPOSITORY + "\0" + rel + "\0" + digest).encode("utf-8")
        ).hexdigest()
        entries.append({
            "preservation_id": "WRF-" + stable[:24].upper(),
            "path": rel,
            "type": kind,
            "size_bytes": size,
            "sha256": digest,
        })

entries.sort(key=lambda item: item["path"])
document = {
    "schema": "the-witness-remains-preservation-manifest/v1",
    "repository": REPOSITORY,
    "algorithm": "SHA-256",
    "file_count": len(entries),
    "total_bytes": sum(item["size_bytes"] for item in entries),
    "files": entries,
}
payload = (json.dumps(document, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
OUT.mkdir(parents=True, exist_ok=True)
old = MANIFEST.read_bytes() if MANIFEST.exists() else None
if old != payload:
    MANIFEST.write_bytes(payload)
    if PROOF.exists():
        PROOF.unlink()
    print(f"Manifest changed: {len(entries)} files")
else:
    print(f"Manifest unchanged: {len(entries)} files")

digest = hashlib.sha256(payload).hexdigest()
(OUT / "manifest.sha256").write_text(digest + "  manifest.json\n", encoding="utf-8")
print(f"SHA-256 of manifest: {digest}")
