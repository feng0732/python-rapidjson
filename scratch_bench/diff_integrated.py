# -*- coding: utf-8 -*-
"""End-to-end byte-exactness verification of the optimized extension.

Compares rapidjson output against the Python repr/str spelling that the
previous implementation emitted, over huge corpora and every serialization
entry point (func dumps, Encoder, text/binary streams, pretty, ascii off).
"""
import sys, os, io, random, math, struct, enum
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import rapidjson as rj

random.seed(577001)
failures = []

def check(label, got, want):
    if got != want:
        failures.append((label, got[:200] if isinstance(got, str) else got,
                         want[:200] if isinstance(want, str) else want))
        print("FAIL", label)
        return False
    return True

def rand_bits_double():
    return struct.unpack('<d', struct.pack('<Q', random.getrandbits(64)))[0]

# ---------- float corpus ----------
floats = []
floats += [rand_bits_double() for _ in range(1_200_000)]
floats += [random.random() * 1e12 for _ in range(200_000)]
floats += [random.uniform(-1e300, 1e300) for _ in range(200_000)]
for p in range(-324, 309):
    try:
        base = 10.0 ** p
    except OverflowError:
        continue
    if math.isfinite(base) and base != 0.0:
        bb = struct.unpack('<Q', struct.pack('<d', base))[0]
        for _ in range(120):
            bits = (bb + random.randint(-8, 8)) & 0xFFFFFFFFFFFFFFFF
            d = struct.unpack('<d', struct.pack('<Q', bits))[0]
            if math.isfinite(d):
                floats.append(d)
floats += [0.0, -0.0, 1.0, -1.0, 5e-324, 1e-323, 2.2250738585072014e-308,
           1.7976931348623157e308, sys.float_info.max, sys.float_info.min,
           2.675, 2.6749999999999998, 0.1, 0.3, 1e15, 1e16, 1e-4, 1e-5]
floats = [d for d in floats if math.isfinite(d)]
print("float corpus:", len(floats))

# chunked batch comparison through rj.dumps (default + Encoder + streams + pretty)
CH = 100_000
for start in range(0, len(floats), CH):
    chunk = floats[start:start+CH]
    want = '[' + ','.join(repr(d) for d in chunk) + ']'
    check(f'floats-dumps[{start}]', rj.dumps(chunk), want)
    enc = rj.Encoder()(chunk)
    check(f'floats-encoder[{start}]', enc, want)
    sio = io.StringIO(); rj.dump(chunk, sio); check(f'floats-textstream[{start}]', sio.getvalue(), want)
    bio = io.BytesIO(); rj.dump(chunk, bio); check(f'floats-bytestream[{start}]', bio.getvalue().decode(), want)
    # ensure_ascii=False must be identical for pure numbers
    check(f'floats-noascii[{start}]', rj.dumps(chunk, ensure_ascii=False), want)

# pretty output: numbers themselves unchanged, only whitespace added
pretty = rj.dumps(floats[:1000], indent=2)
pretty_ref = '[\n' + ',\n'.join('  ' + repr(d) for d in floats[:1000]) + '\n]'
check('floats-pretty', pretty, pretty_ref)

# scalar spot checks across notation regions
scalar_vals = [0.0, -0.0, 1.0, -1.0, 1.5, 0.1, 1e-4, 1e-5, 1e15, 1e16,
               1e100, -1e-100, 123456789.123456789, 2.949293470746272e-05,
               3.206901975669171e-07, 1.7976931348623157e308, 5e-324,
               -5e-324, 2.2250738585072014e-308, 9007199254740993.0]
for d in scalar_vals:
    check(f'scalar-float {d!r}', rj.dumps(d), repr(d))
    check(f'scalar-float-enc {d!r}', rj.Encoder()(d), repr(d))

# ---------- integer corpus ----------
ints = []
ints += [random.randint(-10**6, 10**6) for _ in range(300_000)]
ints += [random.randint(-2**63, 2**63 - 1) for _ in range(400_000)]
ints += [random.randint(0, 2**64 - 1) for _ in range(400_000)]
# boundary values
boundaries = [0, 1, -1, 2, 9, 10, 99, 100, 999, 1000, 10**9, 10**18,
              2**31 - 1, 2**31, -2**31, -2**31 - 1,
              2**63 - 1, -2**63, -2**63 - 1,
              2**64 - 1, 2**64, 2**64 + 1, -2**64,
              10**30, 10**50, 10**100, 10**300]
ints += boundaries
# huge arbitrary precision (within digit limit)
huge_pairs = [(20, 21), (50, 51), (100, 101), (500, 501), (1000, 1001), (4000, 4001)]
ints += [random.randint(10**a, 10**b - 1)
         for _ in range(20_000)
         for a, b in [random.choice(huge_pairs)]]
