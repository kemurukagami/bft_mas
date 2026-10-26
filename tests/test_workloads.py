from fractions import Fraction
from hashlib import sha256

import pytest

from bft_mas.domain import InputError
from bft_mas.workloads import (
    EXECUTORS, INT64_MAX, INT64_MIN, MAX_OUTPUT_BYTES, MAX_TEXT_OUTPUT_BYTES, MAX_VALUES, RESULT_POLICIES, ExactIntV1,
    SumIntV1, canonical_bytes, digest,
)
from bft_mas.workloads.expressions import ExpressionError, compile_program, evaluate_rational, parse_answer

SUM, POLICY = SumIntV1(), ExactIntV1()


def test_canonical_encoding_is_sorted_and_compact():
    assert canonical_bytes({"values": [3, -1], "a": 0}) == b'{"a":0,"values":[3,-1]}'
    assert digest({"sum": 1}) == sha256(b'{"sum":1}').hexdigest()


def test_sum_accepts_bounds_and_the_empty_list():
    assert SUM.execute(SUM.check_input({"values": []}, "in")) == {"sum": 0}
    assert SUM.execute(SUM.check_input({"values": [INT64_MAX, INT64_MIN]}, "in")) == {"sum": -1}
    assert SUM.check_input({"values": [1] * MAX_VALUES}, "in")


@pytest.mark.parametrize("payload,path", [
    ({"values": [True]}, "in.values[0]"),
    ({"values": [1.0]}, "in.values[0]"),
    ({"values": [INT64_MAX + 1]}, "in.values[0]"),
    ({"values": [INT64_MAX, 1]}, "in.values"),            # the sum must fit too
    ({"values": [1] * (MAX_VALUES + 1)}, "in.values"),
    ({"values": "1,2"}, "in.values"),
    ({"values": [1], "extra": 0}, "in"),
    ([1, 2], "in"),
])
def test_sum_rejects_bad_input(payload, path):
    with pytest.raises(InputError) as error:
        SUM.check_input(payload, "in")
    assert error.value.path == path


def test_policy_accepts_and_canonicalizes():
    output, reason = POLICY.validate(b'{ "sum" : -0 }', digest({"sum": 0}))
    assert reason is None and output.value == {"sum": 0} and output.digest == digest({"sum": 0})


@pytest.mark.parametrize("raw,reason", [
    (b"not json", "MALFORMED_OUTPUT"),
    (b"\xff\xfe", "MALFORMED_OUTPUT"),
    (b'{"sum": 1, "sum": 1}', "MALFORMED_OUTPUT"),        # duplicate keys
    (b'{"sum": NaN}', "MALFORMED_OUTPUT"),
    (b'{"sum": 1.0}', "MALFORMED_OUTPUT"),                 # noncanonical numeric type
    (b'{"sum": 1e3}', "MALFORMED_OUTPUT"),
    (b'{"sum": true}', "INVALID_OUTPUT_SCHEMA"),
    (b'{"sum": "1"}', "INVALID_OUTPUT_SCHEMA"),
    (b'{"sum": 1, "note": 0}', "INVALID_OUTPUT_SCHEMA"),
    (b'{"sum": 9223372036854775808}', "INVALID_OUTPUT_SCHEMA"),
    (b"[1]", "INVALID_OUTPUT_SCHEMA"),
])
def test_policy_rejects_bad_output(raw, reason):
    assert POLICY.validate(raw, POLICY.claim_digest(raw)) == (None, reason)


def test_policy_checks_size_before_parsing_and_the_claimed_digest():
    padded = b'{"sum": 1' + b" " * MAX_OUTPUT_BYTES + b"}"
    assert POLICY.validate(padded, digest({"sum": 1})) == (None, "OUTPUT_TOO_LARGE")
    assert POLICY.validate(b'{"sum":1}', digest({"sum": 2})) == (None, "OUTPUT_DIGEST_MISMATCH")
    assert POLICY.validate(b'{"sum":1}', None) == (None, "OUTPUT_DIGEST_MISMATCH")


def test_claim_digest_falls_back_to_raw_bytes():
    assert POLICY.claim_digest(b'{"sum": 2}') == digest({"sum": 2})
    assert POLICY.claim_digest(b"garbage") == sha256(b"garbage").hexdigest()


# -- restricted expressions (DEC-38) -------------------------------------------------------------

MATH, CODE = EXECUTORS["math-answer-v1"], EXECUTORS["code-function-v1"]
EXACT = RESULT_POLICIES["exact-output-v1"]
CODE_TASK = {"tests": [{"x": 0, "expected": 1}, {"x": 1, "expected": 2}, {"x": 2, "expected": 5}],
             "probes": [5, -3], "solution": "x*x+1"}


def validated(policy, value):
    return policy.validate(canonical_bytes(value), digest(value))


def test_rational_expressions_are_exact():
    assert evaluate_rational("3/4 + 1/6 * (2 - 5)") == Fraction(1, 4)
    assert evaluate_rational("-(7)/-2") == Fraction(7, 2)


@pytest.mark.parametrize("source", ["1/0", "x + 1", "2**3", "abs(-1)", "1.5 + 1", "True + 1", "'a'", "",
                                    "10**18 * 10", "9" * 20, "(" * 300 + "1" + ")" * 300])
def test_rational_expressions_reject_anything_else(source):
    with pytest.raises(ExpressionError):
        evaluate_rational(source)


