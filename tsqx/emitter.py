from io import TextIOWrapper
from typing import Any, TextIO

from tsqx.parser import Parser

GENERIC_PREAMBLE = r"""
import geometry;
size(%s);
usepackage("amsmath");
usepackage("amssymb");
settings.tex="pdflatex";
settings.outformat="pdf";
""".strip()


class Emitter:
    def __init__(
        self,
        lines: TextIOWrapper | TextIO,
        **args: Any,
    ):
        self.lines = lines
        self.preamble = args.get("preamble", False)
        self.size = args.get("size", "8cm")
        self.parser = Parser(**args)
        self.terse = args.get("terse", False)

    def emit(self):
        if self.preamble:
            print(GENERIC_PREAMBLE % self.size)

        original_raw = ""
        op_structs = []
        for lineno, line in enumerate(self.lines, 1):
            original_raw += line
            try:
                op_structs.extend(self.parser.parse(line))
            except SyntaxError as e:
                raise SyntaxError(f"line {lineno}: {e}") from None

        for op_struct in op_structs:
            print(
                (
                    op_struct["op"].emit()
                    + (f" // {c}" if (c := op_struct["comment"].rstrip()) else "")
                ).strip()
            )
        print()

        for op_struct in op_structs:
            if out := op_struct["op"].post_emit():
                print(out)

        if not self.terse:
            print("")
            print(r"/* --------------------------------+")
            print(r"| TSQX: by Evan Chen and CJ Quines |")
            print(r"| https://github.com/vEnhance/tsqx |")
            print(r"+----------------------------------+")
            print(original_raw.strip())
            print("*/")
