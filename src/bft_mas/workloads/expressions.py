"""Restricted expression languages for the simulated math and code workloads.

Both parse with `ast` and accept only a whitelist of nodes, so no Python code is ever run.
Every intermediate value is bounded, so evaluation cannot blow up.
"""

import ast
from fractions import Fraction
import re

LIMIT = 10**18                 # bound on numerators, denominators, and integer results
MAX_SOURCE = 1024              # characters
MAX_NODES = 200


class ExpressionError(ValueError):
    pass


def _parse(source: str, kind: str) -> ast.Expression:
    if not isinstance(source, str) or not source.strip() or len(source) > MAX_SOURCE:
        raise ExpressionError(f"{kind} must be a nonempty string of at most {MAX_SOURCE} characters")
    try:
        tree = ast.parse(source, mode="eval")
    except (SyntaxError, ValueError, RecursionError) as exc:
        raise ExpressionError(f"{kind} does not parse") from exc
    if sum(1 for _ in ast.walk(tree)) > MAX_NODES:
        raise ExpressionError(f"{kind} has more than {MAX_NODES} syntax nodes")
    return tree


def _bounded_fraction(value: Fraction) -> Fraction:
    if abs(value.numerator) > LIMIT or value.denominator > LIMIT:
        raise ExpressionError("a value exceeds 10^18")
    return value


def evaluate_rational(source: str) -> Fraction:
    """Exact value of an arithmetic expression over integers with + - * / and parentheses."""
    def visit(node):
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return _bounded_fraction(Fraction(node.value))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = visit(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Div):
                if right == 0:
                    raise ExpressionError("division by zero")
                return _bounded_fraction(left / right)
            op = {ast.Add: lambda: left + right, ast.Sub: lambda: left - right, ast.Mult: lambda: left * right}
            return _bounded_fraction(op[type(node.op)]())
        raise ExpressionError(f"unsupported syntax: {type(node).__name__}")
    return visit(_parse(source, "expression"))


ANSWER = re.compile(r"\s*([+-]?\d+(?:\.\d+)?)\s*(?:/\s*([+-]?\d+)\s*)?")


def parse_answer(text: str) -> Fraction:
    """An exact number written as an integer, a finite decimal, or integer/integer."""
    if not isinstance(text, str) or len(text) > 64:
        raise ExpressionError("answer must be a string of at most 64 characters")
    match = ANSWER.fullmatch(text)
    if not match or (match.group(2) is not None and "." in match.group(1)):
        raise ExpressionError("answer must be an integer, a decimal, or integer/integer")
    value = Fraction(match.group(1))
    if match.group(2) is not None:
        if int(match.group(2)) == 0:
            raise ExpressionError("zero denominator")
        value /= int(match.group(2))
    return _bounded_fraction(value)


def canonical_number(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


FUNCTIONS = {"abs": (1, 1), "min": (2, 4), "max": (2, 4)}
INT_OPS = (ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Mod, ast.Pow)


def compile_program(source: str):
    """A function of the integer `x`, written with integers, + - * // % ** (exponent 0 to 8),
    unary minus, parentheses, abs, min, and max. Returns a callable that raises ExpressionError."""
    tree = _parse(source, "program")

    def check(node):
        if isinstance(node, ast.Expression):
            return check(node.body)
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return
        if isinstance(node, ast.Name) and node.id == "x" and isinstance(node.ctx, ast.Load):
            return
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            return check(node.operand)
        if isinstance(node, ast.BinOp) and isinstance(node.op, INT_OPS):
            check(node.left)
            check(node.right)
            return
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FUNCTIONS
                and not node.keywords and FUNCTIONS[node.func.id][0] <= len(node.args) <= FUNCTIONS[node.func.id][1]):
            for arg in node.args:
                check(arg)
            return
        raise ExpressionError(f"unsupported syntax: {type(node).__name__}")

    check(tree)

    def bounded(value: int) -> int:
        if abs(value) > LIMIT:
            raise ExpressionError("a value exceeds 10^18")
        return value

    def run(node, x):
        if isinstance(node, ast.Expression):
            return run(node.body, x)
        if isinstance(node, ast.Constant):
            return bounded(node.value)
        if isinstance(node, ast.Name):
            return x
        if isinstance(node, ast.UnaryOp):
            value = run(node.operand, x)
            return -value if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.Call):
            values = [run(arg, x) for arg in node.args]
            return {"abs": lambda: abs(values[0]), "min": lambda: min(values), "max": lambda: max(values)}[node.func.id]()
        left, right = run(node.left, x), run(node.right, x)
        if isinstance(node.op, (ast.FloorDiv, ast.Mod)) and right == 0:
            raise ExpressionError("division by zero")
        if isinstance(node.op, ast.Pow) and not 0 <= right <= 8:
            raise ExpressionError("exponents must be between 0 and 8")
        op = {ast.Add: lambda: left + right, ast.Sub: lambda: left - right, ast.Mult: lambda: left * right,
              ast.FloorDiv: lambda: left // right, ast.Mod: lambda: left % right, ast.Pow: lambda: left ** right}
        return bounded(op[type(node.op)]())

    return lambda x: run(tree, x)
