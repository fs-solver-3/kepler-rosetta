"""Write incomplete analyses: the reference program with one step left out each.

Usage: python3 make_variants.py     (writes variants/*.py)

Each variant is solution/estimate.py after one textual change, so the only difference
from the reference is the step named. They are run with run_seasons.py to show that
the hidden limits reject an analysis that skips the step.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
REF = open(os.path.join(ROOT, "solution", "estimate.py"), encoding="utf-8").read()

VARIANTS = {
    # block faces without an inventory treated as missing at random given the 2005 count
    "no_session_weighting": [("        w = a[idx] * (1.0 - q) ** (-ycount)\n", "        q = 0.0\n        w = a[idx] * (1.0 - q) ** (-ycount)\n")],
    # every not-completed block face taken as a lost session, none as passed over
    "passed_over_as_lost": [("    skipper[np.unique(r_nta[interior & (runs[:, 2] < runs[:, 1])])] = True\n", "")],
    "units_as_entered": [("    unit = diameter_units(sample, t)\n", "    unit = {name: 1.0 for name in diameter_units(sample, t)}\n")],
    "repeat_uploads_kept": [("    t = trees.drop_duplicates().copy()\n", "    t = trees.copy()\n")],
    "size_measure_as_written": [('    for measure in ("trees_2005", "block_faces"):\n', '    for measure in ("trees_2005",):\n')],
    "rating_step_five": [("    step = other.sum() / max((other & rated).sum(), 1)\n", "    step = 5.0\n")],
    # block faces weighted as if drawn at random: no raking of the assigned block faces to the frame
    "drawn_at_random_assumed": [("        a = rake(g[as_nta] * base * keep, as_margins, g * nta_w)\n", "        a = g[as_nta] * base * keep\n")],
    # the same estimates, with a jackknife that takes the final weights as known
    "weights_taken_as_known": [
        ("    theta, q_hat = point(ones, all_in)\n",
         "    theta, q_hat = point(ones, all_in)\n    w_final = weights(ones, all_in)[0]\n\n"
         "    def fixed(g, keep):\n        w = w_final * g[bl_nta] * keep[idx]\n"
         "        live, gone, dbh_sum, dbh_n, large, plane, oak, rated, poor, manh = w @ y\n"
         "        return np.array([live, gone, dbh_sum / dbh_n, large, 100 * poor / rated, plane, manh, 100 * oak / live])\n"),
        ("            reps[i] = point(g, all_in)[0]\n", "            reps[i] = fixed(g, all_in)\n"),
        ("            reps[gi] = point(ones, keep)[0]\n", "            reps[gi] = fixed(ones, keep)\n"),
    ],
    # the reference with its intervals narrowed on the log scale
    "intervals_15_percent_narrower": [("    rel = stats.t.ppf(0.975, np.maximum(dof, 1.0)) * np.sqrt(variance) / theta\n",
                                       "    rel = 0.85 * stats.t.ppf(0.975, np.maximum(dof, 1.0)) * np.sqrt(variance) / theta\n")],
    "intervals_30_percent_narrower": [("    rel = stats.t.ppf(0.975, np.maximum(dof, 1.0)) * np.sqrt(variance) / theta\n",
                                       "    rel = 0.70 * stats.t.ppf(0.975, np.maximum(dof, 1.0)) * np.sqrt(variance) / theta\n")],
}

os.makedirs(os.path.join(HERE, "variants"), exist_ok=True)
for name, changes in VARIANTS.items():
    text = REF
    for old, new in changes:
        assert text.count(old) == 1, (name, old)
        text = text.replace(old, new)
    with open(os.path.join(HERE, "variants", name + ".py"), "w", encoding="utf-8") as fh:
        fh.write(text)
print(len(VARIANTS), "variants written")
