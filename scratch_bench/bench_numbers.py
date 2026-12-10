# -*- coding: utf-8 -*-
"""Baseline / after benchmark for number serialization throughput.

Run with: python3 -I scratch_bench/bench_numbers.py
(or without -I but we add repo root to sys.path explicitly)
"""
import sys, os, time, random, math, statistics

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import rapidjson as rj
import json as stdjson
try:
    import orjson
except ImportError:
    orjson = None

random.seed(577)
N = 200_000

# ---- datasets -----------------------------------------------------------
floats_random = [random.random() * 1e12 for _ in range(N)]
floats_full = [random.uniform(-1e300, 1e300) for _ in range(N)]
floats_simple = [float(random.randint(-10_000_000, 10_000_000)) / 100.0 for _ in range(N)]
floats_pi_like = [math.pi * (i % 1000) / 7.0 for i in range(N)]
floats_extremes = ([sys.float_info.max, sys.float_info.min, -sys.float_info.max,
                   1e-323, 5e-324, 2.2250738585072014e-308, 1.7976931348623157e308,
                   1.0, 0.0, -0.0, 1e100, 1e-100, 123456789.123456789] * (N // 13 + 1))[:N]

ints_small = [random.randint(-10**6, 10**6) for _ in range(N)]
ints_64 = [random.randint(-2**63, 2**63 - 1) for _ in range(N)]
ints_u64 = [random.randint(0, 2**64 - 1) for _ in range(N)]
ints_huge = [random.randint(0, 10**random.choice([30, 50, 100, 200])) for _ in range(N)]
ints_mixed = [random.choice([random.randint(-100, 100),
                              random.randint(-2**63, 2**63-1),
                              random.randint(0, 2**64-1),
                              random.randint(0, 10**300)]) for _ in range(N)]

DATASETS = {
    'floats_random': floats_random,
    'floats_full': floats_full,
    'floats_simple': floats_simple,
    'floats_pi_like': floats_pi_like,
    'floats_extremes': floats_extremes,
    'ints_small': ints_small,
    'ints_64': ints_64,
    'ints_u64': ints_u64,
    'ints_huge': ints_huge,
    'ints_mixed': ints_mixed,
}


def time_fn(fn, data, rounds=7, warmup=2):
    for _ in range(warmup):
        fn(data)
    times = []
    out = None
    for _ in range(rounds):
        t0 = time.perf_counter()
        out = fn(data)
        t1 = time.perf_counter()
        times.append(t1 - t0)
    return min(times), statistics.median(times), out


def throughput(n, bytes_out, secs):
    return n / secs, bytes_out / secs


def main():
    print(f"python={sys.version.split()[0]}  rapidjson={getattr(rj, '__version__', '?')}")
    if orjson:
        print(f"orjson={orjson.__version__}")
    print(f"N={N} per dataset\n")

    for name, data in DATASETS.items():
        expected_default = rj.dumps(data)  # current installed (baseline or patched)
        exp_bytes = len(expected_default.encode('utf-8'))

        results = []
        # rapidjson default (the path we optimize)
        mn, med, out = time_fn(rj.dumps, data)
        assert out == expected_default, f"rj.dumps mismatch after? {name}"
        results.append(('rj-default', mn, med, len(out)))

        # rapidjson NM_NATIVE (only relevant for ints; floats still repr? check)
        try:
            native_dumps = lambda d: rj.dumps(d, number_mode=rj.NM_NATIVE)
            mn2, med2, out2 = time_fn(native_dumps, data)
            tag = 'DIFF' if out2 != expected_default else ''
            results.append(('rj-NM_NATIVE', mn2, med2, len(out2), tag))
        except Exception as e:
            results.append(('rj-NM_NATIVE', float('nan'), float('nan'), -1,
                           f'ERR {type(e).__name__}: {e}'))

        # stdlib json
        mn3, med3, out3 = time_fn(stdjson.dumps, data)
        results.append(('stdlib-json', mn3, med3, len(out3)))

        if orjson:
            try:
                mn4, med4, out4b = time_fn(lambda d: orjson.dumps(d).decode(), data)
                results.append(('orjson', mn4, med4, len(out4b)))
            except Exception as e:
                results.append(('orjson', float('nan'), float('nan'), -1,
                                 f'ERR {type(e).__name__}: {e}'))

        print(f"== {name}  (output {exp_bytes/1e6:.2f} MB)")
        base_min = results[0][1]
        for r in results:
            label = r[0]
            mn, med, ln = r[1], r[2], r[3]
            extra = f"  [{r[4]}]" if len(r) > 4 else ""
            ops, mb = throughput(N, ln, mn)
            print(f"   {label:14s} min={mn*1000:8.2f}ms  med={med*1000:8.2f}ms"
                  f"  {ops/1e6:7.2f}M val/s  {mb/1e6:7.1f} MB/s"
                  f"  speedup_vs_rj={base_min/mn:5.2f}x{extra}")
        print()


if __name__ == '__main__':
    main()
