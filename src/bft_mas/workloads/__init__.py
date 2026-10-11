"""Executable workloads and result policies for the simulator (archive/docs/MILESTONE_2_PLAN.md section 2, and
the extension of DECISIONS DEC-38).

A workload validates a task's input and produces an honest member's output. A result policy
validates a member's raw output and gives it an *agreement key*: members vote for keys, so two
outputs agree when their keys are equal even if their bytes differ.

| Workload | Policies | Honest outputs | Key |
| --- | --- | --- | --- |
| `sum-int-v1` | `exact-int-v1` | identical | the output's digest |
| `math-answer-v1` | `final-answer-v1`, `exact-output-v1` | the same number, written differently | the exact final answer |
| `code-function-v1` | `test-agreement-v1`, `exact-output-v1` | equivalent programs, written differently | behavior on the tests and probes |

`exact-output-v1` is the byte-matching baseline: under it, honest members whose outputs differ
in form cannot agree. The planning examples' `pure-python-v1` / `exact-v1` are declarations only.
"""

from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import json

from bft_mas.domain import InputError
from bft_mas.workloads.expressions import (
    ExpressionError, canonical_number, compile_program, evaluate_rational, parse_answer,
)

INT64_MIN, INT64_MAX = -2**63, 2**63 - 1
MAX_VALUES = 10_000
MAX_OUTPUT_BYTES = 4096            # exact-int-v1
MAX_TEXT_OUTPUT_BYTES = 16384      # the other policies: outputs carry reasoning text or programs
MAX_TESTS = 100


def canonical_bytes(value) -> bytes:
    """UTF-8 JSON with sorted keys, no insignificant whitespace, and no trailing newline."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def digest(value) -> str:
    return sha256(canonical_bytes(value)).hexdigest()


def _int64(value) -> bool:
    return type(value) is int and INT64_MIN <= value <= INT64_MAX


def _variant(agent_id: str, count: int) -> int:
    """Which of a workload's honest output forms a member uses: fixed per agent."""
    return int.from_bytes(sha256(agent_id.encode()).digest()[:4], "big") % count


# -- workloads -----------------------------------------------------------------------------------

class SumIntV1:
    name, category = "sum-int-v1", "arithmetic"
    policies = frozenset({"exact-int-v1"})

    def check_input(self, payload, path: str) -> dict:
        if not isinstance(payload, dict) or set(payload) != {"values"}:
            raise InputError(path, 'expected exactly {"values": [integer, ...]}')
        values = payload["values"]
        if not isinstance(values, list):
            raise InputError(path + ".values", "expected an array")
        if len(values) > MAX_VALUES:
            raise InputError(path + ".values", f"at most {MAX_VALUES} values")
        for i, value in enumerate(values):
            if not _int64(value):
                raise InputError(f"{path}.values[{i}]", "expected a signed 64-bit integer")
        if not _int64(sum(values)):
            raise InputError(path + ".values", "the sum does not fit a signed 64-bit integer")
        return payload

    def execute(self, payload: dict, agent_id: str = "") -> dict:
        return {"sum": sum(payload["values"])}

    def correct(self, value, payload: dict) -> bool:
        """The harness's check of a committed output; never used by the collector."""
        return value == {"sum": sum(payload["values"])}


class MathAnswerV1:
    """Evaluate an arithmetic expression exactly. Honest members agree on the number but write the
    answer and their reasoning differently, as different models would."""
    name, category = "math-answer-v1", "math"
    policies = frozenset({"final-answer-v1", "exact-output-v1"})

    def check_input(self, payload, path: str) -> dict:
        if not isinstance(payload, dict) or set(payload) != {"expression"}:
            raise InputError(path, 'expected exactly {"expression": "<arithmetic>"}')
        try:
            evaluate_rational(payload["expression"])
        except ExpressionError as exc:
            raise InputError(path + ".expression", str(exc)) from exc
        return payload

    def execute(self, payload: dict, agent_id: str = "") -> dict:
        value = evaluate_rational(payload["expression"])
        p, q = value.numerator, value.denominator
        style = _variant(agent_id, 4)
        if style == 1:
            answer = f"{2 * p}/{2 * q}"
        elif style == 2:
            decimal = _terminating_decimal(value)
            answer = decimal if decimal is not None else f"{p} / {q}"
        elif style == 3:
            answer = f"{-p}/{-q}"
        else:
            answer = canonical_number(value)
        return {"answer": answer, "reasoning": f"Evaluated {payload['expression']} exactly (style {style})."}

    def correct(self, value, payload: dict) -> bool:
        try:
            return parse_answer(value["answer"]) == evaluate_rational(payload["expression"])
        except (ExpressionError, KeyError, TypeError):
            return False


