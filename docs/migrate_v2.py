#!/usr/bin/python

"""Migrate Asymptote and TSQX source off the old TSQX preamble helpers.

Usage: migrate_v2.py [--write] [--roundtrip] [--ext .asy,.tsqx,.tex] PATH...
"""

import argparse
import difflib
import os
import re
import sys
from dataclasses import dataclass, field
from enum import Enum, auto
from pathlib import Path

from tsqx.functions import expand_special
from tsqx.ops import Point
from tsqx.parser import Parser
from tsqx.syntax import APPLY, PRIMARY, SPECIAL_PRECEDENCE, SUM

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
POINT_LHS = re.compile(r"\s*([A-Za-z_][\w'&]*)(?:\s+[^\s=]+)*\s*=")
TRANSFORM_CALL = re.compile(
    r"(?<![\w.])(?:rotate|shift|scale|xscale|yscale|slant|reflect|projection)$"
)
BANNER = "| TSQX: by Evan Chen and CJ Quines |"
BANNER_END = "+----------------------------------+"
ASY_BEGIN = re.compile(r"\\begin\{asy(?:def)?\}")
ASY_END = re.compile(r"\\end\{asy(?:def)?\}")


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
        if needs_brackets(func, code[:start], code[end:]):
            expansion = f"({expansion})"
        code = code[:start] + expansion + code[end:]
    return code


def ends_with_transform_call(text: str) -> bool:
    if not text.endswith(")"):
        return False
    depth = 0
    for i in range(len(text) - 1, -1, -1):
        depth += {")": 1, "(": -1}.get(text[i], 0)
        if depth == 0:
            return bool(TRANSFORM_CALL.search(text[:i]))
    return False


def needs_brackets(func: str, before: str, after: str) -> bool:
    prec = SPECIAL_PRECEDENCE.get(func, PRIMARY)
    before, after = before.rstrip(), after.lstrip()
    if prec > APPLY:
        return False
    if before.endswith("*"):
        return not ends_with_transform_call(before[:-1].rstrip())
    if before.endswith("/"):
        return True
    if before.endswith("-"):
        unary = before[:-1].rstrip()[-1:] in ("", "=", "(", ",", "+", "-", "*", "/")
        return unary or prec == SUM
    return prec == SUM and after.startswith(("*", "/"))


def to_bare(exp: str) -> str:
    m = re.fullmatch(r"(\w+)\((.*)\)", exp)
    if m is None or matching_paren(exp, len(m.group(1))) != len(exp) - 1:
        return exp
    args = [to_bare(a) for a in split_top_level(m.group(2), ",")]
    return "(" + " ".join([m.group(1), *args]) + ")"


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
        args = [to_bare(a) for a in split_top_level(rest[1:close], ",")]
    else:
        args = split_top_level(rest, " ")
    if len(args) != 3:
        raise Unhandled(f"foot got {len(args)} arguments")
    func, func_args = classify(m.group("X"), *args)
    if func == "reflpoint":
        func_args[1] = "(foot {} {} {})".format(*args)
    return m.group("lhs") + " ".join([func, *func_args])


class Mode(Enum):
    SKIP = auto()
    ASY = auto()
    TSQX = auto()


def line_modes(lines: list[str], suffix: str) -> list[Mode]:
    if suffix == ".tsqx":
        return [Mode.TSQX] * len(lines)
    modes = []
    in_asy = suffix == ".asy"
    banner = None
    for line in lines:
        s = line.strip()
        if not in_asy:
            modes.append(Mode.SKIP)
            in_asy = bool(ASY_BEGIN.match(s))
        elif ASY_END.match(s) and suffix != ".asy":
            modes.append(Mode.SKIP)
            in_asy = False
        elif banner == "source" and not s.startswith("*/"):
            modes.append(Mode.TSQX)
        else:
            modes.append(Mode.SKIP if banner or s == BANNER else Mode.ASY)
            if s == BANNER:
                banner = "header"
            elif banner == "header" and s == BANNER_END:
                banner = "source"
            elif banner == "source":
                banner = None
    return modes


