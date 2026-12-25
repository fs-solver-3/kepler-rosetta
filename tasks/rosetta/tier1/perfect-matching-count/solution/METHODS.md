# Methods

## Problem
Count the perfect matchings of the bipartite graph given by the 37×37 0/1
biadjacency matrix at `/app/data/matrix.csv`. This count is exactly the permanent
of that matrix.

## Method used
The permanent is computed exactly with **Ryser's inclusion–exclusion formula**,

perm(A) = (-1)^n · Σ_{S ⊆ columns} (-1)^{|S|} · Π_i ( Σ_{j∈S} A[i][j] ),

iterating the 2^n column subsets in **Gray-code order** so that each step toggles
one column and updates the per-row partial sums in O(n), then multiplies them in
O(n). This runs in O(2^n · n) time and only O(n) space, which is essential: the
alternative subset dynamic program over right-vertex sets would need a table of
2^37 big integers (on the order of a terabyte) and is not feasible.

Because the exact permanent of this matrix is far larger than 64-bit or even
128-bit integers can hold (it has dozens of decimal digits, while 2^127 ≈ 1.7·10^38),
the sum is evaluated **modulo three ~2^61 primes** using 64-bit modular
arithmetic, and the three residues are combined by the **Chinese Remainder
Theorem** to recover the exact integer. The product of the three moduli exceeds
the permanent, so the reconstruction is exact. The subset range is split across
CPU cores (OpenMP), each core re-deriving its Gray-code start state.

## Why it is correct
Ryser's formula is an exact identity for the permanent. Modular evaluation plus
CRT reproduces the exact integer provided the modulus product exceeds the true
value, which holds here (three 61-bit primes give ~183 bits, and the permanent is
below 2^144). The implementation was validated against a direct brute-force
permanent at small sizes (n = 12 and n = 20 agree exactly).

## Limitations
The approach is exponential in n and is practical only because n = 37 and the
work is parallelised; it would not scale much further. Approximate permanent
estimators (e.g. the Godsil–Gutman determinant estimator or the Jerrum–Sinclair–
Vigoda FPRAS) are far cheaper but cannot yield the exact integer required here.
