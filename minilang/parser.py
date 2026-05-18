"""
MiniLang Parser — recursive-descent parser with full AST generation.

Builds an Abstract Syntax Tree from a token stream produced by the lexer,
following the MiniLang BNF grammar exactly (see spec section 3).

AST node taxonomy (matches spec precisely):
  Leaf nodes:
    IntLit(value)          — integer literal
    BoolLit(value)         — boolean literal
    Var(name)              — variable reference
  Internal nodes:
    BinaryOp(op, left, right)
    UnaryOp(op, operand)
    Call(name, args)
    If(cond, then_branch, else_branch=None)
    While(cond, body)
    VarDecl(name, type, init)
    Assign(name, value)
    Return(value=None)
    Print(expr)
  Container nodes:
    Program(body)
    Block(body)
    FnDecl(name, params, return_type, body)

Where "params" is a list of Parameter(name, type) objects.

Precedence is encoded in the recursive call chain (Grammar level 1 – 9).
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional

from .lexer import Token, TokenType, LexerError, TOKEN_NAMES


# ---------------------------------------------------------------------------
# AST nodes
# ---------------------------------------------------------------------------

@dataclass
class ASTNode:
    """Base class for all AST nodes."""
    pass


# --- Leaf nodes -----------------------------------------------------------

@dataclass
class IntLit(ASTNode):
    value: int


@dataclass
class BoolLit(ASTNode):
    value: bool


@dataclass
class Var(ASTNode):
    name: str


# --- Internal nodes -------------------------------------------------------

@dataclass
class BinaryOp(ASTNode):
    op: str              # '+', '-', '*', '/', '<', '<=', '>', '>=', '==', '!=', '&&', '||'
    left: ASTNode
    right: ASTNode


@dataclass
class UnaryOp(ASTNode):
    op: str              # '-' or '!'
    operand: ASTNode


@dataclass
class Call(ASTNode):
    name: str
    args: list[ASTNode] = field(default_factory=list)


@dataclass
class If(ASTNode):
    cond: ASTNode
    then_branch: ASTNode
    else_branch: Optional[ASTNode] = None


@dataclass
class While(ASTNode):
    cond: ASTNode
    body: ASTNode


@dataclass
class VarDecl(ASTNode):
    name: str
    type: str           # 'int' or 'bool'
    init: ASTNode


@dataclass
class Assign(ASTNode):
    name: str
    value: ASTNode


@dataclass
class Return(ASTNode):
    value: Optional[ASTNode] = None


@dataclass
class Print(ASTNode):
    expr: ASTNode


# --- Container nodes ------------------------------------------------------

@dataclass
class Parameter:
    """Function parameter — name + type string."""
    name: str
    type: str           # 'int' or 'bool'


@dataclass
class Program(ASTNode):
    body: list[ASTNode] = field(default_factory=list)


@dataclass
class Block(ASTNode):
    body: list[ASTNode] = field(default_factory=list)


@dataclass
class FnDecl(ASTNode):
    name: str
    return_type: str        # 'int' or 'bool'
    body: ASTNode
    params: list[Parameter] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

class ParseError(Exception):
    """Raised when tokens do not match the grammar."""
    def __init__(self, message: str, token: Token) -> None:
        super().__init__(message)
        self.msg = message
        self.token = token

    def __str__(self) -> str:
        return (f"Parse error at line {self.token.line}, col {self.token.col}: "
                f"{self.msg} (got {TOKEN_NAMES[self.token.type]})"
                if self.token else f"Parse error: {self.msg}")


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------

class Parser:
    """Recursive-descent parser for MiniLang.

    Grammar (copied verbatim from spec):
        program      = (fnDecl | stmt)*
        fnDecl       = 'fun' IDENT '(' params? ')' ':' type block
        params       = param (',' param)*
        param        = IDENT ':' type
        varDecl      = 'let' IDENT ':' type '=' expr ';'
        type         = 'int' | 'bool'
        block        = '{' stmt* '}'
        stmt         = varDecl
                     | block
                     | 'if' '(' expr ')' stmt ('else' stmt)?
                     | 'while' '(' expr ')' stmt
                     | 'return' expr? ';'
                     | 'print' '(' expr ')' ';'
                     | expr ';'
        expr         = assign
        assign       = IDENT '=' assign | logicOr
        logicOr      = logicAnd ('||' logicAnd)*
        logicAnd     = equality  ('&&' equality)*
        equality     = compare   (('==' | '!=') compare)*
        compare      = term      (('<' | '<=' | '>' | '>=') term)*
        term         = factor    (('+' | '-') factor)*
        factor       = unary     (('*' | '/') unary)*
        unary        = ('-' | '!')? call
        call         = primary ('(' args? ')' )*
        args         = expr (',' expr)*
        primary      = NUMBER | 'true' | 'false' | IDENT | '(' expr ')'
    """

    def __init__(self, tokens: list[Token]) -> None:
        self.tokens = tokens
        self.current = 0
        self._ast_str_cache: dict[int, str] = {}

    # ----------------------------------------------------------------------
    # helpers
    # ----------------------------------------------------------------------

    def _peek(self) -> Token:
        if self.current >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[self.current]

    def _previous(self) -> Token:
        return self.tokens[self.current - 1]

    def _advance(self) -> Token:
        if self.current < len(self.tokens):
            self.current += 1
        return self._previous()

    def _match(self, *types: TokenType) -> bool:
        if self._peek().type in types:
            self._advance()
            return True
        return False

    def _consume(self, expected: TokenType, message: str) -> Token:
        if self._peek().type == expected:
            return self._advance()
        raise ParseError(message, self._peek())

    def _eof(self) -> bool:
        return self._peek().type == TokenType.EOF

    # ----------------------------------------------------------------------
    # public entry point
    # ----------------------------------------------------------------------

    def parse(self) -> Program:
        """Parse the entire token stream and return the root Program node."""
        declarations: list[ASTNode] = []
        while not self._eof():
            if self._match(TokenType.FUN):
                declarations.append(self._parse_fn_decl())
            else:
                declarations.append(self._parse_stmt())
        return Program(body=declarations)

    # ----------------------------------------------------------------------
    # declarations
    # ----------------------------------------------------------------------

    def _parse_fn_decl(self) -> FnDecl:
        """fnDecl = 'fun' IDENT '(' params? ')' ':' type block
        (FUN has already been consumed by caller)."""
        name_tok = self._consume(TokenType.IDENT,
                                 "Expected function name after 'fun'")
        name = name_tok.lexeme

        self._consume(TokenType.LPAREN, "Expected '(' after function name")
        params: list[Parameter] = []
        if self._peek().type != TokenType.RPAREN:
            params = self._parse_params()
        self._consume(TokenType.RPAREN, "Expected ')' after parameters")

        self._consume(TokenType.COLON, "Expected ':' before return type")
        if self._peek().type == TokenType.INT:
            self._advance()
            return_type = "int"
        elif self._peek().type == TokenType.BOOL:
            self._advance()
            return_type = "bool"
        else:
            raise ParseError("Expected return type 'int' or 'bool'", self._peek())

        body = self._parse_block()
        return FnDecl(name=name, params=params, return_type=return_type, body=body)

    def _parse_params(self) -> list[Parameter]:
        params: list[Parameter] = []
        while True:
            name_tok = self._consume(TokenType.IDENT,
                                     "Expected parameter name")
            self._consume(TokenType.COLON, "Expected ':' after parameter name")
            if self._peek().type == TokenType.INT:
                self._advance()
                ptype = "int"
            elif self._peek().type == TokenType.BOOL:
                self._advance()
                ptype = "bool"
            else:
                raise ParseError("Expected type 'int' or 'bool'", self._peek())
            params.append(Parameter(name=name_tok.lexeme, type=ptype))
            if not self._match(TokenType.COMMA):
                break
        return params

    # ----------------------------------------------------------------------
    # statements
    # ----------------------------------------------------------------------

    def _parse_stmt(self) -> ASTNode:
        """stmt dispatch: varDecl | block | if | while | return | print | expr ';'"""
        if self._match(TokenType.LET):
            return self._parse_var_decl()
        if self._match(TokenType.LBRACE):
            return self._parse_block_body()
        if self._match(TokenType.IF):
            return self._parse_if_stmt()
        if self._match(TokenType.WHILE):
            return self._parse_while_stmt()
        if self._match(TokenType.RETURN):
            return self._parse_return_stmt()
        if self._match(TokenType.PRINT):
            return self._parse_print_stmt()
        return self._parse_expr_stmt()

    def _parse_var_decl(self) -> VarDecl:
        """varDecl = 'let' IDENT ':' type '=' expr ';'
        (LET already consumed)."""
        name_tok = self._consume(TokenType.IDENT,
                                 "Expected variable name after 'let'")
        self._consume(TokenType.COLON, "Expected ':' after variable name")
        if self._peek().type == TokenType.INT:
            self._advance()
            vtype = "int"
        elif self._peek().type == TokenType.BOOL:
            self._advance()
            vtype = "bool"
        else:
            raise ParseError("Expected type 'int' or 'bool'", self._peek())
        self._consume(TokenType.EQ, "Expected '=' after type in variable declaration")
        init = self._parse_expr()
        self._consume(TokenType.SEMI, "Expected ';' after variable declaration")
        return VarDecl(name=name_tok.lexeme, type=vtype, init=init)

    def _parse_block(self) -> Block:
        """block = '{' stmt* '}'  — expects current token to be LBRACE."""
        self._consume(TokenType.LBRACE, "Expected '{' to begin block")
        return self._parse_block_body()

    def _parse_block_body(self) -> Block:
        """Parse stmt* until matching '}' (LBRACE already consumed)."""
        body: list[ASTNode] = []
        while not self._match(TokenType.RBRACE) and not self._eof():
            body.append(self._parse_stmt())
        return Block(body=body)

    def _parse_if_stmt(self) -> If:
        """if = 'if' '(' expr ')' stmt ('else' stmt)?
        (IF already consumed)."""
        self._consume(TokenType.LPAREN, "Expected '(' after 'if'")
        cond = self._parse_expr()
        self._consume(TokenType.RPAREN, "Expected ')' after 'if' condition")
        then_branch = self._parse_stmt()
        else_branch: Optional[ASTNode] = None
        if self._match(TokenType.ELSE):
            else_branch = self._parse_stmt()
        return If(cond=cond, then_branch=then_branch, else_branch=else_branch)

    def _parse_while_stmt(self) -> While:
        """while = 'while' '(' expr ')' stmt
        (WHILE already consumed)."""
        self._consume(TokenType.LPAREN, "Expected '(' after 'while'")
        cond = self._parse_expr()
        self._consume(TokenType.RPAREN, "Expected ')' after 'while' condition")
        body = self._parse_stmt()
        return While(cond=cond, body=body)

    def _parse_return_stmt(self) -> Return:
        """return = 'return' expr? ';'
        (RETURN already consumed)."""
        value: Optional[ASTNode] = None
        if self._peek().type != TokenType.SEMI:
            value = self._parse_expr()
        self._consume(TokenType.SEMI, "Expected ';' after return statement")
        return Return(value=value)

    def _parse_print_stmt(self) -> Print:
        """print = 'print' '(' expr ')' ';'
        (PRINT already consumed)."""
        self._consume(TokenType.LPAREN, "Expected '(' after 'print'")
        expr = self._parse_expr()
        self._consume(TokenType.RPAREN, "Expected ')' after print expression")
        self._consume(TokenType.SEMI, "Expected ';' after print statement")
        return Print(expr=expr)

    def _parse_expr_stmt(self) -> ASTNode:
        """expr ';' — expression statement (usually assignment side-effect)."""
        expr = self._parse_expr()
        self._consume(TokenType.SEMI, "Expected ';' after expression statement")
        return expr

    # ----------------------------------------------------------------------
    # expressions — precedence climbing via recursive descent
    # ----------------------------------------------------------------------

    def _parse_expr(self) -> ASTNode:
        return self._parse_assign()

    def _parse_assign(self) -> ASTNode:
        """assign = IDENT '=' assign | logicOr
        Right-associative."""
        if self._peek().type == TokenType.IDENT:
            # Lookahead: is next token '=' ?
            if self.current + 1 < len(self.tokens) and self.tokens[self.current + 1].type == TokenType.EQ:
                name_tok = self._advance()   # IDENT
                self._advance()               # '='
                value = self._parse_assign()
                return Assign(name=name_tok.lexeme, value=value)
        return self._parse_logic_or()

    def _parse_logic_or(self) -> ASTNode:
        """logicOr = logicAnd ('||' logicAnd)*"""
        node = self._parse_logic_and()
        while self._match(TokenType.OR):
            right = self._parse_logic_and()
            node = BinaryOp(op="||", left=node, right=right)
        return node

    def _parse_logic_and(self) -> ASTNode:
        """logicAnd = equality ('&&' equality)*"""
        node = self._parse_equality()
        while self._match(TokenType.AND):
            right = self._parse_equality()
            node = BinaryOp(op="&&", left=node, right=right)
        return node

    def _parse_equality(self) -> ASTNode:
        """equality = compare (('==' | '!=') compare)*"""
        node = self._parse_compare()
        while True:
            if self._match(TokenType.EQEQ):
                right = self._parse_compare()
                node = BinaryOp(op="==", left=node, right=right)
            elif self._match(TokenType.BANGEQ):
                right = self._parse_compare()
                node = BinaryOp(op="!=", left=node, right=right)
            else:
                break
        return node

    def _parse_compare(self) -> ASTNode:
        """compare = term (('<' | '<=' | '>' | '>=') term)*"""
        node = self._parse_term()
        while True:
            if self._match(TokenType.LT):
                right = self._parse_term()
                node = BinaryOp(op="<", left=node, right=right)
            elif self._match(TokenType.LE):
                right = self._parse_term()
                node = BinaryOp(op="<=", left=node, right=right)
            elif self._match(TokenType.GT):
                right = self._parse_term()
                node = BinaryOp(op=">", left=node, right=right)
            elif self._match(TokenType.GE):
                right = self._parse_term()
                node = BinaryOp(op=">=", left=node, right=right)
            else:
                break
        return node

    def _parse_term(self) -> ASTNode:
        """term = factor (('+' | '-') factor)*"""
        node = self._parse_factor()
        while True:
            if self._match(TokenType.PLUS):
                right = self._parse_factor()
                node = BinaryOp(op="+", left=node, right=right)
            elif self._match(TokenType.MINUS):
                right = self._parse_factor()
                node = BinaryOp(op="-", left=node, right=right)
            else:
                break
        return node

    def _parse_factor(self) -> ASTNode:
        """factor = unary (('*' | '/') unary)*"""
        node = self._parse_unary()
        while True:
            if self._match(TokenType.STAR):
                right = self._parse_unary()
                node = BinaryOp(op="*", left=node, right=right)
            elif self._match(TokenType.SLASH):
                right = self._parse_unary()
                node = BinaryOp(op="/", left=node, right=right)
            else:
                break
        return node

    def _parse_unary(self) -> ASTNode:
        """unary = ('-' | '!')? call"""
        if self._match(TokenType.MINUS):
            return UnaryOp(op="-", operand=self._parse_unary())
        if self._match(TokenType.BANG):
            return UnaryOp(op="!", operand=self._parse_unary())
        return self._parse_call()

    def _parse_call(self) -> ASTNode:
        """call = primary ('(' args? ')')*"""
        node = self._parse_primary()
        while self._match(TokenType.LPAREN):
            args: list[ASTNode] = []
            if self._peek().type != TokenType.RPAREN:
                args = self._parse_args()
            self._consume(TokenType.RPAREN, "Expected ')' after arguments")
            if isinstance(node, Var):
                node = Call(name=node.name, args=args)
            else:
                raise ParseError(
                    "Can only call functions by name", self._previous())
        return node

    def _parse_args(self) -> list[ASTNode]:
        """args = expr (',' expr)*"""
        args: list[ASTNode] = []
        while True:
            args.append(self._parse_expr())
            if not self._match(TokenType.COMMA):
                break
        return args

    def _parse_primary(self) -> ASTNode:
        """primary = NUMBER | 'true' | 'false' | IDENT | '(' expr ')'"""
        if self._match(TokenType.NUMBER):
            return IntLit(value=self._previous().value)
        if self._match(TokenType.TRUE):
            return BoolLit(value=True)
        if self._match(TokenType.FALSE):
            return BoolLit(value=False)
        if self._match(TokenType.IDENT):
            return Var(name=self._previous().lexeme)
        if self._match(TokenType.LPAREN):
            expr = self._parse_expr()
            self._consume(TokenType.RPAREN, "Expected ')' after expression")
            return expr
        raise ParseError("Expected expression", self._peek())


# ---------------------------------------------------------------------------
# Helper to print AST nicely
# ---------------------------------------------------------------------------

def ast_to_string(node: ASTNode, indent: int = 0) -> str:
    """Return a human-readable indented representation of an AST."""
    prefix = "  " * indent

    if isinstance(node, IntLit):
        return f"{prefix}IntLit({node.value})"
    if isinstance(node, BoolLit):
        return f"{prefix}BoolLit({node.value})"
    if isinstance(node, Var):
        return f"{prefix}Var({node.name})"
    if isinstance(node, BinaryOp):
        s = f"{prefix}BinaryOp({node.op})\n"
        s += ast_to_string(node.left, indent + 1) + "\n"
        s += ast_to_string(node.right, indent + 1)
        return s
    if isinstance(node, UnaryOp):
        s = f"{prefix}UnaryOp({node.op})\n"
        s += ast_to_string(node.operand, indent + 1)
        return s
    if isinstance(node, Call):
        s = f"{prefix}Call({node.name})"
        for arg in node.args:
            s += "\n" + ast_to_string(arg, indent + 1)
        return s
    if isinstance(node, If):
        s = f"{prefix}If"
        s += "\n" + ast_to_string(node.cond, indent + 1)
        s += "\n" + ast_to_string(node.then_branch, indent + 1)
        if node.else_branch:
            s += "\n" + ast_to_string(node.else_branch, indent + 1)
        return s
    if isinstance(node, While):
        s = f"{prefix}While"
        s += "\n" + ast_to_string(node.cond, indent + 1)
        s += "\n" + ast_to_string(node.body, indent + 1)
        return s
    if isinstance(node, VarDecl):
        s = f"{prefix}VarDecl({node.name}, {node.type})"
        s += "\n" + ast_to_string(node.init, indent + 1)
        return s
    if isinstance(node, Assign):
        s = f"{prefix}Assign({node.name})"
        s += "\n" + ast_to_string(node.value, indent + 1)
        return s
    if isinstance(node, Return):
        s = f"{prefix}Return"
        if node.value:
            s += "\n" + ast_to_string(node.value, indent + 1)
        return s
    if isinstance(node, Print):
        s = f"{prefix}Print"
        s += "\n" + ast_to_string(node.expr, indent + 1)
        return s
    if isinstance(node, Program):
        s = f"{prefix}Program"
        for child in node.body:
            s += "\n" + ast_to_string(child, indent + 1)
        return s
    if isinstance(node, Block):
        s = f"{prefix}Block"
        for child in node.body:
            s += "\n" + ast_to_string(child, indent + 1)
        return s
    if isinstance(node, FnDecl):
        params_str = ", ".join(f"{p.name}:{p.type}" for p in node.params)
        s = f"{prefix}FnDecl({node.name}({params_str}) -> {node.return_type})"
        s += "\n" + ast_to_string(node.body, indent + 1)
        return s

    return f"{prefix}Unknown({node.__class__.__name__})"