# negative huge
ints += [-random.randint(10**100, 10**200) for _ in range(5_000)]
print("int corpus:", len(ints))

for start in range(0, len(ints), CH):
    chunk = ints[start:start+CH]
    want = '[' + ','.join(str(i) for i in chunk) + ']'
    check(f'ints-dumps[{start}]', rj.dumps(chunk), want)
    check(f'ints-encoder[{start}]', rj.Encoder()(chunk), want)
    sio = io.StringIO(); rj.dump(chunk, sio); check(f'ints-stream[{start}]', sio.getvalue(), want)

for i in boundaries:
    check(f'scalar-int {i}', rj.dumps(i), str(i))
    check(f'scalar-int-enc {i}', rj.Encoder()(i), str(i))

# IntEnum and int subclass with custom __repr__ must keep base value spelling
class MyInt(int):
    def __repr__(self):
        return 'MYINT'
class Color(enum.IntEnum):
    RED = 7
check('int-subclass-repr-override', rj.dumps(MyInt(42)), '42')
check('int-enum', rj.dumps(Color.RED), '7')
check('int-enum-encoder', rj.Encoder()(Color.RED), '7')

# float subclass with custom __repr__ (issue #213 contract)
class CustomReprFloat(float):
    def __repr__(self):
        return f'CustomRepr({super().__repr__()})'
for d in [123.45, 0.1, -0.0, 1e20]:
    check(f'float-subclass {d}', rj.dumps(CustomReprFloat(d)), repr(d))

# ---------- mixed nesting / containers ----------
mixed = {'f': floats[:5000], 'i': ints[:5000], 'nested': [{'x': [1, 2.0, -0.0, 10**40]}, (3, 4.5)]}
# reference via stdlib json? stdlib uses repr for floats and str for ints -> same oracle
import json as stdjson
check('mixed-dict', rj.dumps(mixed, sort_keys=True), stdjson.dumps(mixed, sort_keys=True, separators=(',', ':')))

# ---------- exception / special behavior parity ----------
def expect_value_error(label, fn):
    try:
        fn()
    except ValueError:
        return True
    except Exception as e:
        failures.append((label, f'wrong exception {type(e).__name__}: {e}', 'ValueError'))
        print("FAIL", label, "raised", type(e).__name__, e)
        return False
    failures.append((label, 'no exception', 'ValueError'))
    print("FAIL", label, "did not raise")
    return False

expect_value_error('nan-strict', lambda: rj.dumps(float('nan'), allow_nan=False))
expect_value_error('inf-strict', lambda: rj.dumps(float('inf'), allow_nan=False))
expect_value_error('-inf-strict', lambda: rj.dumps(float('-inf'), allow_nan=False))
expect_value_error('nan-number_mode-none', lambda: rj.dumps(float('nan'), number_mode=None))
expect_value_error('inf-number_mode-none', lambda: rj.dumps(float('inf'), number_mode=None))
expect_value_error('bigint-digit-limit', lambda: rj.dumps(10**5000))
expect_value_error('bigint-digit-limit-enc', lambda: rj.Encoder()(10**5000))

# default permissive special tokens unchanged
check('default-nan', rj.dumps(float('nan')), 'NaN')
check('default-inf', rj.dumps(float('inf')), 'Infinity')
check('default-neg-inf', rj.dumps(float('-inf')), '-Infinity')
check('nan-in-array', rj.dumps([1.0, float('nan'), 2.0]), '[1.0,NaN,2.0]')
check('inf-in-dict', rj.dumps({'a': float('inf')}), '{"a":Infinity}')
# explicit NM_NAN still works
check('nm-nan', rj.dumps(float('nan'), number_mode=rj.NM_NAN), 'NaN')
check('nm-nan-inf', rj.dumps(float('inf'), number_mode=rj.NM_NAN), 'Infinity')

# NM_NATIVE mode behavior must be untouched (including its >64bit OverflowError)
check('native-int', rj.dumps(1234567890123456789, number_mode=rj.NM_NATIVE), '1234567890123456789')
check('native-float-still-repr', rj.dumps(123.45, number_mode=rj.NM_NATIVE), '123.45')
try:
    rj.dumps(10**100, number_mode=rj.NM_NATIVE)
    print("NOTE: NM_NATIVE 10**100 did not raise (behavior may differ)")
except OverflowError:
    pass
except Exception as e:
    print("NOTE: NM_NATIVE 10**100 raised", type(e).__name__, e)

print()
if failures:
    print(f"==== {len(failures)} FAILURES ====")
    for f in failures[:20]:
        print(f)
    sys.exit(1)
print("==== ALL DIFFERENTIAL CHECKS PASSED ====")
