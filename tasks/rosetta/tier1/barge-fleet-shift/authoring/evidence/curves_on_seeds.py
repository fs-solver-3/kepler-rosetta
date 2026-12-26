"""The last group of alternatives.py on independent records of the same six sites.

    python3 curves_on_seeds.py <noise seed> [<noise seed> ...]
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "provenance"))
from generate import write
from truth import key

for seed in map(int, sys.argv[1:]):
    with tempfile.TemporaryDirectory() as d:
        write(Path(d, "data"), seed)
        cases, _, rate, _ = key(Path(d, "data"), copies=200)
        Path(d, "key.json").write_text(json.dumps({c["case"]: float(x) for c, x in zip(cases, rate)}))
        r = subprocess.run([sys.executable, str(HERE / "alternatives.py"), str(Path(d, "data")), str(Path(d, "key.json")), "curves"], capture_output=True, text=True, check=True)
    for line in r.stdout.splitlines():
        if line.startswith("  "):
            print(f"seed {seed}{line}", flush=True)
