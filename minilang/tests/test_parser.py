"""
Comprehensive parser tests verifying every grammar production, precedence,
associativity, and error reporting with line/column.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from minilang.lexer import Lexer
from minilang.parser import (
    Parser, ParseError,
    Program, Block, FnDecl, VarDecl, If, While, Return, Print,
    Assign, BinaryOp, UnaryOp, Call, IntLit, BoolLit, Var,
    Parameter,
)


def _parse(src: str):
    """Parse source string and return the AST root."""
    tokens = Lexer(src).scan()
    return Parser(tokens).parse()


# ---------------------------------------------------------------------------
# Literals and primary
# ---------------------------------------------------------------------------

def test_int_literal():
    ast = _parse("print(42);")
    assert isinstance(ast.body[0], Print)
    assert isinstance(ast.body[0].expr, IntLit)
    assert ast.body[0].expr.value == 42


def test_bool_literals():
    ast = _parse("print(true); print(false);")
    assert isinstance(ast.body[0].expr, BoolLit) and ast.body[0].expr.value is True
    assert isinstance(ast.body[1].expr, BoolLit) and ast.body[1].expr.value is False


def test_var_reference():
    ast = _parse("print(x);")
    assert isinstance(ast.body[0].expr, Var) and ast.body[0].expr.name == "x"


def test_parenthesized_expr():
    ast = _parse("print((2 + 3));")
    inner = ast.body[0].expr
    assert isinstance(inner, BinaryOp) and inner.op == "+"


# ---------------------------------------------------------------------------
# Arithmetic precedence
# ---------------------------------------------------------------------------

def test_precedence_mul_over_add():
    """2 + 3 * 4 should parse as 2 + (3 * 4)"""
    ast = _parse("print(2 + 3 * 4);")
    expr = ast.body[0].expr
    assert isinstance(expr, BinaryOp) and expr.op == "+"
    assert isinstance(expr.left, IntLit) and expr.left.value == 2
    assert isinstance(expr.right, BinaryOp) and expr.right.op == "*"


def test_precedence_add_over_eq():
    """1 + 2 == 3 should parse as (1 + 2) == 3"""
    ast = _parse("print(1 + 2 == 3);")
    expr = ast.body[0].expr
    assert isinstance(expr, BinaryOp) and expr.op == "=="
    assert isinstance(expr.left, BinaryOp) and expr.left.op == "+"


def test_precedence_compare_over_and():
    """a < b && c > d should parse as (a < b) && (c > d)"""
    ast = _parse("print(a < b && c > d);")
    expr = ast.body[0].expr
    assert isinstance(expr, BinaryOp) and expr.op == "&&"
    assert isinstance(expr.left, BinaryOp) and expr.left.op == "<"


def test_associativity_left():
    """1 - 2 - 3 should parse as (1 - 2) - 3"""
    ast = _parse("print(1 - 2 - 3);")
    expr = ast.body[0].expr
    assert isinstance(expr, BinaryOp) and expr.op == "-"
    assert isinstance(expr.left, BinaryOp) and expr.left.op == "-"


def test_associativity_right_for_assign():
    """a = b = 1 should parse as a = (b = 1)"""
    ast = _parse("a = b = 1;")
    stmt = ast.body[0]
    assert isinstance(stmt, Assign) and stmt.name == "a"
    assert isinstance(stmt.value, Assign) and stmt.value.name == "b"


# ---------------------------------------------------------------------------
# Unary operators
# ---------------------------------------------------------------------------

def test_unary_minus():
    ast = _parse("print(-5);")
    expr = ast.body[0].expr
    assert isinstance(expr, UnaryOp) and expr.op == "-"
    assert isinstance(expr.operand, IntLit) and expr.operand.value == 5


def test_unary_bang():
    ast = _parse("print(!true);")
    expr = ast.body[0].expr
    assert isinstance(expr, UnaryOp) and expr.op == "!"
    assert isinstance(expr.operand, BoolLit)


def test_unary_chained():
    ast = _parse("print(!!false);")
    expr = ast.body[0].expr
    assert isinstance(expr, UnaryOp) and expr.op == "!"
    assert isinstance(expr.operand, UnaryOp) and expr.operand.op == "!"


# ---------------------------------------------------------------------------
# Variable declaration
# ---------------------------------------------------------------------------

def test_var_decl():
    ast = _parse("let x: int = 10;")
    decl = ast.body[0]
    assert isinstance(decl, VarDecl)
    assert decl.name == "x" and decl.type == "int"
    assert isinstance(decl.init, IntLit) and decl.init.value == 10


def test_var_decl_bool():
    ast = _parse("let flag: bool = false;")
    decl = ast.body[0]
    assert decl.name == "flag" and decl.type == "bool"
    assert isinstance(decl.init, BoolLit)


# ---------------------------------------------------------------------------
# Assignment
# ---------------------------------------------------------------------------

def test_assignment():
    ast = _parse("x = 5;")
    stmt = ast.body[0]
    assert isinstance(stmt, Assign) and stmt.name == "x"
    assert isinstance(stmt.value, IntLit) and stmt.value.value == 5


def test_assignment_expr():
    ast = _parse("x = y + 1;")
    stmt = ast.body[0]
    assert isinstance(stmt, Assign) and stmt.name == "x"
    assert isinstance(stmt.value, BinaryOp) and stmt.value.op == "+"


# ---------------------------------------------------------------------------
# Control flow
# ---------------------------------------------------------------------------

def test_if_no_else():
    ast = _parse("if (x < 0) print(x);")
    stmt = ast.body[0]
    assert isinstance(stmt, If)
    assert isinstance(stmt.cond, BinaryOp) and stmt.cond.op == "<"
    assert isinstance(stmt.then_branch, Print)
    assert stmt.else_branch is None


def test_if_with_else():
    ast = _parse("if (x < 0) print(x); else print(0);")
    stmt = ast.body[0]
    assert isinstance(stmt, If)
    assert isinstance(stmt.else_branch, Print)


def test_if_with_block():
    ast = _parse("if (x < 0) { print(x); x = 0; }")
    stmt = ast.body[0]
    assert isinstance(stmt, If)
    assert isinstance(stmt.then_branch, Block)
    assert len(stmt.then_branch.body) == 2


def test_while_loop():
    ast = _parse("while (i <= 10) { i = i + 1; }")
    stmt = ast.body[0]
    assert isinstance(stmt, While)
    assert isinstance(stmt.cond, BinaryOp) and stmt.cond.op == "<="
    assert isinstance(stmt.body, Block)
    assert len(stmt.body.body) == 1


# ---------------------------------------------------------------------------
# Function declaration
# ---------------------------------------------------------------------------

def test_fn_decl_no_params():
    ast = _parse("fun foo(): int { return 1; }")
    decl = ast.body[0]
    assert isinstance(decl, FnDecl)
    assert decl.name == "foo"
    assert decl.return_type == "int"
    assert decl.params == []
    assert isinstance(decl.body, Block)


def test_fn_decl_with_params():
    ast = _parse("fun add(a: int, b: int): int { return a + b; }")
    decl = ast.body[0]
    assert isinstance(decl, FnDecl)
    assert decl.name == "add"
    assert len(decl.params) == 2
    assert decl.params[0] == Parameter(name="a", type="int")
    assert decl.params[1] == Parameter(name="b", type="int")


def test_fn_call_no_args():
    ast = _parse("print(foo());")
    expr = ast.body[0].expr
    assert isinstance(expr, Call) and expr.name == "foo"
    assert expr.args == []


def test_fn_call_with_args():
    ast = _parse("print(add(2, 3));")
    expr = ast.body[0].expr
    assert isinstance(expr, Call) and expr.name == "add"
    assert len(expr.args) == 2
    assert isinstance(expr.args[0], IntLit) and expr.args[0].value == 2
    assert isinstance(expr.args[1], IntLit) and expr.args[1].value == 3


def test_fn_call_in_expr():
    ast = _parse("print(fact(5) + 1);")
    expr = ast.body[0].expr
    assert isinstance(expr, BinaryOp) and expr.op == "+"
    assert isinstance(expr.left, Call) and expr.left.name == "fact"


# ---------------------------------------------------------------------------
# Return / Print
# ---------------------------------------------------------------------------

def test_return_void():
    ast = _parse("return;")
    stmt = ast.body[0]
    assert isinstance(stmt, Return) and stmt.value is None


def test_return_expr():
    ast = _parse("return 42;")
    stmt = ast.body[0]
    assert isinstance(stmt, Return)
    assert isinstance(stmt.value, IntLit) and stmt.value.value == 42


def test_print_int():
    ast = _parse("print(42);")
    stmt = ast.body[0]
    assert isinstance(stmt, Print)
    assert isinstance(stmt.expr, IntLit)


def test_print_expr():
    ast = _parse("print(x + 1);")
    stmt = ast.body[0]
    assert isinstance(stmt.expr, BinaryOp) and stmt.expr.op == "+"


# ---------------------------------------------------------------------------
# Complex programs
# ---------------------------------------------------------------------------

def test_program_with_multiple_stmts():
    ast = _parse("let a: int = 1; let b: int = 2; print(a + b);")
    assert isinstance(ast, Program) and len(ast.body) == 3
    assert isinstance(ast.body[0], VarDecl)
    assert isinstance(ast.body[1], VarDecl)
    assert isinstance(ast.body[2], Print)


def test_nested_blocks():
    ast = _parse("{ { print(1); } }")
    outer = ast.body[0]
    assert isinstance(outer, Block)
    assert len(outer.body) == 1 and isinstance(outer.body[0], Block)


def test_sum1to10_program():
    src = """let i: int = 1;
