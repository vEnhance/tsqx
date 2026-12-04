"""Migrate Asymptote and TSQX source off the old TSQX preamble helpers.

Usage: migrate_v2.py [--write] [--roundtrip] [--ext .asy,.tsqx,.tex] PATH...
"""

import argparse
import difflib
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from tsqx.functions import expand_special
from tsqx.parser import Parser

HELPERS = ("foot", "CP", "CR", "IP", "OP")
PREFILTER = re.compile(r"\bfoot\b|\b(?:CP|CR|IP|OP|Line)\(")
CALL = re.compile(r"(?<![\w.])(" + "|".join(HELPERS) + r")\(")
DEFINITION_ARG = re.compile(r"(?:pair|path|real|point|pen|picture)\s")
ATOM = r"[\w.']+"
EXPR_START = re.compile(r"(?:^|[=(,])\s*$")
EXPR_END = re.compile(r"^\s*(?:$|[;),+-])")
NEG_PLUS_TWO = re.compile(r"-\s*(" + ATOM + r")\s*\+\s*2\s*\*\s*$")
TWO = re.compile(r"2\s*\*\s*$")
MINUS_ATOM = re.compile(r"^\s*-\s*(" + ATOM + r")(?=\s*(?:$|[;),+-]))")
TSQX_IDIOM = re.compile(
    r"^(?P<lhs>[^=]*=\s*)-\s*(?P<X>" + ATOM + r")\s*\+\s*2\s*\*\s*foot(?P<rest>.*)$"
)
BANNER = "| TSQX: by Evan Chen and CJ Quines |"
BANNER_END = "+----------------------------------+"


class Unhandled(Exception):
    pass


def matching_paren(s: str, open_idx: int) -> int:
    depth = 0
    for i in range(open_idx, len(s)):
        if s[i] in "([":
            depth += 1
        elif s[i] in ")]":
            depth -= 1
            if depth == 0:
                return i
    raise Unhandled("unbalanced parentheses")


def split_top_level(s: str, sep: str) -> list[str]:
    parts, depth, start = [], 0, 0
    for i, c in enumerate(s):
        if c in "([":
            depth += 1
        elif c in ")]":
            depth -= 1
        elif depth == 0 and (c == sep or (sep == " " and c.isspace())):
            parts.append(s[start:i])
            start = i + 1
    parts.append(s[start:])
    return [p.strip() for p in parts if p.strip()]


def classify(X: str, P: str, A: str, B: str) -> tuple[str, list[str]]:
    if X == P:
        return "refl", [P, A, B]
    if X == A:
        return "second", [P, A, B]
    if X == B:
        return "second", [P, B, A]
    return "reflpoint", [X, f"foot({P}, {A}, {B})"]


def migrate_asy(code: str) -> str:
    while m := next(
        (
            m
            for m in CALL.finditer(code)
            if not CALL.search(code, m.end(), matching_paren(code, m.end() - 1))
        ),
        None,
    ):
        name, start = m.group(1), m.start()
        end = matching_paren(code, m.end() - 1) + 1
        args = split_top_level(code[m.end() : end - 1], ",")
        if any(DEFINITION_ARG.match(a) for a in args):
            raise Unhandled(f"looks like a definition of {name}")
        replacement = None
        if name == "foot" and len(args) == 3:
            before, after = code[:start], code[end:]
            if (n := NEG_PLUS_TWO.search(before)) and EXPR_START.search(
                before[: n.start()]
            ):
                if EXPR_END.match(after):
                    start = n.start()
                    replacement = classify(n.group(1), *args)
            elif (t := TWO.search(before)) and EXPR_START.search(before[: t.start()]):
                if (n := MINUS_ATOM.match(after)) and EXPR_END.match(after[n.end() :]):
                    start, end = t.start(), end + n.end()
                    replacement = classify(n.group(1), *args)
        if replacement is None:
            replacement = (name, args)
        func, func_args = replacement
        if func == "reflpoint":
            func_args[1] = migrate_asy(func_args[1])
        try:
            expansion = expand_special(func, func_args)
        except SyntaxError as e:
            raise Unhandled(str(e))
        code = code[:start] + expansion + code[end:]
    return code


