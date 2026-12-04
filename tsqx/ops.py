from typing import TypedDict

from tsqx.syntax import Node, emit


class T_OPSTRUCT(TypedDict):
    op: "Op"
    comment: str


class Op:
    exp: Node

    def emit_exp(self) -> str:
        return emit(self.exp)

    def emit(self) -> str:
        raise Exception("Operation not recognized")

    def post_emit(self):
        return None


class Blank(Op):
    def emit(self):
        return ""


class DirectCommand(Op):
    def __init__(self, text: str):
        self.text = text

    def emit(self):
        return self.text


class Point(Op):
    def __init__(
        self,
        name: str,
        exp: Node,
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
        exp: Node,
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
