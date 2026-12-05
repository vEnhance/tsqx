# Changelog

## v2.0.0 (December 2026)

Besides refactoring the code immensely, v2.0.0 drops olympiad/cse5.
Several special functions are added instead.

### Breaking changes

- The ugly old special case `-X+2*foot` is now deleted.
  - Almost all of these cases are better handled with new `second` special
    function, as described below.
- The preamble no longer has olympiad/cse5 shims.

### Highlights

v2.0.0 introduces *special functions*
that output code that doesn't rely on olympiad/cse5.
Some of them are reimplementations of old olympiad/cse5 commands:

- The commands `foot`, `IP`, `OP`, `CP`, `CR` are replaced
  with special functions whose output uses only plain Asymptote
  and the built-in `geometry` module.
  For example, `foot A B C` now outputs `projection(B, C)*A`
  (which needs `geometry`),
  and `IP p q` outputs `plain.intersectionpoints(p, q)[0]`.

- New special functions are added:

  - `second O A P` returns the second intersection of line $PA$
    with the circle centered at $O$ through $A$.
  - `refl P A B` for `reflect(A, B)*P`.
  - `reflpoint X M` for `-X+2*M`.

There's a throwaway script [migrate_v2.py](migrate_v2.py) that I used to move
old TSQX and Asymptote code onto the new standard
that could be useful if you have old code to move.
