import importlib.util
import io
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "migrate_v2", Path(__file__).parent.parent / "scripts" / "migrate_v2.py"
)
assert spec is not None and spec.loader is not None
migrate_v2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(migrate_v2)

ASY_CASES = [
    ("pair E = foot(I, C, A);", "pair E = projection(C, A)*I;"),
    ("pair F = foot(I, A, B); // feet", "pair F = projection(A, B)*I; // feet"),
    ("pair R = -A + 2*foot(A, B, C);", "pair R = reflect(B, C)*A;"),
    ("pair U = 2*foot(A, B, C)-A;", "pair U = reflect(B, C)*A;"),
    (
        "pair S = -X+2*foot(circumcenter(A, X, D), X, H);",
        "pair S = -X+2*(projection(X, H)*circumcenter(A, X, D));",
    ),
    ("pair T = -X+2*foot(O, H, X);", "pair T = -X+2*(projection(X, H)*O);"),
    (
        "pair V = -Y+2*foot(O, A, B);",
        "pair V = -Y+2*(projection(A, B)*O);",
    ),
    (
        "pair W = foot(foot(A, B, C), D, E);",
        "pair W = projection(D, E)*(projection(B, C)*A);",
    ),
    ("pair Z = B-A+2*foot(A, B, C);", "pair Z = B-A+2*(projection(B, C)*A);"),
    ("pair U = -foot(A, B, C);", "pair U = -(projection(B, C)*A);"),
    ("pair W = A-foot(P, B, C);", "pair W = A-projection(B, C)*P;"),
    ("pair R = foot(A, B, C)*2;", "pair R = projection(B, C)*A*2;"),
    ("pair Q = f(A)*foot(A, B, C);", "pair Q = f(A)*(projection(B, C)*A);"),
    (
        "pair Q = shift((0, 1))*rotate(-30, E)*foot(A, B, C);",
        "pair Q = shift((0, 1))*rotate(-30, E)*projection(B, C)*A;",
    ),
    ("draw(CP(O, A));", "draw(circle(O, abs(A-O)));"),
    (
        "pair L = OP(CR(O, 2), A--B);",
        "pair L = intersectionpoints((path) circle(O, 2), (path) (A--B))[1];",
    ),
]

TSQX_CASES = [
    ("!pair E = foot(I, C, A);", "!pair E = projection(C, A)*I;"),
    (
        "S = -X+2*foot (circumcenter A X D) X H",
        "S = second (circumcenter A X D) X H",
    ),
    ("R ;= -A+2*foot A B C # reflect", "R ;= refl A B C # reflect"),
    ("T = -X+2*foot O H X", "T = second O X H"),
    ("V = -Y+2*foot(O, A, B)", "V = reflpoint Y (foot O A B)"),
    (
        "S = -X+2*foot(circumcenter(A, X, D), X, H)",
        "S = second (circumcenter A X D) X H",
    ),
    ("V = -Y+2*foot O A B", "V = reflpoint Y (foot O A B)"),
    ("D = foot A B C", "D = foot A B C"),
    ("K = IP (CP O A) (circumcircle A B C)", "K = IP (CP O A) (circumcircle A B C)"),
    ("the foot of the altitude", "the foot of the altitude"),
]

Mode = migrate_v2.Mode


@pytest.mark.parametrize(
    "mode,old,new",
    [(Mode.ASY, *c) for c in ASY_CASES] + [(Mode.TSQX, *c) for c in TSQX_CASES],
)
def test_migrate_line(mode, old, new):
    assert migrate_v2.migrate_line(old + "\n", mode) == new + "\n"


@pytest.mark.parametrize(
    "mode,line",
    [
        (Mode.ASY, "draw(Line(A, B));"),
        (Mode.ASY, "pair M = foot(A, B,"),
        (Mode.ASY, "pair foot(pair P, pair A, pair B);"),
        (Mode.ASY, "pair foot(pair P, pair A, pair B) { return foot(t.VC); }"),
        (Mode.TSQX, "S = -X+2*foot circumcenter A X D X H"),
        (Mode.TSQX, "P = midpoint (-X+2*foot A B C)--Y"),
        (Mode.TSQX, "the point = -A+2*foot A B C"),
    ],
)
def test_unhandled(mode, line):
    with pytest.raises(migrate_v2.Unhandled):
        migrate_v2.migrate_line(line, mode)


def test_skip_mode_is_untouched():
    line = "pair E = foot(I, C, A);\n"
    assert migrate_v2.migrate_line(line, Mode.SKIP) == line


TEX = r"""The foot of the altitude is D, so foot = -A+2*foot A B C in prose.
Also pair E = foot(I, C, A); in prose; and draw(Line(A, B));
\begin{asy}
pair E = foot(I, C, A);
\end{asy}
More prose: -A+2*foot(A, B, C);
\begin{asydef}
pair R = -A+2*foot(A, B, C);
\end{asydef}
"""


def test_tex_only_touches_asy_environments(tmp_path):
    path = tmp_path / "x.tex"
    path.write_text(TEX)
    report = migrate_v2.Report()
    migrate_v2.migrate_file(path, write=True, roundtrip=False, report=report)
    assert path.read_text() == TEX.replace(
        "\npair E = foot(I, C, A);", "\npair E = projection(C, A)*I;"
    ).replace("\npair R = -A+2*foot(A, B, C);", "\npair R = reflect(B, C)*A;")
    assert report.unhandled == []


def test_tsqx_file(tmp_path):
    path = tmp_path / "x.tsqx"
    path.write_text("R = -A+2*foot A B C\nE = foot(I, C, A)\n")
    report = migrate_v2.Report()
    migrate_v2.migrate_file(path, write=True, roundtrip=False, report=report)
    assert path.read_text() == "R = refl A B C\nE = foot(I, C, A)\n"


def test_migrated_source_matches_migrated_output(tmp_path, capsys):
    from tsqx.emitter import Emitter

    source = "~triangle A B C\nR = refl A B C\nS = second O B C\n"
    Emitter(io.StringIO(source)).emit()
    generated = capsys.readouterr().out
    old = generated.replace("reflect(B, C)*A", "-A+2*foot(A, B, C)").replace(
        "-B+2*projection(B, C)*O", "-B+2*foot(O, B, C)"
    )
    old = old.replace("R = refl A B C", "R = -A+2*foot A B C").replace(
        "S = second O B C", "S = -B+2*foot O B C"
    )
    path = tmp_path / "x.asy"
    path.write_text(old)
    report = migrate_v2.Report()
    migrate_v2.migrate_file(path, write=True, roundtrip=True, report=report)
    assert path.read_text() == generated
    assert report.unhandled == [] and report.roundtrip == []


INDENTED_TEX = r"""\begin{asy}
  size(6cm);
  size(7cm); // big
  pair A = projection(B, C)*D;

  /* --------------------------------+
  | TSQX: by Evan Chen and CJ Quines |
  | https://github.com/vEnhance/tsqx |
  +----------------------------------+
  !size(6cm);
  !size(7cm); // big
  A = foot D B C
  */
\end{asy}
"""


def test_roundtrip_indented_raw_lines(tmp_path):
    path = tmp_path / "x.tex"
    path.write_text(INDENTED_TEX)
    report = migrate_v2.Report()
    migrate_v2.migrate_file(path, write=True, roundtrip=True, report=report)
    assert report.unhandled == [] and report.roundtrip == []
    assert "!size(7cm); // big\n  A = foot D B C" in path.read_text()
