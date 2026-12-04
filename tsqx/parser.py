import re
from typing import Any, Generator

from tsqx.lexer import Token, tokenize
from tsqx.ops import T_OPSTRUCT, Blank, DirectCommand, Draw, Point
from tsqx.syntax import (
    BinOp,
    Call,
    Chain,
    Group,
    Index,
    Name,
    Neg,
    Node,
    Number,
    Path,
    String,
    Tuple,
    Verbatim,
    asy_name,
    emit,
)

NAME_RE = re.compile(r"[A-Za-z_][\w'&]*")


def generate_points(kind: str, n: int) -> list[str]:
    if kind == "triangle":
        return ["dir(110)", "dir(210)", "dir(330)"]
    elif kind == "regular":
        return [f"dir({(90 + i * 360 / n) % 360})" for i in range(n)]
    raise SyntaxError(f"unknown macro ~{kind}")


class ExprParser:
    def __init__(self, tokens: list[Token], slash_ends_expr: bool = False):
        self.tokens = tokens
        self.pos = 0
        self.depth = 0
        self.slash_ends_expr = slash_ends_expr

    def peek(self) -> Token | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def peek_kind(self) -> str | None:
        tok = self.peek()
        return tok.kind if tok else None

    def take(self) -> Token:
        tok = self.peek()
        if tok is None:
            raise SyntaxError("unexpected end of line")
        self.pos += 1
        return tok

    def expect(self, kind: str) -> Token:
        tok = self.take()
        if tok.kind != kind:
            raise self.error(tok, f"expected {kind!r}")
        return tok

    @staticmethod
    def error(tok: Token, message: str) -> SyntaxError:
        return SyntaxError(f"column {tok.col}: {message} at {tok.text!r}")

    @staticmethod
    def is_negative_argument(tok: Token) -> bool:
        return tok.kind == "-" and tok.space_before and not tok.space_after

    def starts_operand(self) -> bool:
        tok = self.peek()
        if tok is None:
            return False
        return tok.kind in ("NAME", "NUMBER", "STRING", "(") or (
            self.is_negative_argument(tok)
        )

    def at_pen_slash(self) -> bool:
        tok = self.peek()
        if tok is None or tok.kind != "/" or not self.slash_ends_expr or self.depth:
            return False
        if tok.space_before != tok.space_after:
            raise self.error(
                tok, "use spaces on both sides of a pen '/', or none for division"
            )
        return tok.space_before

    def expr(self) -> Node:
        first = self.peek()
        operands = [self.operand()]
        while self.starts_operand():
            operands.append(self.operand())
        if len(operands) == 1:
            return operands[0]
        head, *args = operands
        if isinstance(head, Name):
            return Call(head.text, args)
        if isinstance(head, Group):
            return Chain(operands)
        assert first is not None
        raise self.error(first, "only a name or a bracketed group can take arguments")

    def operand(self) -> Node:
        items = [self.sum()]
        joins = []
        while self.peek_kind() == "JOIN":
            joins.append(self.take().text)
            items.append(self.sum())
        return Path(items, joins) if joins else items[0]

    def sum(self) -> Node:
        node = self.term()
        while (tok := self.peek()) and tok.kind in ("+", "-"):
            if self.is_negative_argument(tok):
                break
            self.take()
            node = BinOp(tok.kind, node, self.term())
        return node

    def term(self) -> Node:
        node = self.unary()
        while self.peek_kind() in ("*", "/") and not self.at_pen_slash():
            op = self.take().kind
            node = BinOp(op, node, self.unary())
        return node

    def unary(self) -> Node:
        if self.peek_kind() == "-":
            self.take()
            return Neg(self.unary())
        return self.postfix()

    def postfix(self) -> Node:
        node = self.primary()
        while self.peek_kind() == "[":
            self.take()
            self.depth += 1
            index = self.expr()
            self.expect("]")
            self.depth -= 1
            node = Index(node, index)
        return node

    def primary(self) -> Node:
        tok = self.take()
        if tok.kind == "NAME":
            nxt = self.peek()
            if nxt and nxt.kind == "(" and not nxt.space_before:
                self.take()
                return Call(tok.text, self.bracketed_list())
            return Name(tok.text)
        if tok.kind == "NUMBER":
            return Number(tok.text)
        if tok.kind == "STRING":
            return String(tok.text)
        if tok.kind == "(":
            items = self.bracketed_list()
            if len(items) == 1:
                return Group(items[0])
            if not items:
                raise self.error(tok, "empty brackets")
            return Tuple(items)
        raise self.error(tok, "unexpected token")

    def bracketed_list(self) -> list[Node]:
        self.depth += 1
        items = []
        if self.peek_kind() != ")":
            items.append(self.expr())
            while self.peek_kind() == ",":
                self.take()
                items.append(self.expr())
        self.expect(")")
        self.depth -= 1
        return items

    def finish(self) -> None:
        if (tok := self.peek()) is not None:
            raise self.error(tok, "unexpected token")


