"""A calculator that can't run code. Python's eval() would run anything the model writes."""

import ast
import math
import operator

from pydantic import BaseModel, Field

from app.agents.tools import Tool, ToolError

OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}
FUNCTIONS = {"round": round, "sqrt": math.sqrt, "abs": abs, "min": min, "max": max}


class CalculatorInput(BaseModel):
    expression: str = Field(
        max_length=200, description='Python arithmetic, such as "2480 * 0.175" or "sqrt(81) + 2"'
    )


def calculate(expression: str) -> str:
    try:
        result = _value(ast.parse(expression.strip(), mode="eval").body)
        # Avoid results like 0.30000000000000004.
        return format(result, ".12g") if isinstance(result, float) else str(result)
    except ZeroDivisionError as error:
        raise ToolError("You can't divide by zero.") from error
    except (SyntaxError, ValueError, TypeError, OverflowError, RecursionError) as error:
        raise ToolError(
            "That isn't valid arithmetic. Use + - * / // % ** and round, sqrt, abs, min or max. "
            "Write 17.5% of 2480 as 2480 * 0.175."
        ) from error


def _value(node: ast.expr) -> int | float:
    """Work out one part of the expression. Anything not listed here is refused."""
    match node:
        case ast.Constant(value=int() | float() as number) if not isinstance(number, bool):
            return number
        case ast.UnaryOp(op=op, operand=operand) if type(op) in OPERATORS:
            return OPERATORS[type(op)](_value(operand))
        case ast.BinOp(left=left, op=ast.Pow(), right=right):
            return _power(_value(left), _value(right))
        case ast.BinOp(left=left, op=op, right=right) if type(op) in OPERATORS:
            return OPERATORS[type(op)](_value(left), _value(right))
        case ast.Call(func=ast.Name(id=name), args=args, keywords=[]) if name in FUNCTIONS:
            return FUNCTIONS[name](*(_value(argument) for argument in args))
    raise ValueError("Unsupported expression")


def _power(base: float, exponent: float) -> int | float:
    # Without a limit, 9**9**9 would freeze the server.
    if abs(base) > 1_000_000 or abs(exponent) > 100:
        raise ValueError("Too large")
    result = base**exponent
    if not math.isfinite(result.real) or result.imag:
        raise ValueError("Not a real number")
    return result.real


async def _run(request: CalculatorInput) -> str:
    return calculate(request.expression)


calculator = Tool(
    name="calculate",
    description="Work out arithmetic exactly. Use it for every calculation, even an easy one.",
    input=CalculatorInput,
    run=_run,
    label=lambda request: f"Calculate {request.expression}",
)
