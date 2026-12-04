import io
import re

import pytest

from tsqx.emitter import Emitter

TEST_INPUT = r"""~triangle A B C

P = (1, 2)
P = foot A B C
P = foot(A, B, C)
P = dir(180)

# comment
P := dir(1, 2) # comment

P_1 ;= foot A B C
P_2 := foot A B C
P_3 dl= foot A B C
P_4 d= foot A B C
P_5 l= foot A B C

P_6 S = (1, 2)
P_7 NE = (1, 2)
P_8 4E2N = (1, 2)
P_9 1N1SE1N = (1, 2)

P := midpoint A--B
P := midpoint (foot A B C)--B
P := midpoint B--(foot A B C)
P := midpoint (foot A B C)--(foot B C A)

P := (rotate -30 E)(D)
P := (rotate -30 E)(foot A B C)
P := (shift (0, 1))(rotate -30 E)(foot A B C)
P := (rotate -30 E)(extension A (foot A B C) C E)

A--B--C--cycle
(foot A B C)--D
D--(foot A B C)
(foot A B C)--(foot B C A)
circumcircle A B C
circumcircle A (extension A B C D) E

A--B / blue
A--B / dashed
A--B / dashed blue
A--B--C--cycle / lightgray / blue
A--B--C--cycle / 0.2 lightgray / dashed blue
A--B--C--cycle / 0.2 lightgray /"""

TEST_OUTPUT = r"""pair A = dir(110);
pair B = dir(210);
pair C = dir(330);

pair P = (1, 2);
pair P = projection(B, C)*A;
pair P = projection(B, C)*A;
pair P = dir(180);


pair P = dir(1, 2);

pair P_1 = projection(B, C)*A;
pair P_2 = projection(B, C)*A;
pair P_3 = projection(B, C)*A;
pair P_4 = projection(B, C)*A;
pair P_5 = projection(B, C)*A;

pair P_6 = (1, 2);
pair P_7 = (1, 2);
pair P_8 = (1, 2);
pair P_9 = (1, 2);

pair P = midpoint(A--B);
pair P = midpoint(projection(B, C)*A--B);
pair P = midpoint(B--projection(B, C)*A);
pair P = midpoint(projection(B, C)*A--projection(C, A)*B);

pair P = rotate(-30, E)*D;
pair P = rotate(-30, E)*projection(B, C)*A;
pair P = shift((0, 1))*rotate(-30, E)*projection(B, C)*A;
pair P = rotate(-30, E)*extension(A, projection(B, C)*A, C, E);

draw(A--B--C--cycle);
draw(projection(B, C)*A--D);
draw(D--projection(B, C)*A);
draw(projection(B, C)*A--projection(C, A)*B);
draw(circumcircle(A, B, C));
draw(circumcircle(A, extension(A, B, C, D), E));

draw(A--B, blue);
draw(A--B, dashed);
draw(A--B, dashed+blue);
filldraw(A--B--C--cycle, lightgray, blue);
filldraw(A--B--C--cycle, opacity(0.2)+lightgray, dashed+blue);
filldraw(A--B--C--cycle, opacity(0.2)+lightgray, defaultpen);

dot("$A$", A, dir(A));
dot("$B$", B, dir(B));
dot("$C$", C, dir(C));
dot("$P$", P, dir(P));
dot("$P$", P, dir(P));
dot("$P$", P, dir(P));
dot("$P$", P, dir(P));
label("$P_1$", P_1, dir(P_1));
dot("$P_3$", P_3, dir(P_3));
dot(P_4);
label("$P_5$", P_5, dir(P_5));
dot("$P_6$", P_6, plain.S);
dot("$P_7$", P_7, plain.NE);
dot("$P_8$", P_8, 4*plain.E+2*plain.N);
dot("$P_9$", P_9, 1*plain.N+1*plain.SE+1*plain.N);

/* --------------------------------+
| TSQX: by Evan Chen and CJ Quines |
| https://github.com/vEnhance/tsqx |
+----------------------------------+
~triangle A B C

P = (1, 2)
P = foot A B C
P = foot(A, B, C)
P = dir(180)

# comment
P := dir(1, 2) # comment

P_1 ;= foot A B C
P_2 := foot A B C
P_3 dl= foot A B C
P_4 d= foot A B C
P_5 l= foot A B C

P_6 S = (1, 2)
P_7 NE = (1, 2)
P_8 4E2N = (1, 2)
P_9 1N1SE1N = (1, 2)

P := midpoint A--B
P := midpoint (foot A B C)--B
P := midpoint B--(foot A B C)
P := midpoint (foot A B C)--(foot B C A)

P := (rotate -30 E)(D)
P := (rotate -30 E)(foot A B C)
P := (shift (0, 1))(rotate -30 E)(foot A B C)
P := (rotate -30 E)(extension A (foot A B C) C E)

A--B--C--cycle
(foot A B C)--D
D--(foot A B C)
(foot A B C)--(foot B C A)
circumcircle A B C
circumcircle A (extension A B C D) E

A--B / blue
A--B / dashed
A--B / dashed blue
A--B--C--cycle / lightgray / blue
A--B--C--cycle / 0.2 lightgray / dashed blue
A--B--C--cycle / 0.2 lightgray /
*/"""


