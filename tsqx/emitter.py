from io import TextIOWrapper
from typing import Any, TextIO

from tsqx.parser import Parser

GENERIC_PREAMBLE = r"""
usepackage("amsmath");
usepackage("amssymb");
settings.tex="pdflatex";
settings.outformat="pdf";
// Replacement for olympiad+cse5 which is not standard
import geometry;
// recalibrate fill and filldraw for conics
void filldraw(picture pic = currentpicture, conic g, pen fillpen=defaultpen, pen drawpen=defaultpen)
    { filldraw(pic, (path) g, fillpen, drawpen); }
void fill(picture pic = currentpicture, conic g, pen p=defaultpen)
    { filldraw(pic, (path) g, p); }
// some geometry
pair foot(pair P, pair A, pair B) { return foot(triangle(A,B,P).VC); }
pair orthocenter(pair A, pair B, pair C) { return orthocentercenter(A,B,C); }
pair centroid(pair A, pair B, pair C) { return (A+B+C)/3; }
// cse5 abbreviations
path CP(pair P, pair A) { return circle(P, abs(A-P)); }
path CR(pair P, real r) { return circle(P, r); }
pair IP(path p, path q) { return intersectionpoints(p,q)[0]; }
pair OP(path p, path q) { return intersectionpoints(p,q)[1]; }
path Line(pair A, pair B, real a=0.6, real b=a) { return (a*(A-B)+A)--(b*(B-A)+B); }
size(%s);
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
        for line in self.lines:
            original_raw += line
            for op_struct in self.parser.parse(line):
                op_structs.append(op_struct)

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
