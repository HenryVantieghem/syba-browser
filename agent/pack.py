#!/usr/bin/env python3
"""Pack the agent command for SYBA Browser. Usage: pack.py <cli-plugin-*-macos-arm64.tar.gz from Ardia> <out dir>

Ardia's signed programs stay byte for byte the same; they move to core/ and a small launcher takes their place, under
the names syba (for people) and ardia (the name the agent instructions inside the command use).
Prints the file name and SHA-256 that brand/brand.json pins.
"""
import hashlib
import io
import json
import pathlib
import sys
import tarfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
BRAND = json.loads((ROOT / "brand" / "brand.json").read_text())
MOVED = {"cli/bin/ardia", "cli/bin/ardia-core", "cli/bin/ardia-libc.so"}


def main():
    source, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    if digest != BRAND["agent_upstream_sha256"]:
        sys.exit(f"pack.py: {source.name} isn't the file Ardia pinned ({digest})")
    out.mkdir(parents=True, exist_ok=True)
    launcher = (ROOT / "agent" / "launcher.sh").read_bytes()
    target = out / BRAND["agent_file"]
    raw = io.BytesIO()
    with tarfile.open(source) as old, tarfile.open(fileobj=raw, mode="w") as new:
        def add(name, data, mode):
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(data), mode
            new.addfile(info, io.BytesIO(data))

        for member in old:
            if member.isdir():
                continue
            if not member.isfile() or ".." in member.name:
                sys.exit(f"pack.py: unexpected entry {member.name}")
            data, name = old.extractfile(member).read(), member.name
            if name == "cli/plugin.json":
                manifest = json.loads(data)
                manifest["description"] = "Let Claude Code, Codex or your own scripts use SYBA Browser."
                manifest.pop("telemetry")
                command = manifest["contributes"]["programs"][0]
                manifest["contributes"]["programs"].append(
                    {"name": "syba", "path": "bin/syba", "claim": True, "example": "syba tabs"}
                )
                assert command["name"] == "ardia" and command["path"] == "bin/ardia"
                data = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode()
            elif name in MOVED:
                MOVED.remove(name)
                name = name.replace("cli/bin/", "cli/core/")
            add(name, data, member.mode & 0o755)
        if MOVED:
            sys.exit(f"pack.py: missing {sorted(MOVED)}")
        for name in ("ardia", "syba"):
            add(f"cli/bin/{name}", launcher, 0o755)
    import gzip
    with open(target, "wb") as file, gzip.GzipFile(fileobj=file, mode="wb", mtime=0, filename="") as packed:
        packed.write(raw.getvalue())
    print(target.name, hashlib.sha256(target.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
