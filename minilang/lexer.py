"""
MiniLang Lexer — complete token scanner implementing the full MiniLang spec.

Spec alignment:
  - All 35 token types (keywords, two-char ops, single-char ops/punct,
    pattern-matched IDENT/NUMBER, synthetic EOF).
  - Maximal-munch for two-character operators.
  - Line/column tracking for every token.
  - Whitespace + comments (// and /* */) discarded.
  - Meaningful error messages with source position.

Token types (35 total):
  Keywords (11): LET, FUN, RETURN, IF, ELSE, WHILE, PRINT, INT, BOOL, TRUE, FALSE
  Two-char ops  (6): EQEQ, BANGEQ, LE, GE, AND, OR
  Single-char ops+punct (15): PLUS, MINUS, STAR, SLASH, LT, GT, EQ, BANG,
                                LPAREN, RPAREN, LBRACE, RBRACE, COLON, SEMI, COMMA
  Pattern-matched (2): IDENT, NUMBER
  Synthetic (1): EOF
"""

from enum import IntEnum, auto
from dataclasses import dataclass
from typing import Optional


class TokenType(IntEnum):
    """Every token type the lexer produces.  Total = 35."""
    # Keywords
    LET = auto()
    FUN = auto()
    RETURN = auto()
    IF = auto()
    ELSE = auto()
    WHILE = auto()
    PRINT = auto()
    INT = auto()
    BOOL = auto()
    TRUE = auto()
    FALSE = auto()

    # Two-character operators (matched before single-char)
    EQEQ = auto()
    BANGEQ = auto()
    LE = auto()
    GE = auto()
    AND = auto()
    OR = auto()

    # Single-character operators & punctuation
    PLUS = auto()
    MINUS = auto()
    STAR = auto()
    SLASH = auto()
    LT = auto()
    GT = auto()
    EQ = auto()
    BANG = auto()
    LPAREN = auto()
    RPAREN = auto()
    LBRACE = auto()
    RBRACE = auto()
    COLON = auto()
    SEMI = auto()
    COMMA = auto()

    # Pattern-matched tokens
    IDENT = auto()
    NUMBER = auto()

    # Synthetic
    EOF = auto()


KEYWORDS: dict[str, TokenType] = {
    "let": TokenType.LET,
    "fun": TokenType.FUN,
    "return": TokenType.RETURN,
    "if": TokenType.IF,
    "else": TokenType.ELSE,
    "while": TokenType.WHILE,
    "print": TokenType.PRINT,
    "int": TokenType.INT,
    "bool": TokenType.BOOL,
    "true": TokenType.TRUE,
    "false": TokenType.FALSE,
}

# Lexeme text for operators/punctuation useful for error display.
TOKEN_NAMES = {v: k for k, v in TokenType.__members__.items()}

TWO_CHAR_OPS: dict[str, TokenType] = {
    "==": TokenType.EQEQ,
    "!=": TokenType.BANGEQ,
    "<=": TokenType.LE,
    ">=": TokenType.GE,
    "&&": TokenType.AND,
    "||": TokenType.OR,
}

ONE_CHAR_OPS: dict[str, TokenType] = {
    "+": TokenType.PLUS,
    "-": TokenType.MINUS,
    "*": TokenType.STAR,
    "/": TokenType.SLASH,
    "<": TokenType.LT,
    ">": TokenType.GT,
    "=": TokenType.EQ,
    "!": TokenType.BANG,
    "(": TokenType.LPAREN,
    ")": TokenType.RPAREN,
    "{": TokenType.LBRACE,
    "}": TokenType.RBRACE,
    ":": TokenType.COLON,
    ";": TokenType.SEMI,
    ",": TokenType.COMMA,
}


@dataclass(frozen=True, slots=True)
class Token:
    """A single lexical token with source-location metadata."""
    type: TokenType
    lexeme: str
    value: Optional[str | int]  # IDENT name or NUMBER value (also stored in lexeme)
    line: int
    col: int

    def __repr__(self) -> str:
        extra = f" value={self.value!r}" if self.value is not None else ""
        return (f"Token({TOKEN_NAMES[self.type]}, {self.lexeme!r},"
                f" line={self.line}, col={self.col}{extra})")