def split_comment(body: str, marker: str) -> tuple[str, str]:
    code, sep, comment = body.partition(marker)
    return code, sep + comment


def migrate_asy_line(body: str) -> str:
    code, comment = split_comment(body, "//")
    if code.count("(") != code.count(")") and PREFILTER.search(code):
        raise Unhandled("statement spans multiple lines")
    return migrate_asy(code) + comment


def asy_name(name: str) -> str:
    return name.replace("'", "_prime").replace("&", "_asterisk")


def parsed_ops(line: str, parser: Parser | None = None) -> list:
    results = (parser or Parser()).parse(line)
    return [r["op"] if isinstance(r, dict) else r for r in results]


def parsed_point(line: str) -> Point | None:
    try:
        ops = parsed_ops(line)
    except (SyntaxError, AssertionError, IndexError):
        return None
    points = [op for op in ops if isinstance(op, Point)]
    return points[0] if len(points) == 1 else None


def emits_cleanly(point: Point) -> bool:
    try:
        out = point.emit()
    except (SyntaxError, AssertionError, IndexError):
        return False
    return ", ," not in out


def migrate_tsqx_line(body: str) -> str:
    if body.lstrip().startswith("!"):
        indent, rest = body.split("!", 1)
        return indent + "!" + migrate_asy_line(rest)
    code, comment = split_comment(body, "#")
    stripped = code.rstrip()
    new_code = migrate_tsqx(stripped)
    if new_code != stripped:
        old_name = POINT_LHS.match(stripped)
        if old_name is None:
            raise Unhandled("not a TSQX point definition")
        new_point = parsed_point(new_code)
        if new_point is None or new_point.name != asy_name(old_name[1]):
            raise Unhandled("rewrite is not a valid TSQX point definition")
        if not emits_cleanly(new_point):
            raise Unhandled("rewrite does not emit cleanly")
    return new_code + code[len(stripped) :] + comment


def migrate_line(line: str, mode: Mode) -> str:
    if mode is Mode.SKIP:
        return line
    body = line.rstrip("\r\n")
    if mode is Mode.ASY:
        new_body = migrate_asy_line(body)
    else:
        new_body = migrate_tsqx_line(body)
    if re.search(r"\bLine\(", new_body.split("//")[0]):
        raise Unhandled("Line(...) has no native equivalent")
    return new_body + line[len(body) :]


@dataclass
class Report:
    changed_files: int = 0
    changed_lines: int = 0
    unhandled: list[str] = field(default_factory=list)
    roundtrip: list[str] = field(default_factory=list)


def roundtrip_check(
    path: Path, lines: list[str], modes: list[Mode], report: Report
) -> None:
    source = [line for line, mode in zip(lines, modes) if mode is Mode.TSQX]
    if not source or path.suffix == ".tsqx":
        return
    body = {
        line.split("//")[0].strip()
        for line, mode in zip(lines, modes)
        if mode is Mode.ASY
    }
    parser = Parser()
    for src_line in source:
        try:
            emitted = [op.emit() for op in parsed_ops(src_line, parser)]
        except Exception as e:
            src = src_line.rstrip("\r\n")
            report.roundtrip.append(f"{path}: cannot emit {src!r}: {e}")
            continue
        for out in emitted:
            if out and out.split("//")[0].strip() not in body:
                report.roundtrip.append(f"{path}: {out!r} missing from body")


def migrate_file(path: Path, write: bool, roundtrip: bool, report: Report) -> None:
    try:
        text = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return
    if not PREFILTER.search(text) and not roundtrip:
        return
    old = text.splitlines(keepends=True)
    modes = line_modes(old, path.suffix)
    new = []
    for lineno, (line, mode) in enumerate(zip(old, modes), 1):
        try:
            new.append(migrate_line(line, mode))
        except Unhandled as e:
            report.unhandled.append(f"{path}:{lineno}: {e}: {line.strip()}")
            new.append(line)
    if roundtrip:
        roundtrip_check(path, new, modes, report)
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
