# -*- coding: utf-8 -*-
# :Project:   python-rapidjson -- Regression tests for direct number formatting
# :License:   MIT License
# :Copyright: © 2026 Lele Gaifax
#
# The serializer formats integers that fit 64 bits and all finite floats
# directly in C++, without first building a temporary Python string. These
# tests lock the output to the historical spelling (CPython's repr/str,
# including notation and edge cases), the exception behavior and the
# contract for int/float subclasses.

import enum
import io
import math
import random
import struct
import sys

import pytest

import rapidjson as rj


random.seed(577)


def _random_double():
    return struct.unpack('<d', struct.pack('<Q', random.getrandbits(64)))[0]


FLOAT_EDGE_VALUES = [
    0.0, -0.0, 1.0, -1.0, 1.5, -1.5, 0.1, 0.3,
    1e-4, 1e-5, -1e-4, -1e-5,
    1e15, 1e16, -1e15, -1e16,
    1e100, -1e100, 1e-100, -1e-100,
    5e-324, -5e-324, 1e-323,
    2.2250738585072014e-308,
    1.7976931348623157e308,
    math.inf, -math.inf, math.nan,
    2.675, 2.6749999999999998,
    123456789.123456789,
    2.949293470746272e-05,
    3.206901975669171e-07,
    9007199254740992.0, 9007199254740993.0, 9007199254740994.0,
    sys.float_info.max,
    sys.float_info.min,
]


@pytest.mark.parametrize('value', [d for d in FLOAT_EDGE_VALUES
                                   if math.isfinite(d)])
def test_float_scalar_matches_repr(value):
    assert rj.dumps(value) == repr(value)
    assert rj.Encoder()(value) == repr(value)


def test_float_large_random_batch_matches_repr():
    values = [_random_double() for _ in range(20_000)]
    values += [random.random() * 1e12 for _ in range(5_000)]
    values += [random.uniform(-1e300, 1e300) for _ in range(5_000)]
    values = [d for d in values if math.isfinite(d)]

    expected = '[' + ','.join(repr(d) for d in values) + ']'
    assert rj.dumps(values) == expected

    stream = io.StringIO()
    rj.dump(values, stream)
    assert stream.getvalue() == expected

    binary = io.BytesIO()
    rj.dump(values, binary)
    assert binary.getvalue().decode('utf-8') == expected

    assert rj.Encoder()(values) == expected
    assert rj.dumps(values, ensure_ascii=False) == expected


def test_float_pretty_keeps_number_spelling():
    values = [1.0, -0.0, 0.1, 1e-5, 1e16, 123456789.123456789]
    encoded = rj.dumps(values, indent=2)
    expected = '[\n' + ',\n'.join('  ' + repr(d) for d in values) + '\n]'
    assert encoded == expected


INT_BOUNDARIES = [
    0, 1, -1, 2, 9, 10, 99, 100, 999, 1000, 10**9, 10**18,
    2**31 - 1, 2**31, -2**31, -2**31 - 1,
    2**63 - 1, -2**63, -2**63 - 1,
    2**64 - 1, 2**64, 2**64 + 1, -2**64,
    10**30, 10**50, 10**100, 10**300,
]


@pytest.mark.parametrize('value', INT_BOUNDARIES)
def test_int_scalar_matches_str(value):
    assert rj.dumps(value) == str(value)
    assert rj.Encoder()(value) == str(value)


def test_int_large_random_batch_matches_str():
    values = [random.randint(-10**6, 10**6) for _ in range(10_000)]
    values += [random.randint(-2**63, 2**63 - 1) for _ in range(10_000)]
    values += [random.randint(0, 2**64 - 1) for _ in range(10_000)]
    values += [random.randint(10**100, 10**200) for _ in range(1_000)]
    values += [-random.randint(10**100, 10**200) for _ in range(1_000)]

    expected = '[' + ','.join(str(i) for i in values) + ']'
    assert rj.dumps(values) == expected
    assert rj.Encoder()(values) == expected

    stream = io.StringIO()
    rj.dump(values, stream)
    assert stream.getvalue() == expected


class MyInt(int):
    """An int subclass overriding __repr__: the base value spelling wins."""

    def __repr__(self):
        return 'MY_CUSTOM_INT'


class Color(enum.IntEnum):
    RED = 7
    BLUE = 42


class CustomReprFloat(float):
    """A float subclass with a custom __repr__ (issue #213 contract)."""

    def __repr__(self):
        return f'CustomRepr({super().__repr__()})'


def test_int_subclass_contract():
    assert rj.dumps(MyInt(42)) == '42'
    assert rj.dumps(Color.RED) == '7'
    assert rj.Encoder()(Color.BLUE) == '42'
    assert rj.dumps({'color': Color.RED}) == '{"color":7}'


def test_float_subclass_contract():
    for value in (123.45, 0.1, -0.0, 1e20):
        assert rj.dumps(CustomReprFloat(value)) == repr(value)
        assert rj.Encoder()(CustomReprFloat(value)) == repr(value)


def test_special_float_tokens_and_errors():
    assert rj.dumps(float('nan')) == 'NaN'
    assert rj.dumps(float('inf')) == 'Infinity'
    assert rj.dumps(float('-inf')) == '-Infinity'
    assert rj.dumps([1.0, float('nan'), 2.0]) == '[1.0,NaN,2.0]'

    with pytest.raises(ValueError, match='Out of range float'):
        rj.dumps(float('nan'), allow_nan=False)
    with pytest.raises(ValueError, match='Out of range float'):
        rj.dumps(float('inf'), allow_nan=False)
    with pytest.raises(ValueError):
        rj.dumps(float('nan'), number_mode=None)
    with pytest.raises(ValueError):
        rj.dumps(float('inf'), number_mode=None)

    assert rj.dumps(float('nan'), number_mode=rj.NM_NAN) == 'NaN'


def test_big_int_digit_limit_still_enforced():
    # The >64-bit fallback keeps the historical tp_repr() behavior, including
    # CPython's integer-to-string digit limit (Python 3.11+).
    with pytest.raises(ValueError, match='limit'):
        rj.dumps(10**5000)
    with pytest.raises(ValueError, match='limit'):
        rj.Encoder()(10**5000)


def test_native_number_mode_unchanged():
    # Explicit NM_NATIVE keeps its original behavior (including the inability
    # to serialize integers beyond unsigned 64-bit).
    assert rj.dumps(1234567890123456789, number_mode=rj.NM_NATIVE) == \
        '1234567890123456789'
    assert rj.dumps(123.45, number_mode=rj.NM_NATIVE) == '123.45'
    with pytest.raises(OverflowError):
        rj.dumps(10**100, number_mode=rj.NM_NATIVE)


def test_mixed_nested_structure_matches_stdlib():
    import json as stdjson

    data = {
        'floats': [1.25, -0.0, 1e-5, 1e16, 3.141592653589793],
        'ints': [1, -2, 2**63 - 1, 2**64 - 1, 10**80],
        'nested': [{'a': [1, 2.0, 3]}, (4, 5.5)],
    }
    expected = stdjson.dumps(data, sort_keys=True, separators=(',', ':'))
    assert rj.dumps(data, sort_keys=True) == expected