def parse_expression(text: str) -> Node:
    parser = ExprParser(tokenize(text))
    node = parser.expr()
    parser.finish()
    return node


class Parser:
    def __init__(self, soft_label: str | None = None, **_: Any):
        self.alias_map = {"": "dl", ":": "", ".": "d", ";": "l"}
        if soft_label:
            self.alias_map |= {"": "l", ";": "dl"}
        self.aliases = (self.alias_map.keys() | self.alias_map.values()) - {""}

    def parse_name(self, text: str) -> tuple[str, dict[str, Any]]:
        words = text.split()
        if not words:
            raise SyntaxError("missing point name before '='")
        name, *rest = words
        if not NAME_RE.fullmatch(name):
            raise SyntaxError(f"invalid point name {name!r}")
        name = asy_name(name)

        opts = rest.pop() if rest and rest[-1] in self.aliases else ""
        opts = self.alias_map.get(opts, opts)
        options: dict[str, Any] = {"dot": "d" in opts, "label": "l" in opts}

        if rest:
            options["direction"] = self.parse_direction(rest.pop(0))
        if rest:
            raise SyntaxError(f"unexpected {rest[0]!r} before '='")
        return name, options

    @staticmethod
    def parse_direction(word: str) -> str:
        if m := re.fullmatch(r"([\d.]+)R([\d.]+)", word):
            return f"{m[1]}*dir({m[2]})"
        if re.fullmatch(r"(?:\d+[NSEW]+)+", word):
            pairs = re.findall(r"(\d+)([NSEW]+)", word)
            return "+".join(f"{n}*plain.{w}" for n, w in pairs)
        if word.isdigit():
            return f"dir({word})"
        if re.fullmatch(r"N?S?E?W?", word):
            return f"plain.{word}"
        raise SyntaxError(f"invalid label direction {word!r}")

    @staticmethod
    def parse_draw(text: str) -> Draw:
        parser = ExprParser(tokenize(text), slash_ends_expr=True)
        exp = parser.expr()
        groups: list[list[Node]] = []
        while parser.at_pen_slash():
            parser.take()
            pens = []
            while parser.starts_operand():
                pens.append(parser.operand())
            groups.append(pens)
        parser.finish()
        match groups:
            case []:
                fill_pens, outline_pens = [], []
            case [outline_pens]:
                fill_pens = []
            case [fill_pens, outline_pens]:
                pass
            case _:
                raise SyntaxError("a draw takes at most two '/' pen groups")
        fill = "+".join(
            f"opacity({p.text})" if isinstance(p, Number) else emit(p)
            for p in fill_pens
        )
        outline = "+".join(emit(p) for p in outline_pens)
        return Draw(exp, fill=fill, outline=outline)

    def parse_macro(self, text: str, comment: str) -> Generator[T_OPSTRUCT, None, None]:
        if not text.split():
            raise SyntaxError("missing macro name after '~'")
        kind, *names = text.split()
        if comment:
            yield {"op": Blank(), "comment": comment}
        for name, exp in zip(names, generate_points(kind, len(names))):
            yield {
                "op": Point(asy_name(name), Verbatim(exp)),
                "comment": f"via ~{kind}",
            }

    def parse(self, line: str) -> Generator[T_OPSTRUCT, None, None]:
        if line.startswith("!"):
            yield {"op": DirectCommand(line[1:].strip()), "comment": ""}
            return
        code, _, comment = line.partition("#")
        code = code.strip()
        if not code:
            yield {"op": Blank(), "comment": comment}
        elif code.startswith("~"):
            yield from self.parse_macro(code[1:], comment)
        elif "=" in code:
            name_part, expr_part = code.split("=", 1)
            name, options = self.parse_name(name_part)
            point = Point(name, parse_expression(expr_part), **options)
            yield {"op": point, "comment": comment}
        else:
            yield {"op": self.parse_draw(code), "comment": comment}