@pytest.mark.parametrize("text,value", [("1/4", Fraction(1, 4)), (" 2 / 8 ", Fraction(1, 4)), ("0.25", Fraction(1, 4)),
                                        ("-1/-4", Fraction(1, 4)), ("+3", Fraction(3)), ("-0.5", Fraction(-1, 2))])
def test_answers_in_any_exact_form(text, value):
    assert parse_answer(text) == value


@pytest.mark.parametrize("text", ["1.5/2", "1/0", "1e3", "one quarter", "", "1/2/3", 0.25])
def test_answers_that_are_not_exact_numbers(text):
    with pytest.raises(ExpressionError):
        parse_answer(text)


def test_programs_in_the_restricted_language():
    program = compile_program("max(abs(x) // 2, x % 3) + x**2 - min(x, 0, 1)")
    assert [program(x) for x in (-4, 0, 5)] == [22, 0, 27]


@pytest.mark.parametrize("source", ["y + 1", "__import__('os')", "x.real", "[x]", "lambda: 1", "x if x else 1",
                                    "print(x)", "abs(x, 1)", "max(x)", "x / 2", "True", "'s'", "x**9", "x**-1"])
def test_programs_reject_anything_else(source):
    with pytest.raises(ExpressionError):
        compile_program(source)(3)


def test_program_values_are_bounded():
    with pytest.raises(ExpressionError):
        compile_program("x**8 * x**8")(10**3)
    with pytest.raises(ExpressionError):
        compile_program("1 // x")(0)


# -- math and code workloads under exact-output-v1 (DEC-60) ----------------------------------------

def test_math_members_write_the_same_answer_differently_and_do_not_agree():
    payload = {"expression": "3/4 + 1/6 * (2 - 5)"}
    outputs = [MATH.execute(payload, agent) for agent in ("a1", "a2", "a3", "a4")]
    assert len({o["answer"] for o in outputs}) == 4                            # four written forms
    assert len({validated(EXACT, o)[0].digest for o in outputs}) == 4          # so four different votes
    assert all(MATH.correct(o, payload) for o in outputs)
    assert not MATH.correct({"answer": "1/3", "reasoning": ""}, payload)


def test_identical_outputs_agree_whatever_their_spacing():
    payload = {"expression": "3/4 + 1/6 * (2 - 5)"}
    first, again = MATH.execute(payload, "a1"), MATH.execute(payload, "a1")
    assert validated(EXACT, first)[0].digest == validated(EXACT, again)[0].digest
    spaced = b'{ "reasoning" : "%s", "answer" : "%s" }' % (first["reasoning"].encode(), first["answer"].encode())
    output, reason = EXACT.validate(spaced, digest(first))
    assert reason is None and output.digest == digest(first)                    # canonical JSON, not normalization


def test_math_input_is_checked_and_the_policy_does_not_read_the_answer():
    assert MATH.check_input({"expression": "1 + 2"}, "in")
    for payload in ({"expression": "1/0"}, {"expression": "x"}, {"problem": "1"}):
        with pytest.raises(InputError):
            MATH.check_input(payload, "in")
    # Any nonempty object is a valid vote; whether it is right is the harness's question.
    words, reason = validated(EXACT, {"answer": "a quarter", "reasoning": ""})
    assert reason is None and not MATH.correct(words.value, {"expression": "1/4"})
    assert validated(EXACT, {"answer": 0.25, "reasoning": ""}) == (None, "MALFORMED_OUTPUT")      # floats are not canonical


def test_equivalent_programs_written_differently_do_not_agree():
    outputs = [CODE.execute(CODE_TASK, agent) for agent in ("a1", "a2", "a3", "a4")]
    digests = {validated(EXACT, o)[0].digest for o in outputs}
    assert len(digests) == len({o["program"] for o in outputs}) > 1
    assert all(CODE.correct(o, CODE_TASK) for o in outputs)
    # A program that fails a test is still a valid vote: the collector never runs the tests.
    failing, reason = validated(EXACT, {"program": "x*x+2"})
    assert reason is None and not CODE.correct(failing.value, CODE_TASK)


def test_code_correctness_also_checks_inputs_beyond_tests_and_probes():
    # Agrees with the reference on the tests and probes (0, 1, 2, 5, -3) but not on x = 7.
    sneaky = {"program": "x*x+1+x*(x-1)*(x-2)*(x-5)*(x+3)"}
    assert not CODE.correct(sneaky, CODE_TASK)
    assert not CODE.correct({"program": "open('f')"}, CODE_TASK)


def test_code_input_is_checked():
    for payload, path in [(dict(CODE_TASK, solution="x*x"), "in.solution"), (dict(CODE_TASK, tests=[]), "in.tests"),
                          (dict(CODE_TASK, probes=[True]), "in.probes"), (dict(CODE_TASK, solution="y"), "in.solution"),
                          ({"tests": CODE_TASK["tests"]}, "in")]:
        with pytest.raises(InputError) as error:
            CODE.check_input(payload, "in")
        assert error.value.path == path


def test_registry_pairs_and_size_limits():
    assert set(RESULT_POLICIES) == {"exact-int-v1", "exact-output-v1"}
    assert MATH.policies == CODE.policies == {"exact-output-v1"}
    for workload in EXECUTORS.values():
        assert workload.policies <= set(RESULT_POLICIES)
    big = {"answer": "1", "reasoning": "r" * MAX_TEXT_OUTPUT_BYTES}
    assert validated(EXACT, big) == (None, "OUTPUT_TOO_LARGE")
    assert validated(EXACT, {}) == (None, "INVALID_OUTPUT_SCHEMA")
