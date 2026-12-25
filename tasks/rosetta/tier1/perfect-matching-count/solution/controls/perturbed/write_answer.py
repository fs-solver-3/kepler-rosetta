#!/usr/bin/env python3
"""Write {"count": <int>} to a JSON file. Usage: write_answer.py <value_file> <out_json>.
The value file holds a single integer (the number of perfect matchings)."""
import json
import sys

value = int(open(sys.argv[1]).read().strip())
with open(sys.argv[2], "w") as f:
    json.dump({"count": value}, f)
    f.write("\n")
