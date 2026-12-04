import inspect
import re
from typing import Callable


def _is_atomic(exp: str) -> bool:
    m = re.fullmatch(r"[\w.]*(\(.*\))?", exp)
    if m is None:
        return False
    if m.group(1) is None:
        return True
    depth = 0
    for i, c in enumerate(m.group(1)):
        depth += {"(": 1, ")": -1}.get(c, 0)
        if depth == 0 and i != len(m.group(1)) - 1:
            return False
    return True


def _wrap(exp: str) -> str:
    return exp if _is_atomic(exp) else f"({exp})"


SPECIAL_FUNCTIONS: dict[str, Callable[..., str]] = {
    "foot": lambda P, A, B: f"projection({A}, {B})*{_wrap(P)}",
    "refl": lambda P, A, B: f"reflect({A}, {B})*{_wrap(P)}",
    "second": lambda C, A, P: f"-{_wrap(A)}+2*projection({A}, {P})*{_wrap(C)}",
    "reflpoint": lambda X, M: f"rotate(180, {M})*{_wrap(X)}",
    "CP": lambda P, A: f"circle({P}, abs({A}-{_wrap(P)}))",
    "CR": lambda P, r: f"circle({P}, {r})",
    "IP": lambda p, q: f"intersectionpoints((path) {_wrap(p)}, (path) {_wrap(q)})[0]",
    "plus": lambda *args: "(" + "+".join(args) + ")",
    "minus": lambda *args: "(" + "-".join(args) + ")",
    "mult": lambda *args: "(" + "*".join(args) + ")",
    "divide": lambda *args: "(" + "/".join(args) + ")",
    "OP": lambda p, q: f"intersectionpoints((path) {_wrap(p)}, (path) {_wrap(q)})[1]",
}


def expand_special(name: str, args: list[str]) -> str:
    fn = SPECIAL_FUNCTIONS[name]
    params = inspect.signature(fn).parameters.values()
    if any(p.kind is p.VAR_POSITIONAL for p in params):
        if not args:
            raise SyntaxError(f"{name} takes at least 1 argument")
        return fn(*args)
    arity = len(params)
    if len(args) != arity:
        raise SyntaxError(f"{name} takes {arity} arguments but got {len(args)}")
    return fn(*args)
