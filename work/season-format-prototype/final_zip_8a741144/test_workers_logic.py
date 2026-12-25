"""Exercise _workers() from the shipped verifier against made-up CPU reports."""
import ast, sys, types

src = open(sys.argv[1]).read()
tree = ast.parse(src)
fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_workers")
code = compile(ast.Module([fn], []), "workers", "exec")

def run(affinity, files):
    class FakePath:
        def __init__(self, p): self.p = p
        def read_text(self):
            if self.p not in files: raise FileNotFoundError(self.p)
            v = files[self.p]
            if isinstance(v, Exception): raise v
            return v
    fake_os = types.SimpleNamespace(sched_getaffinity=lambda pid: set(range(affinity)))
    ns = {"os": fake_os, "Path": FakePath, "MAX_WORKERS": 4}
    exec(code, ns)
    return ns["_workers"]()

V2 = "/sys/fs/cgroup/cpu.max"; Q1 = "/sys/fs/cgroup/cpu/cpu.cfs_quota_us"; P1 = "/sys/fs/cgroup/cpu/cpu.cfs_period_us"
cases = [
    ("v2 quota 4 CPUs, host 4 cores", 4, {V2: "400000 100000\n"}, 2),
    ("v2 quota 4 CPUs, host 64 cores", 64, {V2: "400000 100000\n"}, 2),
    ("v2 quota 8 CPUs, host 64 cores", 64, {V2: "800000 100000\n"}, 4),
    ("v2 quota 16 CPUs, host 64 cores", 64, {V2: "1600000 100000\n"}, 4),
    ("v2 quota 2 CPUs, host 64 cores", 64, {V2: "200000 100000\n"}, 1),
    ("v2 quota 1.5 CPUs", 8, {V2: "150000 100000\n"}, 1),
    ("v2 quota 1 CPU", 8, {V2: "100000 100000\n"}, 1),
    ("v2 no quota, 4 visible CPUs", 4, {V2: "max 100000\n"}, 2),
    ("v2 no quota, 2 visible CPUs", 2, {V2: "max 100000\n"}, 1),
    ("v2 no quota, 1 visible CPU", 1, {V2: "max 100000\n"}, 1),
    ("v2 no quota, 64 visible CPUs", 64, {V2: "max 100000\n"}, 4),
    ("v1 quota 4 CPUs", 16, {Q1: "400000\n", P1: "100000\n"}, 2),
    ("v1 no quota", 4, {Q1: "-1\n", P1: "100000\n"}, 2),
    ("v1 quota 2 CPUs", 16, {Q1: "200000\n", P1: "100000\n"}, 1),
    ("no cgroup files, 4 visible CPUs", 4, {}, 2),
    ("no cgroup files, 3 visible CPUs", 3, {}, 1),
    ("v2 unreadable (permission), 8 visible", 8, {V2: PermissionError("x")}, 4),
    ("v2 empty file, 4 visible", 4, {V2: ""}, 2),
    ("v2 garbage, 4 visible", 4, {V2: "abc def\n"}, 2),
    ("v2 zero period, 4 visible", 4, {V2: "400000 0\n"}, 2),
    ("v2 garbage, v1 quota 2 CPUs", 8, {V2: "x", Q1: "200000", P1: "100000"}, 1),
]
bad = 0
for label, aff, files, want in cases:
    got = run(aff, files)
    flag = "ok " if got == want else "BAD"
    bad += got != want
    print(f"{flag} {label}: {got} at a time (expected {want})")
print("cases", len(cases), "unexpected", bad)
