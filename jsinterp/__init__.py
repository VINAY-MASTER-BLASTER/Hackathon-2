"""
JSPy Interpreter Package
=========================
A complete JavaScript interpreter implemented in Python.
Supports ES6+ features including let/const, arrow functions,
spread/rest, template literals, and comprehensive built-ins.
"""

from .lexer import Lexer
from .parser import Parser
from .runtime import Interpreter


def interpret(source: str) -> None:
    """Lex, parse, and execute a JavaScript source string."""
    tokens = Lexer(source).tokenize()
    ast = Parser(tokens).parse()
    engine = Interpreter()
    engine.execute(ast)