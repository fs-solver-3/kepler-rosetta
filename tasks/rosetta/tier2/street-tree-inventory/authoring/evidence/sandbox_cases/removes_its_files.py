"""Removes or replaces every file it was given and ends with exit status 1: the driver must not take that for a storage error."""
import os, sys
os.remove("season/trees.csv")
os.mkfifo("season/trees.csv")
os.remove("season/sample_blocks.csv")
os.mkdir("season/sample_blocks.csv")
os.chmod("season/frame_blocks.csv", 0)
os.remove(sys.argv[0])
os.symlink("/proc/self/mem", sys.argv[0])
sys.exit(1)
