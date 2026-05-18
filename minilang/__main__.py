"""
MiniLang CLI — lex and/or parse a MiniLang source file.

Usage:
    python -m minilang <file.ml> [--tokens] [--ast] [--both]

    --tokens   Print the token stream
    --ast      Print the abstract syntax tree
    --both     Print both tokens and AST (default if no flag given)
"""

import sys
import argparse

from .lexer import Lexer, LexerError, TOKEN_NAMES
from .parser import Parser, ParseError, ast_to_string


def print_tokens(tokens) -> None:
    """Pretty-print every token with location."""
    print("=" * 50)
    print("TOKEN STREAM")
    print("=" * 50)
    for tok in tokens:
        extra = f"  value={tok.value!r}" if tok.value is not None else ""
        print(f"  {TOKEN_NAMES[tok.type]:12}  L{tok.line},C{tok.col}  {tok.lexeme!r}{extra}")
    print(f"{'=' * 50}\n  Total: {len(tokens)} tokens\n{'=' * 50}\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="MiniLang lexer & parser")
    parser.add_argument("file", help="MiniLang source file (.ml)")
    parser.add_argument("--tokens", action="store_true",
                        help="Only show token stream")
    parser.add_argument("--ast", action="store_true",
                        help="Only show AST")
    parser.add_argument("--both", action="store_true",
                        help="Show both tokens and AST (default)")
    args = parser.parse_args(argv)

    if not (args.tokens or args.ast):
        args.both = True

    try:
        with open(args.file, "r", encoding="utf-8") as f:
            source = f.read()
    except FileNotFoundError:
        print(f"Error: file not found: {args.file}", file=sys.stderr)
        return 1
    except OSError as e:
        print(f"Error reading {args.file}: {e}", file=sys.stderr)
        return 1

    # --- Lex ---
    lexer = Lexer(source, filename=args.file)
    try:
        tokens = lexer.scan()
    except LexerError as e:
        print(f"\n{e}\n", file=sys.stderr)
        return 1

    if args.tokens or args.both:
        print_tokens(tokens)

    if args.ast or args.both:
        # --- Parse ---
        try:
            parser = Parser(tokens)
            ast = parser.parse()
        except ParseError as e:
            print(f"\n{e}\n", file=sys.stderr)
            return 1

        print("=" * 50)
        print("ABSTRACT SYNTAX TREE")
        print("=" * 50)
        print(ast_to_string(ast))
        print("=" * 50)

    return 0


if __name__ == "__main__":
    sys.exit(main())
