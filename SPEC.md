# TSQX language specification

This is the language tsqx implements. For differences from the parser it replaced, see [Changes from the previous parser](#changes-from-the-previous-parser).

## Overview

A TSQX file is a sequence of independent lines. Each line is one of:

| form          | example                      | meaning                             |
| ------------- | ---------------------------- | ----------------------------------- |
| raw Asymptote | `!size(5cm);`                | copied to the output verbatim       |
| macro         | `~triangle A B C`            | defines several points              |
| point         | `D ;= foot A B C`            | defines a `pair`, dots/labels it    |
| draw          | `A--B--C--cycle / 0.2 red /` | draws (and optionally fills) a path |
| blank         |                              | nothing                             |

The core rule of the expression language is:

> **Spaces separate arguments; everything written without spaces binds tighter.**
> `midpoint A--B C` is `midpoint(A--B, C)`, and `rotate -30 E` is `rotate(-30, E)`.

## Lines

Lines are processed in this order:

1. A line whose first non-blank character is `!` is raw Asymptote. The rest of the line is emitted unchanged, including any `#`.
2. Otherwise, everything from the first `#` is a comment. Comments are not copied into the generated code; they survive only in the appended source block.
3. A line with no tokens left is blank.
4. A line starting with `~` is a macro.
5. A line containing `=` is a point definition.
6. Anything else is a draw.

### Macros

```text
macro := '~' ('triangle' | 'regular') NAME+
```

- `~triangle A B C` defines `A = dir(110)`, `B = dir(210)`, `C = dir(330)`.
- `~regular P1 … Pn` defines the vertices of a regular n-gon, `Pk = dir(90 + 360(k-1)/n)`.

Each generated point gets the default dot and label.

### Point definitions

```text
point := NAME DIRECTION? OPTIONS? '=' expr
```

`OPTIONS` controls the dot and label:

| written | default meaning | with `--soft-label` (`-b`) |
| ------- | --------------- | -------------------------- |
| (none)  | dot and label   | label only                 |
| `:`     | neither         | neither                    |
| `.`     | dot only        | dot only                   |
| `;`     | label only      | dot and label              |
| `dl`    | dot and label   | dot and label              |
| `d`     | dot only        | dot only                   |
| `l`     | label only      | label only                 |

`DIRECTION` is the label direction. It defaults to `dir(NAME)`.

| written          | example  | emitted               |
| ---------------- | -------- | --------------------- |
| compass          | `NE`     | `plain.NE`            |
| degrees          | `30`     | `dir(30)`             |
| weighted compass | `4E2N`   | `4*plain.E+2*plain.N` |
| polar            | `1.5R30` | `1.5*dir(30)`         |

Compass is `N?S?E?W?` (non-empty), weighted compass is `([0-9]+[NSEW]+)+`, and polar is `NUMBER 'R' NUMBER`.

The label text is the point name with `'` shown as a prime and `&` as `^{\ast}`, in math mode.

### Draws

```text
draw := expr ( '/' pen* ( '/' pen* )? )?
```

A `/` outside brackets with spaces on both sides starts a pen section. Without spaces it is division, so `A--B/2 / red` draws `A--(B/2)`.
A `/` with a space on only one side, like `A--B /red`, is an error.

- With one `/`, the pens are the outline: `draw(EXPR, PENS)`.
- With two `/`, the first group is the fill and the second the outline: `filldraw(EXPR, FILL, OUTLINE)`.
  An empty outline means `defaultpen`. An empty fill means no fill.
- Each pen is an operand (see below). Pens in a group are joined with `+`.
- A bare number in the fill group means `opacity(NUMBER)`.

So `A--B--C--cycle / 0.2 lightgray / dashed blue` emits
`filldraw(A--B--C--cycle, opacity(0.2)+lightgray, dashed+blue);`.

## Lexical structure

| token       | definition                                                                    |
| ----------- | ----------------------------------------------------------------------------- |
| NAME        | `[A-Za-z_][A-Za-z0-9_'&]*` with optional `.ident` parts, e.g. `plain.E`, `F'` |
| NUMBER      | `[0-9]+(\.[0-9]*)?` or `\.[0-9]+`                                             |
| STRING      | `"…"`, no escapes                                                             |
| joiners     | `--` `..` `^^`                                                                |
| operators   | `+` `-` `*` `/`                                                               |
| punctuation | `(` `)` `[` `]` `,` `=` `~`                                                   |

In identifiers, `'` becomes `_prime` and `&` becomes `_asterisk` in the output.

The lexer records, for each token, whether whitespace came directly before it. That fact is used in exactly three places:

- **Calls:** a NAME followed by `(` *with no space* is a call, `f(a, b)`. With a space, `f (x)` is `f` applied to the group `(x)`.
- **Negative arguments:** a `-` with whitespace before it and none after it starts a new negated operand: `rotate -30 E` and `f A -B`.
  Every other `-` is binary: `A - B`, `A-B`.
- **Pen slashes:** in a draw line, a `/` outside brackets separates pens only when it has spaces on both sides (see [Draws](#draws)).

## Expressions

```text
expr     := operand operand*
operand  := path
path     := sum   (JOINER sum)*
sum      := term  (('+' | '-') term)*
term     := unary (('*' | '/') unary)*
unary    := '-' unary | postfix
postfix  := primary ('[' expr ']')*
primary  := NAME | NUMBER | STRING
          | NAME '(' args ')'                    call, no space before '('
          | '(' expr ')'                         group
          | '(' expr (',' expr)+ ')'             tuple, e.g. a pair (1, 2)
args     := (expr (',' expr)*)?
```

Operands are separated by whitespace, or simply follow each other when no operator joins them:
`(rotate -30 E)(D)` is two operands, just like `(rotate -30 E) (D)`.

An `expr` with a single operand is that operand. With several, it is an **application**:

- If the first operand is a NAME, it is a call: `foot A B C` is `foot(A, B, C)`.
- If the first operand is a group, it is a transform chain joined with `*`: `(shift (0, 1))(rotate -30 E) D` is `shift((0, 1))*rotate(-30, E)*D`.
- Anything else is an error. For example `-X+2*foot A B C` is rejected. Write `-X + 2*foot(A, B, C)` or `-X + 2*(foot A B C)`.

Calls in either form, `f a b` or `f(a, b)`, are equivalent, and they nest freely.

### Special functions

A call whose name is in this table is expanded instead of being emitted as a call. Arity is checked.

| TSQX            | Asymptote                                   |
| --------------- | ------------------------------------------- |
| `foot P A B`    | `projection(A, B)*P`                        |
| `refl P A B`    | `reflect(A, B)*P`                           |
| `second O A P`  | `-A+2*(projection(A, P)*O)`                 |
| `reflpoint X M` | `-X+2*M`                                    |
| `CP P A`        | `circle(P, abs(A-P))`                       |
| `CR P r`        | `circle(P, r)`                              |
| `IP p q`        | `intersectionpoints((path) p, (path) q)[0]` |
| `OP p q`        | `intersectionpoints((path) p, (path) q)[1]` |
| `plus a b …`    | `(a+b+…)`                                   |
| `minus a b …`   | `(a-b-…)`                                   |
| `mult a b …`    | `(a*b*…)`                                   |
| `divide a b …`  | `(a/b/…)`                                   |

### Emission

- Operators are emitted with Asymptote's precedence. Brackets are added only where precedence requires them,
  for example around a sum used as the point in `foot`: `foot A+B C D` gives `projection(C, D)*(A+B)`.
- A group written by the user around an operator expression keeps its brackets: `2*(A+B)` stays `2*(A+B)`.
  A group around a call or a name does not: `(foot A B C)--D` gives `projection(B, C)*A--D`.
- Tuples are emitted as `(a, b)`.
- Asymptote's `*` is left-associative, so a transform applied to a point (`projection(A, B)*P`, `reflect(A, B)*P`,
  or a transform chain) is bracketed on the right of `*` or `/` and under unary minus:
  `2*foot(P, A, B)` gives `2*(projection(A, B)*P)`, since `2*projection(A, B)*P` would multiply `2` by the transform.
  On the left of `*`, inside sums and in paths it needs no brackets.

## Output layout

1. The preamble (only with `--pre`): `import geometry;`, `size(…);`, and the TeX settings.
2. One line per input line, in order: `pair NAME = EXPR;`, `draw(…);` / `filldraw(…);`, raw lines, and blank or comment-only lines.
   A line with only a comment emits a blank line.
3. A blank line, then the dots and labels for each point: `dot("$NAME$", NAME, DIR);`, `label(…)`, or `dot(NAME);`.
4. Unless `--terse`, a `/* … */` block with the TSQX banner and the original source.

Errors are raised as `SyntaxError` with the line number and column.

## Changes from the previous parser

Output is identical to the previous parser except for the following, most of which were bugs.

| input                  | previous                         | now                             |
| ---------------------- | -------------------------------- | ------------------------------- |
| `P = A - B`            | `A(-B)`                          | `A-B`                           |
| `P = (A+B)/2`          | crash                            | `(A+B)/2`                       |
| `P = (A)+B`            | crash                            | `A+B`                           |
| `P = f(A, B)[0]`       | crash                            | `f(A, B)[0]`                    |
| `P = (shift (0, 1)) D` | crash                            | `shift((0, 1))*D`               |
| `P = -X+2*foot A B C`  | `-X+2*foot(A, B, C)` (undefined) | error                           |
| `A--B / linewidth(2)`  | `linewidth(+2+)`                 | `linewidth(2)`                  |
| `P N2 = A`             | traceback                        | `SyntaxError` naming the column |
| `P = A # note`         | `pair P = A; //  note`           | `pair P = A;`                   |
| `P = A^2`              | `A^2` (passed through)           | error: `^` is not an operator   |
| `P = (1, 2)`           | `(1 , 2)`                        | `(1, 2)` (whitespace only)      |

One old form is not part of the grammar: a top-level comma outside brackets, e.g. `P = A, B`, which used to give the pair `(A , B)`.
Write `P = (A, B)` instead.

`scripts/diff_parsers.py` runs an older revision and the current checkout over a corpus of TSQX source
and lists every line whose output differs (ignoring whitespace).