def test_default_conversion(capsys):
    input_stream = io.StringIO(TEST_INPUT)
    emitter = Emitter(input_stream)
    emitter.emit()
    captured = capsys.readouterr()
    assert captured.out.strip() == TEST_OUTPUT


SPECIAL_CASES = [
    ("P = foot A B C", "pair P = projection(B, C)*A;"),
    ("P = foot A+B C D", "pair P = projection(C, D)*(A+B);"),
    ("P = refl A B C", "pair P = reflect(B, C)*A;"),
    ("P = refl (foot A B C) B C", "pair P = reflect(B, C)*(projection(B, C)*A);"),
    ("P = second O A B", "pair P = -A+2*(projection(A, B)*O);"),
    ("P = reflpoint X Y", "pair P = -X+2*Y;"),
    (
        "S = reflpoint X (foot (circumcenter A X D) X H)",
        "pair S = -X+2*(projection(X, H)*circumcenter(A, X, D));",
    ),
    ("CP O A", "draw(circle(O, abs(A-O)));"),
    ("CR O 2", "draw(circle(O, 2));"),
    (
        "P = IP (CP O A) (circumcircle A B C)",
        "pair P = intersectionpoints((path) circle(O, abs(A-O)), "
        "(path) circumcircle(A, B, C))[0];",
    ),
    (
        "P = OP (CR O 2) (A--B)",
        "pair P = intersectionpoints((path) circle(O, 2), (path) (A--B))[1];",
    ),
    ("P = orthocenter A B C", "pair P = orthocenter(A, B, C);"),
    (
        "S = foot(circumcenter(A, X, D), X, H)",
        "pair S = projection(X, H)*circumcenter(A, X, D);",
    ),
    (
        "P = extension(A, foot(A, B, C), D, midpoint(B--C))",
        "pair P = extension(A, projection(B, C)*A, D, midpoint(B--C));",
    ),
    ("P = f(g(h(A, B), C), D)", "pair P = f(g(h(A, B), C), D);"),
    ("P = f((1, 2), A)", "pair P = f((1, 2), A);"),
    ("(A)--(B)", "draw(A--B);"),
    ("(A)--(B)--cycle", "draw(A--B--cycle);"),
    ("P = midpoint (A)--(B)", "pair P = midpoint(A--B);"),
]


@pytest.mark.parametrize("source,expected", SPECIAL_CASES)
def test_special_functions(source, expected, capsys):
    Emitter(io.StringIO(source), terse=True).emit()
    assert capsys.readouterr().out.splitlines()[0] == expected


@pytest.mark.parametrize(
    "source",
    ["P = foot A B", "P = refl A B C D", "CP O", "P = second O A", "P = reflpoint X"],
)
def test_special_function_arity(source):
    with pytest.raises(SyntaxError):
        Emitter(io.StringIO(source), terse=True).emit()


def test_preamble(capsys):
    Emitter(io.StringIO(""), preamble=True, size="5cm", terse=True).emit()
    out = capsys.readouterr().out
    assert out.startswith("import geometry;\nsize(5cm);\n")
    assert "foot" not in out


