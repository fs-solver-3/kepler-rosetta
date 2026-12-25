"""Joins the replicate parts (run in parallel: 60 samples each from seeds 1000, 1060, 1120 and 1180)."""
import glob
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
parts = [np.load(p, allow_pickle=True) for p in sorted(glob.glob(os.path.join(HERE, "replicates_part*.npz")))]
np.savez(os.path.join(HERE, "replicates.npz"), res=np.concatenate([p["res"] for p in parts], axis=1), truth=parts[0]["truth"],
         methods=parts[0]["methods"], quantities=parts[0]["quantities"], first_seed=int(parts[0]["first_seed"]))
print(sum(p["res"].shape[1] for p in parts), "replicates")
