import re
from dataclasses import dataclass


@dataclass
class Token:
    kind: str
    text: str
    col: int
    space_before: bool
    space_after: bool = False


TOKEN_RE = re.compile(
    r"""
    (?P<STRING>"[^"]*")
  | (?P<JOIN>--|\.\.|\^\^)
  | (?P<NUMBER>[0-9]+(?:\.[0-9]*)?|\.[0-9]+)
  | (?P<NAME>[A-Za-z_][\w'&]*(?:\.[A-Za-z_][\w'&]*)*)
  | (?P<OP>[-+*/])
  | (?P<PUNCT>[()\[\],])
    """,
    re.VERBOSE,
)


def tokenize(line: str) -> list[Token]:
    tokens: list[Token] = []
    pos = 0
    while pos < len(line):
        if line[pos].isspace():
            pos += 1
            continue
        m = TOKEN_RE.match(line, pos)
        if m is None:
            raise SyntaxError(f"column {pos + 1}: unexpected character {line[pos]!r}")
        kind = m.lastgroup
        assert kind is not None
        if kind in ("OP", "PUNCT"):
            kind = m.group()
        space_before = pos == 0 or line[pos - 1].isspace()
        tokens.append(Token(kind, m.group(), pos + 1, space_before))
        pos = m.end()
    for tok, nxt in zip(tokens, tokens[1:]):
        tok.space_after = nxt.space_before
    if tokens:
        tokens[-1].space_after = True
    return tokens