SPEC_CASES = [
    ("P = A - B", "pair P = A-B;"),
    ("P = A-B", "pair P = A-B;"),
    ("P = A -B", "pair P = A(-B);"),
    ("P = A + B", "pair P = A+B;"),
    ("P = 2 * A", "pair P = 2*A;"),
    ("P = (A+B)/2", "pair P = (A+B)/2;"),
    ("P = (A)+B", "pair P = A+B;"),
    ("P = 2*(A+B)", "pair P = 2*(A+B);"),
    ("P = -(A+B)", "pair P = -(A+B);"),
    ("P = f(A, B)[0]", "pair P = f(A, B)[0];"),
    ("P = (shift (0, 1)) D", "pair P = shift((0, 1))*D;"),
    ("P = (rotate -30 E) D", "pair P = rotate(-30, E)*D;"),
    ("P = rotate(-30, E)", "pair P = rotate(-30, E);"),
    ("P = f (A)", "pair P = f(A);"),
    ("P = plain.E", "pair P = plain.E;"),
    ("P = .5*A", "pair P = .5*A;"),
    ("P = -X + 2*foot(P, A, B)", "pair P = -X+2*(projection(A, B)*P);"),
    ("P = -X + 2*(foot P A B)", "pair P = -X+2*(projection(A, B)*P);"),
    ("P = 2*foot(P, A, B) - X", "pair P = 2*(projection(A, B)*P)-X;"),
    ("P = 2*((rotate 30 E) D)", "pair P = 2*(rotate(30, E)*D);"),
    ("P = -(foot P A B)", "pair P = -(projection(A, B)*P);"),
    ("P = (foot P A B)*2", "pair P = projection(A, B)*P*2;"),
    ("P = (foot P A B)/2", "pair P = projection(A, B)*P/2;"),
    ("P = A-(second O A B)", "pair P = A-(-A+2*(projection(A, B)*O));"),
    ("P = (rotate -30 E)(foot A B C)", "pair P = rotate(-30, E)*projection(B, C)*A;"),
    ("P = A - (foot P A B)", "pair P = A-projection(A, B)*P;"),
    ("P = plus A B (mult 2 C)", "pair P = (A+B+(2*C));"),
    ("P = midpoint A--B C", "pair P = midpoint(A--B, C);"),
    ('P = f("$x$", A)', 'pair P = f("$x$", A);'),
    ("P' = A'", "pair P_prime = A_prime;"),
    ("  !size(6cm);", "size(6cm);"),
    ("A--B / linewidth(2)", "draw(A--B, linewidth(2));"),
    ("A--B / dashed+blue", "draw(A--B, dashed+blue);"),
    ("(A/2)--B / red", "draw((A/2)--B, red);"),
    ("A--B/2 / red", "draw(A--B/2, red);"),
    ("P = A / 2", "pair P = A/2;"),
    (
        "A--B--C--cycle / 0.2 red /",
        "filldraw(A--B--C--cycle, opacity(0.2)+red, defaultpen);",
    ),
    ("P 1.5R30 = A", "pair P = A;"),
]


@pytest.mark.parametrize("source,expected", SPEC_CASES)
def test_spec(source, expected, capsys):
    Emitter(io.StringIO(source), terse=True).emit()
    assert capsys.readouterr().out.splitlines()[0] == expected


@pytest.mark.parametrize(
    "source,message",
    [
        ("P = -X+2*foot A B C", "only a name or a bracketed group"),
        ("P N2 = A", "invalid label direction"),
        ("P = A^2", "unexpected character"),
        ("P = (A", "unexpected end of line"),
        ("P = A)", "unexpected token"),
        ("A--B / red / blue / green", "at most two"),
        ("A--B /red", "spaces on both sides"),
        ("A--B/ red", "spaces on both sides"),
        ("A\nP = (A", "line 2"),
    ],
)
def test_errors(source, message):
    with pytest.raises(SyntaxError, match=re.escape(message)):
        Emitter(io.StringIO(source), terse=True).emit()
