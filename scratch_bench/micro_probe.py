# -*- coding: utf-8 -*-
import sys, os, time, random
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'scratch_bench'))
import fmtprobe

random.seed(3)
N = 300_000
dsets = {
    'random*1e12': [random.random() * 1e12 for _ in range(N)],
    'uniform+-1e300': [random.uniform(-1e300, 1e300) for _ in range(N)],
    'small-decimals': [random.randint(-10**7, 10**7) / 100.0 for _ in range(N)],
}

def bench(label, fn, ds, rounds=15):
    for _ in range(5):
        fn(ds[0])
    best = 1e18
    for _ in range(rounds):
        t0 = time.perf_counter()
        sink = 0
        for d in ds:
            r = fn(d)
            sink += len(r)
        dt = time.perf_counter() - t0
        if dt < best: best = dt
    print(f"  {label:22s} {best*1000:8.2f} ms  {N/best/1e6:6.2f} Mvals/s  (sink={sink})")

for name, ds in dsets.items():
    print(f"== {name}")
    bench('py repr()', lambda d: repr(d).encode(), ds)
    bench('probe.repr_path', fmtprobe.repr_path, ds)
    bench('probe.direct_path', fmtprobe.direct_path, ds)
    bench('probe.direct_buf', fmtprobe.direct_buf, ds)