def _terminating_decimal(value: Fraction) -> str | None:
    q = value.denominator
    twos = fives = 0
    while q % 2 == 0:
        q, twos = q // 2, twos + 1
    while q % 5 == 0:
        q, fives = q // 5, fives + 1
    if q != 1:
        return None
    places = max(twos, fives)
    scaled = value * 10**places
    sign = "-" if scaled < 0 else ""
    digits = str(abs(scaled.numerator)).rjust(places + 1, "0")
    return sign + (digits if places == 0 else f"{digits[:-places]}.{digits[-places:]}")


class CodeFunctionV1:
    """Write a function of an integer x. `tests` carry expected values and decide validity;
    `probes` have no expected values and only distinguish behaviors. `solution` is the harness's
    reference: simulated honest members rewrite it, and the collector never reads it."""
    name, category = "code-function-v1", "code"
    policies = frozenset({"test-agreement-v1", "exact-output-v1"})

    def check_input(self, payload, path: str) -> dict:
        if not isinstance(payload, dict) or set(payload) != {"tests", "probes", "solution"}:
            raise InputError(path, 'expected exactly {"tests": [...], "probes": [...], "solution": "<program>"}')
        tests, probes = payload["tests"], payload["probes"]
        if not isinstance(tests, list) or not 1 <= len(tests) <= MAX_TESTS:
            raise InputError(path + ".tests", f"expected 1 to {MAX_TESTS} tests")
        for i, test in enumerate(tests):
            if (not isinstance(test, dict) or set(test) != {"x", "expected"}
                    or not _int64(test["x"]) or not _int64(test["expected"])):
                raise InputError(f"{path}.tests[{i}]", 'expected {"x": integer, "expected": integer}')
        if not isinstance(probes, list) or len(probes) > MAX_TESTS or not all(_int64(x) for x in probes):
            raise InputError(path + ".probes", f"expected at most {MAX_TESTS} integers")
        try:
            program = compile_program(payload["solution"])
            if any(program(t["x"]) != t["expected"] for t in tests):
                raise InputError(path + ".solution", "the reference solution fails its own tests")
        except ExpressionError as exc:
            raise InputError(path + ".solution", str(exc)) from exc
        return payload

    def execute(self, payload: dict, agent_id: str = "") -> dict:
        s = payload["solution"]
        forms = (s, f"({s})", f"({s})+0", f"1*({s})", f"({s})-0*x")
        return {"program": forms[_variant(agent_id, len(forms))]}

    def correct(self, value, payload: dict) -> bool:
        """Same values as the reference on the tests, the probes, and x from -20 to 20."""
        inputs = [t["x"] for t in payload["tests"]] + list(payload["probes"]) + list(range(-20, 21))
        try:
            program, reference = compile_program(value["program"]), compile_program(payload["solution"])
            return all(program(x) == reference(x) for x in inputs)
        except (ExpressionError, KeyError, TypeError):
            return False


# -- result policies -----------------------------------------------------------------------------

@dataclass(frozen=True)
class ValidatedOutput:
    value: dict
    digest: str          # of the canonical output: integrity of what was sent
    key: str             # what members vote for


class _Rejected(ValueError):
    pass


def _no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise _Rejected("duplicate key")
        result[key] = value
    return result


