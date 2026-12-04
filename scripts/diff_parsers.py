#!/usr/bin/python

"""Compare the TSQX output of an older tsqx revision against this checkout.

Usage: diff_parsers.py [--old-rev origin/main] [--ext .tsqx,.asy,.tex] PATH...

TSQX lines are taken from .tsqx files and from the TSQX source block that
tsqx appends to generated Asymptote. Each distinct line is run through both
parsers; lines whose output differs (ignoring whitespace) are reported, most
frequent first.
"""

import argparse
import collections
import json
import os
import subprocess
import sys
import tarfile
import tempfile
from io import BytesIO
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BANNER = "| TSQX: by Evan Chen and CJ Quines |"
BANNER_END = "+----------------------------------+"

RUNNER = """
import json, sys
from tsqx.parser import Parser
results = []
for line in json.load(sys.stdin):
    try:
        out = []
        for s in Parser().parse(line):
            op = s["op"] if isinstance(s, dict) else s
            out.append(op.emit())
            out.append(op.post_emit() or "")
        results.append("\\n".join(o for o in out if o))
    except Exception as e:
        results.append(f"ERROR {type(e).__name__}: {e}")
json.dump(results, sys.stdout)
"""


def tsqx_lines(path: Path) -> list[str]:
    try:
        text = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return []
    if path.suffix == ".tsqx":
        return text.splitlines()
    lines = []
    for block in text.split(BANNER)[1:]:
        source = block.split(BANNER_END, 1)[-1].split("*/", 1)[0]
        lines.extend(source.splitlines())
    return lines


def iter_files(paths: list[str], exts: set[str]):
    for p in map(Path, paths):
        if p.is_dir():
            for root, dirs, files in os.walk(p):
                dirs[:] = [d for d in dirs if not d.startswith(".")]
                for f in files:
                    if Path(f).suffix in exts:
                        yield Path(root) / f
        else:
            yield p


def run(package_root: Path, lines: list[str]) -> list[str]:
    proc = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            f"import sys; sys.path.insert(0, {str(package_root)!r})\n" + RUNNER,
        ],
        input=json.dumps(lines),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def export_rev(rev: str, dest: Path) -> None:
    archive = subprocess.run(
        ["git", "-C", str(REPO), "archive", rev, "tsqx"],
        capture_output=True,
        check=True,
    ).stdout
    with tarfile.open(fileobj=BytesIO(archive)) as tar:
        tar.extractall(dest, filter="data")


def normalize(output: str) -> str:
    return "".join(output.split())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="+", metavar="PATH")
    ap.add_argument("--old-rev", default="origin/main")
    ap.add_argument("--ext", default=".tsqx,.asy,.tex")
    args = ap.parse_args()

    counts: collections.Counter[str] = collections.Counter()
    for path in iter_files(args.paths, set(args.ext.split(","))):
        counts.update(line.strip() for line in tsqx_lines(path) if line.strip())
    lines = sorted(counts, key=lambda line: -counts[line])

    with tempfile.TemporaryDirectory() as tmp:
        export_rev(args.old_rev, Path(tmp))
        old = run(Path(tmp), lines)
    new = run(REPO, lines)

    changed = 0
    for line, a, b in zip(lines, old, new):
        if normalize(a) == normalize(b):
            continue
        changed += 1
        print(f"[{counts[line]}x] {line}")
        print("  old: " + a.replace("\n", "\n       "))
        print("  new: " + b.replace("\n", "\n       "))
    print(
        f"{changed} of {len(lines)} distinct lines "
        f"({sum(counts.values())} total) differ",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
