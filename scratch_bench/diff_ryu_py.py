# -*- coding: utf-8 -*-
"""Validate Ryu d2d digits + our Python-notation builder against repr()."""
import sys, os, random, math, struct
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'scratch_bench'))
import ryuprobe

random.seed(777)

def rand_bits():
    return struct.unpack('<d', struct.pack('<Q', random.getrandbits(64)))[0]

corpus = []
corpus += [rand_bits() for _ in range(1_500_000)]
corpus += [random.random() * 1e12 for _ in range(300_000)]
corpus += [random.uniform(-1e300, 1e300) for _ in range(300_000)]
for p in range(-324, 309):
    try:
        base = 10.0 ** p
    except OverflowError:
        continue
    if math.isfinite(base) and base != 0.0:
        bb = struct.unpack('<Q', struct.pack('<d', base))[0]
        for _ in range(300):
            bits = (bb + random.randint(-8, 8)) & 0xFFFFFFFFFFFFFFFF
            d = struct.unpack('<d', struct.pack('<Q', bits))[0]
            if math.isfinite(d):
                corpus.append(d)
corpus += [float(i) for i in range(-300000, 300001)]
corpus += [i / 10**random.randint(1, 15) for i in range(300000)]
# decimal-ish literals and classic dtoa stress values
corpus += [0.0, -0.0, 1.0, -1.0, 5e-324, 1e-323, 2.2250738585072014e-308,
           1.7976931348623157e308, sys.float_info.max, sys.float_info.min,
           2.675, 2.6749999999999998, 0.1, 0.3, 0.29999999999999999,
           1e100, 1e-100, 1e15, 1e16, 1e-4, 1e-5, 123456789.123456789,
           9007199254740992.0, 9007199254740993.0, 9007199254740994.0,
           3.141592653589793, 2.718281828459045, 1.4142135623730951,
           0.0001, 0.00001, 100000000000000.0, 1000000000000000.0,
           10000000000000000.0, -0.0001, -1e-5]

def py_style(sign, mant, exp):
    """Build CPython-repr-compatible string from M*10^exp (Ryu d2d output)."""
    D = str(mant)
    L = len(D)
    e = exp + L - 1  # exponent of most significant digit
    neg = '-' if sign else ''
    if -4 <= e < 16:
        # fixed notation
        int_digits = e + 1  # number of digits before decimal point
        if int_digits >= L:
            s = D + '0' * (int_digits - L)
            return neg + s + '.0'
        if int_digits <= 0:
            return neg + '0.' + '0' * (-int_digits) + D
        return neg + D[:int_digits] + '.' + D[int_digits:]
    else:
        if L == 1:
            mant_s = D
        else:
            mant_s = D[0] + '.' + D[1:]
        ae = abs(e)
        exp_s = ('%+03d' % e) if ae < 100 else ('%+d' % e)
        # Python: sign then at least 2 digits, zero padded; %+03d gives e.g. -05, +16, +153
        return neg + mant_s + 'e' + exp_s

mismatches = []
checked = 0
for d in corpus:
    if math.isnan(d) or math.isinf(d):
        continue
    kind, sign, mant, exp = ryuprobe.d2d(d)
    if kind != 0:
        continue  # zero handled separately
    got = py_style(bool(sign), mant, exp)
    want = repr(d)
    checked += 1
    if got != want:
        mismatches.append((d, want, got, mant, exp))

print(f"checked={checked}  mismatches={len(mismatches)}")
for x in mismatches[:60]:
    print("MISMATCH d=%r want=%-26s got=%-26s M=%d E=%d" % x)
