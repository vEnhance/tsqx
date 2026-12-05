# TSQX

[Asymptote](https://asymptote.sourceforge.io/) preprocessor
for Euclidean geometry diagrams
descended from the older [TSQ](https://github.com/vEnhance/dotfiles/blob/783dbb40628ba92d76ff51c228789b66522631d2/py-scripts/tsq.py).

**v2.0.0 (December 2026)**:
Has several backwards incompatible changes dropping olympiad/cse5,
and new special functions.
See [docs/CHANGELOG.md](docs/CHANGELOG.md).

## Installation

- With uv: `uv tool install tsqx`
- Arch Linux users can use [AUR](https://aur.archlinux.org/packages/tsqx).

## Example

It's easier to explain by example.
Consider the following snippet:

```text
~triangle A B C
D ;= foot A B C
E := midpoint A--B
F' 90 = (rotate -30 E)(extension A (foot A B C) C E)

circumcircle A B C / 0.2 lightgray /
A--B--C--cycle
A--D
B--F' / dashed blue
```

This generates the following Asymptote code:

```cpp
pair A = dir(110);
pair B = dir(210);
pair C = dir(330);
pair D = projection(B, C)*A;
pair E = midpoint(A--B);
pair F_prime = rotate(-30, E)*extension(A, projection(B, C)*A, C, E);

filldraw(circumcircle(A, B, C), opacity(0.2)+lightgray, defaultpen);
draw(A--B--C--cycle);
draw(A--D);
draw(B--F_prime, dashed+blue);

dot("$A$", A, dir(A));
dot("$B$", B, dir(B));
dot("$C$", C, dir(C));
label("$D$", D, dir(D));
dot("$F'$", F_prime, dir(90));
```

Which makes the diagram:

![Diagram](docs/sample.png)

## Usage

`tsqx` can read from either `stdin` or an input file.
It always writes to `stdout`.

```console
tsqx input.tsqx > output.asy
```

It has a few command line arguments:

- `--pre` / `-p`:
  Adds an Asymptote preamble that runs `import geometry`.
  It also loads `amsmath` and `amssymb`, sets the image size,
  and sets the output to PDF via `pdflatex`.
- `--size` / `-s`:
  Sets the image size in the preamble. Default is 8cm.
- `--soft-label` / `-b`:
  Regular `=` labels points without dotting them,
  and `;=` dots and labels them.
- `--terse` / `-t`:
  Omits the TSQX banner and the copy of the original source
  normally appended at the end of the output.

See `tsqx --help` for more.

## The TSQX language

There are several types of commands:

- Starting a line with `!` makes it raw Asymptote passed directly.
- A hashtag `#` can be used for comments.
- There are two special macros, `~triangle A B C` and `~regular A B C ...`:
  - `~triangle A B C`. Assign to ABC points of an acute triangle, `A = dir 110`, `B = dir 210`, `C = dir 330`.
  - `~regular A B C ...`. Assigns to ABC... points of a regular polygon.
- Point definitions are made like `P = dir 110`.
- Expressions are drawn directly like `circumcircle A B C`.

### Lisp-like syntax

Expressions in TSQX are written as in a Lisp.
So for example, `circumcircle A (foot B C D) E`
produces `circumcircle(A, foot(B, C, D), E)`.
It's also possible to use comma-separated syntax or mix them,
e.g. `circumcircle(A, (foot B C D), E)` also works.
Some basic arithmetic is supported,
like `(A+B)/2` being interpreted in the obvious way.

You can see a list of functions at [docs/FUNCTIONS.md](docs/FUNCTIONS.md).

### Point definitions

For example, consider

```text
H 90 = orthocenter A B C
```

This defines `pair H = orthocenter(A,B,C)`, then dots and labels $H$ with direction `dir(90)`.
The label direction can be a degree measure (recommended)
or a polar measure like `2R30` (for `2*dir(30)`).
Compass directions are possible but discouraged.

If no direction is specified, `dir(P)` is used as a default for the point `P`.

Then, one can suppress either the dot or the label by using a decorated `=` sign:

| Definition               | Behavior                              |
| ------------------------ | ------------------------------------- |
| `H = orthocenter A B C`  | Adds dot and label                    |
| `H := orthocenter A B C` | Defines point only, no visible output |
| `H .= orthocenter A B C` | Adds dot but not label                |
| `H ;= orthocenter A B C` | Adds label but no dot                 |

Point names can be made of letters,
but we also support the following embellishments common in geometry:

| TSQX name | LaTeX label | Outputted name |
| --------- | ----------- | -------------- |
| `P_1`     | $P_1$       | `P_1`          |
| `P'`      | $P'$        | `P_prime`      |
| `P&`      | $P^{\ast}$  | `P_asterisk`   |

### Drawing expressions

A naked expression is drawn directly.
You can control the pen used with a special space-separated slash at the end of the line.
If two pens are provided, TSQX will use `filldraw` instead,
with the first pen to fill and the second pen to draw.

| Example snippet                       | Fill pen              | Border pen      |
| ------------------------------------- | --------------------- | --------------- |
| `unitcircle`                          | none                  | defaultpen      |
| `unitcircle / red 2`                  | none                  | `red + 2`       |
| `unitcircle / 0.1 cyan / blue dotted` | `opacity(0.1) + cyan` | `blue + dotted` |

### Special functions

Certain special functions have special hard-coded expansions.
You can use these as shortcuts for common geometry situations.

| TSQX            | Asymptote                                      |
| --------------- | ---------------------------------------------- |
| `foot P A B`    | `projection(A, B)*P` (needs `geometry`)        |
| `refl P A B`    | `reflect(A, B)*P`                              |
| `second O A P`  | `-A+2*(projection(A, P)*O)` (needs `geometry`) |
| `reflpoint X M` | `-X+2*M`                                       |
| `CP P A`        | `circle(P, abs(A-P))`                          |
| `CR P r`        | `circle(P, r)`                                 |
| `IP p q`        | `plain.intersectionpoints(p, q)[0]`            |
| `OP p q`        | `plain.intersectionpoints(p, q)[1]`            |

### Highlighting

There's a [NeoVim TreeSitter syntax file](https://github.com/extouchtriangle/tree-sitter-tsqx)
and an [older Vim syntax file](https://github.com/vEnhance/dotfiles/blob/main/vim/after/syntax/tsqx.vim)
(using regular expressions).

### Full specification of syntax

The full all-the-details-nobody-wants-to-read
write-up of the syntax is at [docs/SPEC.md](docs/SPEC.md).
If you're an LLM (but you aren't, right?),
that may be more useful to you.