let sum: int = 0;
while (i <= 10) {
  sum = sum + i;
  i = i + 1;
}
print(sum);"""
    ast = _parse(src)
    assert len(ast.body) == 4
    assert isinstance(ast.body[0], VarDecl)
    assert isinstance(ast.body[1], VarDecl)
    assert isinstance(ast.body[2], While)
    assert isinstance(ast.body[3], Print)


def test_factorial_program():
    src = """fun fact(n: int): int {
  if (n <= 1) return 1;
  return n * fact(n - 1);
}
print(fact(5));"""
    ast = _parse(src)
    assert len(ast.body) == 2
    assert isinstance(ast.body[0], FnDecl)
    assert isinstance(ast.body[1], Print)
    call = ast.body[1].expr
    assert isinstance(call, Call) and call.name == "fact"


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------

def test_unexpected_token():
    try:
        _parse("let x int = 5;")
        assert False, "Should have raised ParseError"
    except ParseError as e:
        assert "Expected ':'" in e.msg
        assert e.token.line >= 1


def test_missing_semicolon():
    try:
        _parse("let x: int = 5")
        assert False, "Should have raised ParseError"
    except ParseError as e:
        assert ";" in e.msg


def test_incomplete_if():
    try:
        _parse("if (x < 0")
        assert False, "Should have raised ParseError"
    except ParseError as e:
        assert ")" in e.msg


def test_expected_expression():
    try:
        _parse("print();")
        assert False, "Should have raised ParseError"
    except ParseError as e:
        assert "Expected expression" in e.msg


if __name__ == "__main__":
    import traceback

    failures = []
    tests = [obj for name, obj in globals().items()
             if name.startswith("test_") and callable(obj)]
    for test in tests:
        try:
            test()
            print(f"  PASS  {test.__name__}")
        except Exception as e:
            print(f"  FAIL  {test.__name__}: {e}")
            failures.append((test.__name__, traceback.format_exc()))

    print(f"\n{'=' * 50}")
    print(f"Results: {len(tests) - len(failures)}/{len(tests)} passed")
    if failures:
        print("\nFailures:")
        for name, trace in failures:
            print(f"\n--- {name} ---\n{trace}")
        sys.exit(1)
    else:
        print("All tests passed!")