def migrate_tsqx(code: str) -> str:
    m = TSQX_IDIOM.match(code)
    if m is None:
        if re.search(r"2\s*\*\s*foot\b", code):
            raise Unhandled("2*foot outside a simple `P = -X+2*foot ...` line")
        return code
    rest = m.group("rest")
    if rest.startswith("("):
        close = matching_paren(rest, 0)
        if rest[close + 1 :].strip():
            raise Unhandled("expression continues after foot(...)")
        args = split_top_level(rest[1:close], ",")
        to_foot = "foot({}, {}, {})".format
    else:
        args = split_top_level(rest, " ")
        to_foot = "(foot {} {} {})".format
    if len(args) != 3:
        raise Unhandled(f"foot got {len(args)} arguments")
    func, func_args = classify(m.group("X"), *args)
    if func == "reflpoint":
        func_args[1] = to_foot(*args)
    return m.group("lhs") + " ".join([func, *func_args])


def migrate_line(line: str) -> str:
    body = line.rstrip("\r\n")
    newline = line[len(body) :]
    if "//" in body:
        code, comment = body.split("//", 1)
        comment = "//" + comment
    elif "#" in body and not body.rstrip().endswith(";"):
        code, comment = body.split("#", 1)
        comment = "#" + comment
    else:
        code, comment = body, ""
    stripped = code.rstrip()
    if code.count("(") != code.count(")") and PREFILTER.search(code):
        raise Unhandled("statement spans multiple lines")
    if stripped.endswith(";"):
        new_code = migrate_asy(code)
    else:
        trailing = code[len(stripped) :]
        new_code = migrate_tsqx(stripped) + trailing
    if re.search(r"\bLine\(", new_code):
        raise Unhandled("Line(...) has no native equivalent")
    return new_code + comment + newline


@dataclass
class Report:
    changed_files: int = 0
    changed_lines: int = 0
    unhandled: list[str] = field(default_factory=list)
    roundtrip: list[str] = field(default_factory=list)


def roundtrip_check(path: Path, lines: list[str], report: Report) -> None:
    text = "".join(lines)
    if BANNER not in text:
        return
    after_banner = text.split(BANNER, 1)[1]
    source = after_banner.split(BANNER_END, 1)[-1].split("*/", 1)[0]
    body = {line.split("//")[0].strip() for line in lines}
    parser = Parser()
    for src_line in source.splitlines():
        try:
            emitted = [s["op"].emit() for s in parser.parse(src_line)]
        except Exception as e:
            report.roundtrip.append(f"{path}: cannot emit {src_line.strip()!r}: {e}")
            continue
        for out in emitted:
            if out and out not in body:
                report.roundtrip.append(f"{path}: {out!r} missing from body")


def migrate_file(path: Path, write: bool, roundtrip: bool, report: Report) -> None:
    try:
        text = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return
    if not PREFILTER.search(text) and not roundtrip:
        return
    old = text.splitlines(keepends=True)
    new = []
    for lineno, line in enumerate(old, 1):
        try:
            new.append(migrate_line(line))
        except Unhandled as e:
            report.unhandled.append(f"{path}:{lineno}: {e}: {line.strip()}")
            new.append(line)
    if roundtrip:
        roundtrip_check(path, new, report)
    if new == old:
        return
    report.changed_files += 1
    report.changed_lines += sum(a != b for a, b in zip(old, new))
    if write:
        path.write_text("".join(new), encoding="utf-8")
    else:
        sys.stdout.writelines(difflib.unified_diff(old, new, str(path), str(path)))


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


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="+", metavar="PATH")
    ap.add_argument("--write", action="store_true", help="edit files in place")
    ap.add_argument(
        "--roundtrip",
        action="store_true",
        help="check embedded TSQX source re-emits to the migrated body",
    )
    ap.add_argument("--ext", default=".asy,.tsqx,.tex")
    args = ap.parse_args()

    report = Report()
    for path in iter_files(args.paths, set(args.ext.split(","))):
        migrate_file(path, args.write, args.roundtrip, report)

    for msg in report.unhandled:
        print(f"unhandled: {msg}", file=sys.stderr)
    for msg in report.roundtrip:
        print(f"roundtrip: {msg}", file=sys.stderr)
    print(
        f"{report.changed_lines} lines changed in {report.changed_files} files, "
        f"{len(report.unhandled)} unhandled, {len(report.roundtrip)} roundtrip issues",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
