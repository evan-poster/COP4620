"""
Comprehensive lexer tests verifying all 35 token types, maximal munch,
whitespace handling, comments, and error reporting.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from minilang.lexer import Lexer, TokenType, LexerError


def _tokens(source: str):
    """Shortcut to get token list (excluding EOF)."""
    tokens = Lexer(source).scan()
    return [t for t in tokens if t.type != TokenType.EOF]


def test_empty():
    tokens = Lexer("").scan()
    assert len(tokens) == 1 and tokens[0].type == TokenType.EOF


def test_whitespace_only():
    tokens = Lexer("   \n\t\r\n  ").scan()
    assert len(tokens) == 1 and tokens[0].type == TokenType.EOF


def test_all_keywords():
    src = "let fun return if else while print int bool true false"
    toks = _tokens(src)
    expected = [
        TokenType.LET, TokenType.FUN, TokenType.RETURN,
        TokenType.IF, TokenType.ELSE, TokenType.WHILE,
        TokenType.PRINT, TokenType.INT, TokenType.BOOL,
        TokenType.TRUE, TokenType.FALSE,
    ]
    assert [t.type for t in toks] == expected


def test_two_char_ops():
    src = "== != <= >= && ||"
    toks = _tokens(src)
    expected = [
        TokenType.EQEQ, TokenType.BANGEQ, TokenType.LE,
        TokenType.GE, TokenType.AND, TokenType.OR,
    ]
    assert [t.type for t in toks] == expected


def test_single_char_ops_and_punct():
    src = "+ - * / < > = ! ( ) { } : ; ,"
    toks = _tokens(src)
    expected = [
        TokenType.PLUS, TokenType.MINUS, TokenType.STAR, TokenType.SLASH,
        TokenType.LT, TokenType.GT, TokenType.EQ, TokenType.BANG,
        TokenType.LPAREN, TokenType.RPAREN,
        TokenType.LBRACE, TokenType.RBRACE,
        TokenType.COLON, TokenType.SEMI, TokenType.COMMA,
    ]
    assert [t.type for t in toks] == expected


def test_identifiers():
    src = "x counter1 my_var _leading UnderScore"
    toks = _tokens(src)
    assert [t.type for t in toks] == [TokenType.IDENT] * 5
    assert [t.lexeme for t in toks] == [
        "x", "counter1", "my_var", "_leading", "UnderScore"
    ]


def test_numbers():
    src = "0 42 1000"
    toks = _tokens(src)
    assert [t.type for t in toks] == [TokenType.NUMBER] * 3
    assert [t.value for t in toks] == [0, 42, 1000]


def test_line_comment():
    src = "let x: int = 5; // this is a comment\nprint(x);"
    toks = _tokens(src)
    assert TokenType.LET in [t.type for t in toks]
    assert TokenType.PRINT in [t.type for t in toks]
    lexemes = [t.lexeme for t in toks]
    assert "this" not in lexemes


def test_block_comment():
    src = "let x: int = /* block comment */ 5;"
    toks = _tokens(src)
    assert [t.type for t in toks] == [
        TokenType.LET, TokenType.IDENT, TokenType.COLON, TokenType.INT,
        TokenType.EQ, TokenType.NUMBER, TokenType.SEMI,
    ]


def test_maximal_munch():
    toks = _tokens("==")
    assert len(toks) == 1 and toks[0].type == TokenType.EQEQ

    toks = _tokens("<=")
    assert len(toks) == 1 and toks[0].type == TokenType.LE

    toks = _tokens("||")
    assert len(toks) == 1 and toks[0].type == TokenType.OR

    toks = _tokens("letter")
    assert len(toks) == 1 and toks[0].type == TokenType.IDENT


def test_line_col_tracking():
    src = "let\nx:\nint =\n1;"
    toks = _tokens(src)
    assert toks[0].line == 1 and toks[0].col == 1
    assert toks[1].line == 2 and toks[1].col == 1
    assert toks[4].line == 3 and toks[4].col == 5
    assert toks[5].line == 4 and toks[5].col == 1


def test_unexpected_character():
    try:
        Lexer("@").scan()
        assert False, "Should have raised LexerError"
    except LexerError as e:
        assert e.line == 1 and e.col == 1
        assert "Unexpected character" in e.msg


def test_unterminated_block_comment():
    try:
        Lexer("/* never ends").scan()
        assert False, "Should have raised LexerError"
    except LexerError as e:
        assert "Unterminated block comment" in e.msg


def test_keyword_vs_identifier():
    toks = _tokens("letters")
    assert len(toks) == 1 and toks[0].type == TokenType.IDENT

    toks = _tokens("iff")
    assert len(toks) == 1 and toks[0].type == TokenType.IDENT


def test_mixed_statement():
    src = "let x: int = 10;\nprint(x + 5);"
    toks = _tokens(src)
    expected = [
        TokenType.LET, TokenType.IDENT, TokenType.COLON, TokenType.INT,
        TokenType.EQ, TokenType.NUMBER, TokenType.SEMI,
        TokenType.PRINT, TokenType.LPAREN, TokenType.IDENT,
        TokenType.PLUS, TokenType.NUMBER, TokenType.RPAREN, TokenType.SEMI,
    ]
    assert [t.type for t in toks] == expected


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
