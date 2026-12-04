from dataclasses import dataclass

from tsqx.functions import SPECIAL_FUNCTIONS, expand_special

PATH, SUM, APPLY, PRODUCT, UNARY, PRIMARY = range(1, 7)

BINARY_PRECEDENCE = {"+": SUM, "-": SUM, "*": PRODUCT, "/": PRODUCT}

SPECIAL_PRECEDENCE = {
    "foot": APPLY,
    "refl": APPLY,
    "reflpoint": SUM,
    "second": SUM,
}


class Node:
    pass


@dataclass
class Name(Node):
    text: str


@dataclass
class Number(Node):
    text: str


@dataclass
class String(Node):
    text: str


@dataclass
class Verbatim(Node):
    text: str


@dataclass
class Group(Node):
    inner: Node


@dataclass
class Tuple(Node):
    items: list[Node]


@dataclass
class Neg(Node):
    operand: Node


@dataclass
class BinOp(Node):
    op: str
    left: Node
    right: Node


@dataclass
class Path(Node):
    items: list[Node]
    joins: list[str]


@dataclass
class Index(Node):
    target: Node
    index: Node


@dataclass
class Call(Node):
    name: str
    args: list[Node]


@dataclass
class Chain(Node):
    parts: list[Node]


def asy_name(text: str) -> str:
    return text.replace("'", "_prime").replace("&", "_asterisk")


def _at_least(node: Node, min_prec: int) -> str:
    text, prec = _emit(node)
    return text if prec >= min_prec else f"({text})"


def _emit(node: Node) -> tuple[str, int]:
    match node:
        case Name(text):
            return asy_name(text), PRIMARY
        case Number(text) | String(text) | Verbatim(text):
            return text, PRIMARY
        case Group(inner):
            text, prec = _emit(inner)
            if isinstance(inner, (BinOp, Neg, Path)):
                return f"({text})", PRIMARY
            return text, prec
        case Tuple(items):
            return "(" + ", ".join(map(emit, items)) + ")", PRIMARY
        case Neg(operand):
            return "-" + _at_least(operand, UNARY), UNARY
        case BinOp(op, left, right):
            level = BINARY_PRECEDENCE[op]
            if level == PRODUCT:
                left_min, right_min = APPLY, PRODUCT + (op == "/")
            else:
                left_min, right_min = SUM, SUM + (op == "-")
            return _at_least(left, left_min) + op + _at_least(right, right_min), level
        case Path(items, joins):
            text = _at_least(items[0], SUM)
            for join, item in zip(joins, items[1:]):
                text += join + _at_least(item, SUM)
            return text, PATH
        case Index(target, index):
            return f"{_at_least(target, PRIMARY)}[{emit(index)}]", PRIMARY
        case Call(name, args):
            emitted = [emit(a) for a in args]
            if name in SPECIAL_FUNCTIONS:
                prec = SPECIAL_PRECEDENCE.get(name, PRIMARY)
                return expand_special(name, emitted), prec
            return f"{asy_name(name)}({', '.join(emitted)})", PRIMARY
        case Chain(parts):
            return "*".join(_at_least(p, APPLY) for p in parts), APPLY
    raise TypeError(f"unknown node {node!r}")


def emit(node: Node) -> str:
    while isinstance(node, Group):
        node = node.inner
    return _emit(node)[0]
