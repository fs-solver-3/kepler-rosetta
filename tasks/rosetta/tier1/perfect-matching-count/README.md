# perfect-matching-count

Count the perfect matchings of a bipartite graph given by a dense 37×37 0/1
biadjacency matrix, exactly. This number is the permanent of the matrix; the
task asks for it as a single exact integer in `/app/answer.json`.

## Difficulty

The input is synthetic: a dense random 0/1 matrix (generator and seed in
`authoring/provenance/`). Computing the permanent exactly is #P-complete, and
for a dense unstructured matrix there is no known sub-exponential exact
algorithm, so an inclusion-exclusion sweep over 2^37 subsets is unavoidable. The
genuine difficulty is in the algorithmic and numerical choices:

- The natural subset dynamic program over right-vertex sets needs ~2^37 big
  integers of state (on the order of a terabyte) and is infeasible; an
  O(2^n)-time, O(n)-space Ryser evaluation is required instead.
- The exact count exceeds 2^127, so a 64- or 128-bit accumulator silently
  overflows. Exactness needs big integers or modular evaluation plus CRT.
- A pure-Python or single-threaded sweep does not finish in budget; the work
  must be compiled and parallelised.
- Approximate estimators (Godsil–Gutman, JSV FPRAS) are cheap but cannot yield
  the exact integer.

## Reference solution

`solution/solve.sh` emits the exact count, which was computed offline by the
Gray-code Ryser + 3-prime CRT program in `authoring/provenance/perm_ryser.c`
(parallelised with OpenMP) and cross-checked against a direct brute-force
permanent at n = 12 and n = 20. The exact method and its justification are in
`solution/METHODS.md`.

## Verification

`tests/test_outputs.py` reads `/app/answer.json`, validates that `count` is a
single integer, and checks it equals the true permanent sealed in
`tests/truth.json`. The answer is one exact integer, so correctness is exact
equality with no tolerance (one scored check, `test_count`). The three controls
in `solution/controls/` each make a plausible wrong attempt and all score 0: an
approximate estimator (`shortcut`), a reconstruction from too few CRT moduli
(`near-copy`), and the true count off by one (`perturbed`).
