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
  with special functions with output that depends on the built-in `geometry`.
  For example, `foot A B C` now outputs `projection(B, C) * A`.

- New special functions are added:

  - `second O A P` returns the second intersection of line $PA$
    with the circle centered at $O$ through $A$.
  - New special function `refl P A B` for `reflection(A, B) * P`.
  - New special function `reflpoint X M` for `2 M - X`.

There's a throwaway script <migrate_v2.py> that I used to move
old TSQX and Asymptote code onto the new standard
that could be useful if you have old code to move.
