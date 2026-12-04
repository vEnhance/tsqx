import re
from typing import Any, Generator

from tsqx.ops import T_OPSTRUCT, T_TOKEN, Blank, DirectCommand, Draw, Point


def generate_points(kind: str, n: int) -> list[str]:
    if kind == "triangle":
        return ["dir(110)", "dir(210)", "dir(330)"]
    elif kind == "regular":
        return [f"dir({(90 + i * 360 / n) % 360})" for i in range(n)]
    raise SyntaxError("Special command not recognized")


class Parser:
    def __init__(self, soft_label: str | None = None, **_: Any):
        self.soft_label = soft_label
        self.alias_map = {"": "dl", ":": "", ".": "d", ";": "l"}
        if self.soft_label:
            self.alias_map |= {"": "l", ";": "dl"}
        self.aliases = self.alias_map.keys() | self.alias_map.values()

    def tokenize(self, line: str) -> list[T_TOKEN]:
        line = line.strip() + " "
        for old, new in [
            # ~ and = are separate tokens
            ("~", " ~ "),
            ("=", " = "),
            # for tsqx syntax processing
            ("(", "( "),
            (")", " ) "),
            (",", " , "),
            # spline joiners
            ("--", " --  "),
            ("..", " .. "),
            ("^^", " ^^ "),
            # no spaces around asymptote arithmetic
            (" +", "+"),
            ("+ ", "+"),
            ("- ", "-"),
            (" *", "*"),
            ("* ", "*"),
            # but slashes in draw ops should remain tokens
            (" / ", "  /  "),
            (" /", "/"),
            ("/ ", "/"),
            # ' not allowed in variable names
            ("'", "_prime"),
            ("&", "_asterisk"),
        ]:
            line = line.replace(old, new)
        return list(filter(None, line.split()))

    def parse_subexp(
        self,
        tokens: list[T_TOKEN],
        idx: int,
        func_mode=False,
    ) -> tuple[T_TOKEN, int]:
        token = tokens[idx]
        if token[-1] == "(":
            is_func = len(token) > 1
            res: list[T_TOKEN] = []
            idx += 1
            if is_func:
                res.append(token[:-1])
            while tokens[idx] != ")":
                exp, idx = self.parse_subexp(tokens, idx, is_func)
                if exp != "":
                    res.append(exp)
            return res, idx + 1
        if token == "," and func_mode:
            return "", idx + 1
        return token, idx + 1

    @staticmethod
    def _is_group_product(tokens: list[T_TOKEN]) -> bool:
        depth = 0
        for token in tokens:
            if depth == 0 and token[-1] != "(":
                return False
            if token[-1] == "(":
                depth += 1
            elif token == ")":
                depth -= 1
        return depth == 0

    def parse_exp(self, tokens: list[T_TOKEN]):
        if not self._is_group_product(tokens):
            tokens = ["(", *tokens, ")"]
        res: list[T_TOKEN] = []
        idx = 0
        while idx != len(tokens):
            try:
                exp, idx = self.parse_subexp(tokens, idx)
                res.append(list(filter(None, exp)))
            except IndexError:
                raise SyntaxError(f"Unexpected end of line: {tokens}")
        return res

    def parse_special(
        self,
        tokens: list[T_TOKEN],
        comment: str,
    ) -> Generator[T_OPSTRUCT, None, None]:
        if not tokens:
            raise SyntaxError("Can't parse special command")
        head, *tail = tokens
        if comment != "":
            yield {"op": Blank(), "comment": comment}
        if head in ("triangle", "regular"):
            assert isinstance(head, str)
            for name, exp in zip(tail, generate_points(head, len(tail))):
                assert isinstance(name, str)
                yield {"op": Point(name, [exp]), "comment": f"via ~{head}"}
            return
        else:
            raise SyntaxError(f"Special command {head} not recognized")

    def parse_name(self, tokens: list[T_TOKEN]) -> tuple[str, dict[str, Any]]:
        if not tokens:
            raise SyntaxError("Can't parse point name")
        name, *rest = tokens
        assert isinstance(name, str)

        if rest and rest[-1] in self.aliases:
            *rest, opts = rest
            assert isinstance(opts, str)
        else:
            opts = ""
        opts = self.alias_map.get(opts, opts)
        options = {
            "dot": "d" in opts,
            "label": "l" in opts,
            "direction": f"dir({name})",  # default direction
        }

        if rest:
            dirs, *rest = rest
            assert isinstance(dirs, str)
            if m := re.fullmatch(r"([\d\.]+)R([\d\.]+)", dirs):
                options["direction"] = f"{m.groups()[0]}*dir({m.groups()[1]})"
            elif dir_pairs := re.findall(r"(\d+)([A-Z]+)", dirs):
                options["direction"] = "+".join(f"{n}*plain.{w}" for n, w in dir_pairs)
            elif dirs.isdigit():
                options["direction"] = f"dir({dirs})"
            elif re.fullmatch(r"N?S?E?W?", dirs):
                options["direction"] = f"plain.{dirs}"
            else:
                rest.append(dirs)

        if rest:
            raise SyntaxError("Can't parse point name")
        return name, options

    def parse_draw(self, tokens: list[T_TOKEN]):
        try:
            idx = tokens.index("/")
        except ValueError:
            fill_: list[T_TOKEN] = []
            outline_ = tokens
        else:
            fill_ = tokens[:idx]
            outline_ = tokens[idx + 1 :]

        assert all(isinstance(_, str) for _ in outline_)
        outline: list[str] = [
            str(_) for _ in outline_
        ]  # this is idiotic, what did i miss?

        fill: list[str] = []
        for pen in fill_:
            assert isinstance(pen, str)
            if re.fullmatch(r"\d*\.?\d*", pen):
                fill.append(f"opacity({pen})")
            else:
                fill.append(pen)

        return {"fill": "+".join(fill), "outline": "+".join(outline)}

    def parse(self, line: str) -> Generator[T_OPSTRUCT, None, None]:
        # escape sequence
        if line.startswith("!"):
            yield {
                "op": DirectCommand(line[1:].strip()),
                "comment": "",
            }
            return

        if "#" in line:
            line, comment = line.split("#", 1)
        else:
            comment = ""
        tokens = self.tokenize(line)
        if not tokens:
            yield {"op": Blank(), "comment": comment}
            return
        # special
        if tokens[0] == "~":
            yield from self.parse_special(tokens[1:], comment)
            return
        # point
        try:
            idx = tokens.index("=")
            name, options = self.parse_name(tokens[:idx])
            exp = self.parse_exp(tokens[idx + 1 :])
            yield {
                "op": Point(name, exp, **options),
                "comment": comment,
            }
            return
        except ValueError:
            pass
        # draw with options
        try:
            idx = tokens.index("/")
            exp = self.parse_exp(tokens[:idx])
            options = self.parse_draw(tokens[idx + 1 :])
            yield {"op": Draw(exp, **options), "comment": comment}
            return
        except ValueError:
            pass
        # draw without options
        exp = self.parse_exp(tokens)
        yield {"op": Draw(exp), "comment": comment}
        return
