# Common functions used in Asymptote / TSQX for geometry

## Functions that return pairs

- `dir theta` returns the point on the unit circle theta degrees from 0.
- `midpoint p` returns the midpoint of path p.
- `IP p q` returns the first intersection of paths p and q.
- `OP p q` returns the second intersection of paths p and q.
- `extension A B C D` returns the intersection of the lines AB and CD.
- `foot P A B` returns the foot of the perpendicular from P to line AB.
- `circumcenter A B C`, `orthocenter A B C`, `incenter A B C`, `centroid A B C`.

## Functions that return paths

- `incircle A B C` returns the incircle of triangle ABC.
- `circumcircle A B C` returns the circumcircle of triangle ABC.
- `CP O P` returns the circle with center O passing through P.
- `CR O r` returns the circle with center O and radius r.

## Functions for drawing

These return `void`, so they need to be written as raw Asymptote with `!`,
e.g. `!markrightangle(A, O, B);`.

- `!markangle(A, O, B)` from `markers` (loaded by `geometry`)
- `!markrightangle(A, O, B)` from `geometry`