class LexerError(Exception):
    """Raised when the scanner encounters an unrecognised character
    or unterminated block comment.  Carries line/col for error reporting."""
    def __init__(self, message: str, line: int, col: int) -> None:
        super().__init__(message)
        self.line = line
        self.col = col
        self.msg = message

    def __str__(self) -> str:
        return f"Lexer error at line {self.line}, col {self.col}: {self.msg}"


class Lexer:
    """MiniLang lexer: transforms raw source text into a token stream."""

    def __init__(self, source: str, *, filename: str = "<source>") -> None:
        self.source = source
        self.filename = filename
        self.tokens: list[Token] = []
        self.start = 0          # start index of the current token
        self.current = 0        # current index being scanned
        self.line = 1
        self.col = 1
        self._start_col = 1     # column at token start

    # ------------------------------------------------------------------
    # public API
    # ------------------------------------------------------------------

    def scan(self) -> list[Token]:
        """Scan the entire source and return the list of tokens
        (including a trailing EOF token)."""
        while not self._end():
            self.start = self.current
            self._start_col = self.col
            self._scan_token()
        self.tokens.append(Token(
            TokenType.EOF, "", None, self.line, self.col))
        return self.tokens

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------

    def _end(self) -> bool:
        return self.current >= len(self.source)

    def _peek(self) -> str:
        return "\0" if self._end() else self.source[self.current]

    def _peek_next(self) -> str:
        return "\0" if self.current + 1 >= len(self.source) else self.source[self.current + 1]

    def _advance(self) -> str:
        ch = self.source[self.current]
        self.current += 1
        self.col += 1
        if ch == "\n":
            self.line += 1
            self.col = 1
        return ch

    def _match(self, expected: str) -> bool:
        if self._end() or self.source[self.current] != expected:
            return False
        self.current += 1
        self.col += 1
        if expected == "\n":
            self.line += 1
            self.col = 1
        return True

    def _add_token(self, kind: TokenType, *, value: Optional[str | int] = None) -> None:
        text = self.source[self.start:self.current]
        self.tokens.append(Token(kind, text, value, self.line, self._start_col))

    # ------------------------------------------------------------------
    # main dispatch
    # ------------------------------------------------------------------

    def _scan_token(self) -> None:
        ch = self._advance()

        # Whitespace (inc. newlines tracked in _advance)
        if ch in " \t\r":
            return
        if ch == "\n":
            return

        # Comments — handle before falling through to operators so that
        # a leading '/' consumed for // or /* does not become a SLASH.
        if ch == "/":
            if self._peek() == "/":
                self._line_comment()
                return
            if self._peek() == "*":
                self._block_comment()
                return

        # Two-character operators (maximal munch)
        two = ch + self._peek()
        if two in TWO_CHAR_OPS:
            self._advance()                     # consume 2nd char
            self._add_token(TWO_CHAR_OPS[two])
            return

        # Single-character operators / punctuation
        if ch in ONE_CHAR_OPS:
            self._add_token(ONE_CHAR_OPS[ch])
            return

        # Identifier / keyword
        if ch.isalpha() or ch == "_":
            self._identifier()
            return

        # Number literal
        if ch.isdigit():
            self._number()
            return

        raise LexerError(f"Unexpected character {ch!r}", self.line, self._start_col)

    # ------------------------------------------------------------------
    # specific scanners
    # ------------------------------------------------------------------

    def _identifier(self) -> None:
        while self._peek().isalnum() or self._peek() == "_":
            self._advance()
        text = self.source[self.start:self.current]
        kind = KEYWORDS.get(text, TokenType.IDENT)
        self._add_token(kind, value=text if kind == TokenType.IDENT else None)

    def _number(self) -> None:
        while self._peek().isdigit():
            self._advance()
        text = self.source[self.start:self.current]
        self._add_token(TokenType.NUMBER, value=int(text))

    def _line_comment(self) -> None:
        # consume second '/'
        self._advance()
        while self._peek() not in ("\n", "\0"):
            self._advance()
        # newline is the next token's business

    def _block_comment(self) -> None:
        # consume '*'
        self._advance()
        depth = 1
        while depth > 0:
            if self._end():
                raise LexerError(
                    "Unterminated block comment (reached EOF)",
                    self.line, self.col,
                )
            ch = self._advance()
            if ch == "/" and self._peek() == "*":
                self._advance()
                depth += 1
            elif ch == "*" and self._peek() == "/":
                self._advance()
                depth -= 1
            # _advance already increments line/col so nesting is safe
