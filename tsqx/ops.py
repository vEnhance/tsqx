from typing import TypedDict

from tsqx.functions import SPECIAL_FUNCTIONS, expand_special

T_TOKEN = str | list[str] | list["T_TOKEN"]


class T_OPSTRUCT(TypedDict):
    op: "Op"
    comment: str


ARITHMETIC_OPERATORS = {"plus": "+", "minus": "-", "mult": "*", "divide": "/"}


class Op:
    exp: T_TOKEN

    def _join_exp(self, exp: T_TOKEN, join_str: str) -> str:
        return join_str.join(self._emit_exp(e) for e in exp)

    def _emit_exp(self, exp: T_TOKEN) -> str:
        if not isinstance(exp, list):
            return exp
        if "," in exp:
            return f"({self._join_exp(exp, ' ')})"
        head, *tail = exp
        if not tail:
            return self._emit_exp(head) if isinstance(head, list) else head
        elif tail[0] in ["--", "..", "^^"]:
            return self._join_exp(exp, ", ")
        elif (binop := ARITHMETIC_OPERATORS.get(str(head))) is not None:
            return "(" + self._join_exp(tail, binop) + ")"
        elif head in SPECIAL_FUNCTIONS:
            assert isinstance(head, str)
            return expand_special(head, [self._emit_exp(e) for e in tail])
        else:
            return f"{head}({self._join_exp(tail, ', ')})"

    def emit_exp(self) -> str:
        res = self._join_exp(self.exp, "*")
        for j in ["--", "..", "^^"]:
            res = res.replace(f", {j}, ", j)
        return res

    def emit(self) -> str:
        raise Exception("Operation not recognized")

    def post_emit(self):
        return None


class Blank(Op):
    def emit(self):
        return ""


class DirectCommand(Op):
    def __init__(self, exp: str):
        self.exp = exp

    def emit(self):
        return self.exp

    def post_emit(self):
        return None


class Point(Op):
    def __init__(
        self,
        name: str,
        exp: T_TOKEN,
        dot: bool = True,
        label: bool = True,
        direction: str = "",
    ):
        self.name = name
        self.exp = exp
        self.dot = dot
        self.label = name if label is True else None
        if self.label:
            self.label = self.label.replace("_prime", "'")
            self.label = self.label.replace("_asterisk", r"^{\ast}")
        self.direction = direction or f"dir({name})"

    def emit(self) -> str:
        return f"pair {self.name} = {self.emit_exp()};"

    def post_emit(self):
        args = [self.name]
        if self.label:
            args = [f'"${self.label}$"', *args, self.direction]
        if self.dot:
            return f"dot({', '.join(args)});"
        if len(args) > 1:
            return f"label({', '.join(args)});"
        return ""


class Draw(Op):
    def __init__(
        self,
        exp: T_TOKEN,
        fill: str | None = None,
        outline: str | None = None,
    ):
        self.exp = exp
        self.fill = fill
        self.outline = outline

    def emit(self):
        exp = self.emit_exp()
        if self.fill:
            outline = self.outline or "defaultpen"
            return f"filldraw({exp}, {self.fill}, {outline});"
        elif self.outline:
            return f"draw({exp}, {self.outline});"
        else:
            return f"draw({exp});"
