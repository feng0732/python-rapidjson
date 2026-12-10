# -*- coding: utf-8 -*-
"""Compare RapidJSON Grisu2 dtoa significant digits vs Python repr."""
import sys, os, random, math, struct
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'scratch_bench'))
import rjfmtprobe

random.seed(2026)

def rand_bits():
    return struct.unpack('<d', struct.pack('<Q', random.getrandbits(64)))[0]

corpus = []
corpus += [rand_bits() for _ in range(1_000_000)]
corpus += [random.random() * 1e12 for _ in range(200_000)]
corpus += [random.uniform(-1e300, 1e300) for _ in range(200_000)]
# near powers of ten and their neighbors
for p in range(-324, 309):
    try:
        base = 10.0 ** p
    except OverflowError:
        continue
    if math.isfinite(base) and base != 0.0:
        base_bits = struct.unpack('<Q', struct.pack('<d', base))[0]
        for _ in range(200):
            bits = (base_bits + random.randint(-5, 5)) & 0xFFFFFFFFFFFFFFFF
            d = struct.unpack('<d', struct.pack('<Q', bits))[0]
            if math.isfinite(d):
                corpus.append(d)
# small integers as doubles and fractions
corpus += [float(i) for i in range(-200000, 200001)]
corpus += [i / 10**random.randint(1, 12) for i in range(200000)]
# famous edge values
corpus += [0.0, -0.0, 1.0, -1.0, 5e-324, 1e-323, 2.2250738585072014e-308,
           1.7976931348623157e308, sys.float_info.max, sys.float_info.min,
           2.675, 2.6749999999999998, 0.1, 0.3, 1e100, 1e-100,
           123456789.123456789, 9007199254740992.0, 9007199254740993.0,
           3.141592653589793, 2.718281828459045, 1.4142135623730951]

def canon(s):
    """Return (sign, digits, exp) with value = sign * int(digits) * 10**exp,
    digits has no leading zeros; trailing zeros kept? we strip them too and
    adjust exp."""
    s = s.strip()
    sign = 1
    if s[0] == '-':
        sign = -1; s = s[1:]
    elif s[0] == '+':
        s = s[1:]
    if s in ('NaN', 'Infinity', 'nan', 'inf', 'infinity'):
        return None
    if 'e' in s or 'E' in s:
        mant, exps = s.replace('E', 'e').split('e')
        exp = int(exps)
    else:
        mant, exp = s, 0
    if '.' in mant:
        a, b = mant.split('.')
        exp -= len(b)
        digits = a + b
    else:
        digits = mant
    digits = digits.lstrip('0')
    if digits == '':
        return (1, '0', 0)
    # strip trailing zeros, bump exp
    tz = len(digits) - len(digits.rstrip('0'))
    digits = digits.rstrip('0') or '0'
    exp += tz
    return (sign, digits, exp)

digit_mismatch = []
notation_only = 0
checked = 0
nonfinite = 0
for d in corpus:
    if math.isnan(d) or math.isinf(d):
        nonfinite += 1
        continue
    checked += 1
    py = repr(d)
    rj = rjfmtprobe.rjdtoa(d).decode()
    cp = canon(py)
    cr = canon(rj)
    if cp != cr:
        digit_mismatch.append((d, py, rj, cp, cr))
    elif py != rj:
        notation_only += 1

print(f"corpus={len(corpus)} checked_finite={checked} nonfinite={nonfinite}")
print(f"digit-sequence mismatches: {len(digit_mismatch)}")
print(f"notation-only differences: {notation_only}")
for x in digit_mismatch[:40]:
    print("DIGITDIFF d=%r py=%-24s rj=%-24s cp=%s cr=%s" % x)
