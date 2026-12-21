#!/usr/bin/env python3
"""Verify the Chapter 19 copy without network access or a Git submodule."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, help="also verify against a local KryptoNyte clone with the pinned tag")
    args = parser.parse_args()
    lock = json.loads((ROOT / "kryptonyte-rv32i.lock.json").read_text(encoding="utf-8"))
    commit = lock["commit"]
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        parser.error("the lock must name a full Git commit SHA")
    if args.upstream:
        def git(*query):
            return subprocess.check_output(["git", "-C", str(args.upstream), *query])
        actual = git("rev-parse", "--verify", f"refs/tags/{lock['tag']}^{{commit}}").decode().strip()
        if actual != commit:
            parser.error(f"upstream tag resolves to {actual}, not {commit}")

    failures = []
    for name, expected in sorted(lock["sha256"].items()):
        path = PurePosixPath(name)
        if path.is_absolute() or ".." in path.parts:
            parser.error(f"invalid snapshot path: {name}")
        file = ROOT / name
        if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest() != expected:
            failures.append(f"snapshot mismatch: {name}")
        if args.upstream and hashlib.sha256(git("show", f"{commit}:{lock['directory']}/{name}")).hexdigest() != expected:
            failures.append(f"release mismatch: {name}")
    if failures:
        print("\n".join(failures), file=sys.stderr)
        return 1
    print(f"KryptoNyte {lock['tag']} ({commit}): {len(lock['sha256'])} files verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