def _reject(token):
    raise _Rejected(f"noncanonical number: {token}")


def _strict_json(raw: bytes):
    """Parse strictly (no duplicate keys, floats, or NaN), or raise _Rejected."""
    try:
        return json.loads(raw.decode(), object_pairs_hook=_no_duplicates, parse_float=_reject, parse_constant=_reject)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError) as exc:
        raise _Rejected(str(exc)) from exc


class _Policy:
    """Size limit, strict JSON, schema check, and digest check, in that order; then the key."""
    name = ""
    max_bytes = MAX_TEXT_OUTPUT_BYTES

    def validate(self, raw: bytes, claimed_digest, payload: dict | None = None) -> tuple[ValidatedOutput | None, str | None]:
        if len(raw) > self.max_bytes:
            return None, "OUTPUT_TOO_LARGE"           # checked before parsing
        try:
            value = _strict_json(raw)
        except _Rejected:
            return None, "MALFORMED_OUTPUT"
        if not self.schema(value):
            return None, "INVALID_OUTPUT_SCHEMA"
        recomputed = digest(value)
        if claimed_digest != recomputed:
            return None, "OUTPUT_DIGEST_MISMATCH"
        key, reason = self.key(value, payload)
        if reason is not None:
            return None, reason
        return ValidatedOutput(value, recomputed, key), None

    def claim_digest(self, raw: bytes) -> str:
        """The digest an honest sender would claim for raw output: of its canonical form when it
        parses strictly, otherwise of the raw bytes."""
        try:
            return digest(_strict_json(raw))
        except _Rejected:
            return sha256(raw).hexdigest()

    def schema(self, value) -> bool:
        raise NotImplementedError

    def key(self, value: dict, payload) -> tuple[str | None, str | None]:
        return digest(value), None


class ExactIntV1(_Policy):
    """Structure and evidence checks only: the collector never recomputes the workload."""
    name, max_bytes = "exact-int-v1", MAX_OUTPUT_BYTES

    def schema(self, value) -> bool:
        return isinstance(value, dict) and set(value) == {"sum"} and _int64(value["sum"])


class ExactOutputV1(_Policy):
    """Byte matching of the canonical output: the baseline that nondeterministic outputs defeat."""
    name = "exact-output-v1"

    def schema(self, value) -> bool:
        return isinstance(value, dict) and bool(value)


class FinalAnswerV1(_Policy):
    """`{"answer": "<number>", "reasoning": "<text>"}`; members agree on the exact number."""
    name = "final-answer-v1"

    def schema(self, value) -> bool:
        return (isinstance(value, dict) and set(value) == {"answer", "reasoning"}
                and isinstance(value["answer"], str) and isinstance(value["reasoning"], str))

    def key(self, value, payload):
        try:
            return digest({"answer": canonical_number(parse_answer(value["answer"]))}), None
        except ExpressionError:
            return None, "UNPARSEABLE_ANSWER"


class TestAgreementV1(_Policy):
    """`{"program": "<expression in x>"}`. A program that fails a test is not a vote; members agree
    when their programs give the same values on every test and probe input."""
    name = "test-agreement-v1"
    __test__ = False             # not a pytest test class

    def schema(self, value) -> bool:
        return isinstance(value, dict) and set(value) == {"program"} and isinstance(value["program"], str)

    def key(self, value, payload):
        try:
            program = compile_program(value["program"])
            results = [program(test["x"]) for test in payload["tests"]]
            if any(r != test["expected"] for r, test in zip(results, payload["tests"])):
                return None, "FAILED_TESTS"
            results += [program(x) for x in payload["probes"]]
        except ExpressionError:
            return None, "INVALID_PROGRAM"
        return digest({"behavior": results}), None


EXECUTORS = {w.name: w for w in (SumIntV1(), MathAnswerV1(), CodeFunctionV1())}
RESULT_POLICIES = {p.name: p for p in (ExactIntV1(), ExactOutputV1(), FinalAnswerV1(), TestAgreementV1())}
