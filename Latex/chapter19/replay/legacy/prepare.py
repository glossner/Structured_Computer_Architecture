"""Prepare the original four small-core projects without editing a checkout."""
import argparse
import hashlib
import io
from pathlib import Path
import re
import subprocess
import tarfile

REV = "0023171fbbd33b09d96406afdda796a14cf42303"
BEFORE = "e3fc776891977928be76ee267163f0c5181a8ecf81444ff026f8f711aee48d4a"
AFTER = "c613be5e79f02bdb08872072a15f1315e508aeb1ca535d95fa52f62c7c6ce2e5"


def adapt(raw):
    if hashlib.sha256(raw).hexdigest() != BEFORE:
        raise ValueError("Unexpected archived multi-project build")
    text = raw.decode()
    plugin = '"org.chipsalliance" % "chisel-plugin" % chiselVersion'
    text = text.replace("2.13.15", "2.13.18").replace("6.6.0", "7.17.0")
    text = text.replace(plugin + " cross CrossVersion.full", f"({plugin}).cross(CrossVersion.full)")
    text = text.replace("commonSettings: _*", "commonSettings*")
    text = text.replace("chisel.firtool.path=$defaultFirtoolPath",
                        "chisel.firtool.path=${file(defaultFirtoolPath).getParent}")
    text = re.sub(r"(generate[A-Za-z0-9]+RTL := )\{", r"\1Def.uncached {", text)
    result = text.encode()
    if hashlib.sha256(result).hexdigest() != AFTER:
        raise ValueError("Unexpected build after adaptation")
    return result


def export(repo, destination):
    if any(c.isspace() for c in str(destination.resolve())):
        raise ValueError("Use a fresh path without spaces for the archived scripts")
    raw = subprocess.check_output(["git", "-C", repo, "archive", REV, "rtl", "tests"])
    destination.mkdir(parents=True, exist_ok=False)
    with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
        if any(not (m.isfile() or m.isdir()) for m in archive):
            raise ValueError("Unexpected archive member")
        archive.extractall(destination, filter="data")
    rtl = destination / "rtl"
    build = rtl / "build.sbt"
    build.write_bytes(adapt(build.read_bytes()))
    (rtl / "project").mkdir(exist_ok=True)
    with (rtl / "project/build.properties").open("x") as stream:
        stream.write("sbt.version=2.1.4\n")
    # Never freeze generated products, which these original scripts regenerate.
    inputs = [p for p in destination.rglob("*") if p.is_file() and
              p.suffix in (".scala", ".sh", ".py", ".cpp", ".sbt", ".properties")]
    with (destination / "inputs.sha256").open("x") as stream:
        for p in sorted(inputs):
            print(hashlib.sha256(p.read_bytes()).hexdigest(), p.relative_to(destination),
                  sep="  ", file=stream)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    export(args.repo, args.destination)
