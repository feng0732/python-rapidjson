# -*- coding: utf-8 -*-
"""Microbench: repr(float) vs direct PyOS_double_to_string via ctypes."""
import sys, os, time, random, ctypes

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

random.seed(1)
N = 200_000
data = [random.random() * 1e12 for _ in range(N)]
data_full = [random.uniform(-1e300, 1e300) for _ in range(N)]

lib = ctypes.CDLL(None)
lib.PyOS_double_to_string.restype = ctypes.c_char_p
lib.PyOS_double_to_string.argtypes = [ctypes.c_double, ctypes.c_char, ctypes.c_int,
                                      ctypes.c_int, ctypes.POINTER(ctypes.c_int)]
lib.PyMem_Free.argtypes = [ctypes.c_void_p]

# c_char_p return gives a copy; to free the ORIGINAL buffer we need the pointer.
lib.PyOS_double_to_string.restype = ctypes.c_void_p

def c_repr(d):
    p = lib.PyOS_double_to_string(d, ord('r'), 0, 0x02, None)
    s = ctypes.string_at(p)
    lib.PyMem_Free(p)
    return s.decode()

# correctness
mism = 0
for d in data + data_full:
    a = repr(d)
    b = c_repr(d)
    if a != b:
        mism += 1
        if mism <= 10:
            print("MISMATCH", repr(d), a, b)
print("mismatches:", mism, "of", 2*N)

def bench(label, fn, ds, rounds=10):
    for _ in range(3):
        fn(ds[0])
    best = 1e9
    for _ in range(rounds):
        t0 = time.perf_counter()
        acc = 0
        for d in ds:
            acc += len(fn(d))
        dt = time.perf_counter() - t0
        best = min(best, dt)
    print(f"{label:28s} {best*1000:8.2f} ms  {N/best/1e6:6.2f} M/s")
    return best

for name, ds in [('random*1e12', data), ('uniform+-1e300', data_full)]:
    print(f"--- {name}")
    bench('python repr()', repr, ds)
    bench('ctypes PyOS_*', c_repr, ds)
    # also raw call without string_at/decode? measure call+free only
    def c_raw(d):
        p = lib.PyOS_double_to_string(d, ord('r'), 0, 0x02, None)
        lib.PyMem_Free(p)
    bench('ctypes call+free only', c_raw, ds)
