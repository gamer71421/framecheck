#!/usr/bin/env python3
"""Check that a numbered render sequence survived a handoff."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

MAX_FRAMES = 100_000

def inventory(folder, spec):
    if not isinstance(spec, dict):
        raise ValueError("invalid sequence settings")
    start, end, step, digits = (spec.get(k) for k in ("start", "end", "step", "digits"))
    prefix, extension = spec.get("prefix"), spec.get("extension")
    if (any(type(x) is not int for x in (start, end, step, digits))
        or not (0 <= start <= end <= 999_999_999 and 1 <= digits <= 9 and step >= 1)
        or (end - start) // step >= MAX_FRAMES
        or not isinstance(prefix, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{0,128}", prefix)
        or not isinstance(extension, str) or not re.fullmatch(r"[A-Za-z0-9]{1,12}", extension)):
        raise ValueError("invalid frame range or filename settings")
    if not folder.is_dir():
        raise ValueError("frame folder does not exist")
    for frame in range(start, end + 1, step):
        name = f"{prefix}{frame:0{digits}d}.{extension}"
        yield name, folder / name

def fingerprint(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing or not a regular file")
    sha = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(chunk)
            size += len(chunk)
    if not size:
        raise ValueError("empty file")
    return {"bytes": size, "sha256": sha.hexdigest()}

def inspect(folder, spec, expected=None):
    paths = dict(inventory(folder, spec))
    if expected is not None and (
        not isinstance(expected, dict) or set(expected) != set(paths)
        or any(not isinstance(v, dict) or set(v) != {"bytes", "sha256"}
               or type(v["bytes"]) is not int or v["bytes"] <= 0
               or not isinstance(v["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", v["sha256"])
               for v in expected.values())
    ):
        raise ValueError("manifest entries do not match the sequence or have invalid fingerprints")
    found, errors = {}, []
    for name, path in paths.items():
        try:
            found[name] = fingerprint(path)
            if expected is not None and found[name] != expected[name]:
                errors.append(f"{name}: changed since capture")
        except (OSError, ValueError) as exc:
            errors.append(f"{name}: {exc}")
    return found, errors

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    capture = commands.add_parser("capture", help="write a manifest on stdout; only on success")
    capture.add_argument("folder", type=Path)
    for name in ("start", "end"):
        capture.add_argument(f"--{name}", type=int, required=True)
    capture.add_argument("--step", type=int, default=1)
    capture.add_argument("--digits", type=int, default=4)
    capture.add_argument("--prefix", default="")
    capture.add_argument("--extension", default="png")
    verify = commands.add_parser("verify", help="check a copied folder against a manifest")
    verify.add_argument("folder", type=Path)
    verify.add_argument("manifest", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "capture":
            spec = {k: getattr(args, k) for k in ("start", "end", "step", "digits", "prefix", "extension")}
            found, errors = inspect(args.folder, spec)
        else:
            manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
            if (not isinstance(manifest, dict) or type(manifest.get("version")) is not int
                or manifest["version"] != 1 or "sequence" not in manifest or manifest.get("frames") is None):
                raise ValueError("invalid or unsupported manifest")
            spec = manifest["sequence"]
            found, errors = inspect(args.folder, spec, manifest["frames"])
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if errors:
        for error in errors[:30]:
            print(error, file=sys.stderr)
        print(f"FAIL: {len(errors)} frame problem(s)", file=sys.stderr)
        return 1
    if args.command == "capture":
        print(json.dumps({"version": 1, "sequence": spec, "frames": found}, indent=2, sort_keys=True))
    else:
        print(f"PASS: {len(found)} frame(s) match")
    return 0

if __name__ == "__main__":
    sys.exit(main())

