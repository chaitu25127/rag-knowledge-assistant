import ast
import math
import operator

from langchain_core.tools import tool
from pydantic import BaseModel, Field

BINARY_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

FUNCTIONS = {
    "sqrt": math.sqrt,
    "log": math.log,
    "log10": math.log10,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
}

CONSTANTS = {
    "pi": math.pi,
    "e": math.e,
}


def evaluate_node(node):
    if isinstance(node, ast.Expression):
        return evaluate_node(node.body)

    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise ValueError("only numbers are allowed")
        return node.value

    if isinstance(node, ast.BinOp):
        op_type = type(node.op)
        if op_type not in BINARY_OPS:
            raise ValueError("operator not allowed")
        left = evaluate_node(node.left)
        right = evaluate_node(node.right)
        if op_type is ast.Pow and abs(right) > 100:
            raise ValueError("exponent is too large")
        return BINARY_OPS[op_type](left, right)

    if isinstance(node, ast.UnaryOp):
        op_type = type(node.op)
        if op_type not in UNARY_OPS:
            raise ValueError("operator not allowed")
        return UNARY_OPS[op_type](evaluate_node(node.operand))

    if isinstance(node, ast.Name):
        if node.id in CONSTANTS:
            return CONSTANTS[node.id]
        raise ValueError(f"unknown name: {node.id}")

    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in FUNCTIONS:
            raise ValueError("function not allowed")
        if node.keywords:
            raise ValueError("keyword arguments are not allowed")
        args = [evaluate_node(arg) for arg in node.args]
        return FUNCTIONS[node.func.id](*args)

    raise ValueError("unsupported expression")


class CalculatorInput(BaseModel):
    expression: str = Field(
        min_length=1,
        max_length=200,
        description="Math expression using numbers and + - * / ** % sqrt log sin cos etc.",
    )


@tool("calculator", args_schema=CalculatorInput)
def calculator(expression: str) -> str:
    """Calculate a math expression safely."""
    try:
        tree = ast.parse(expression, mode="eval")
        result = evaluate_node(tree)
    except ZeroDivisionError:
        return "Calculation failed: division by zero."
    except Exception as error:
        return f"Calculation failed: {error}"

    if isinstance(result, float) and not math.isfinite(result):
        return "Calculation failed: result is not a finite number."
    if isinstance(result, float) and result.is_integer():
        result = int(result)
    return f"{expression} = {result}"
