"""
Lexer Module — Tokenizer for JavaScript Source Code
=====================================================
Converts raw JavaScript source text into a list of Token objects.
Handles numbers (int, float, hex, octal, binary), strings (single/double
quoted with escape sequences), template literals with embedded expressions,
identifiers, keywords, and all JS operators/punctuation.
"""

# ---------------------------------------------------------------------------
#  Reserved keywords
# ---------------------------------------------------------------------------
KEYWORDS = frozenset([
    "let", "const", "var", "if", "else", "for", "while", "do",
    "switch", "case", "default", "break", "continue", "return",
    "function", "new", "typeof", "instanceof", "in", "of",
    "this", "null", "undefined", "true", "false",
    "throw", "try", "catch", "finally", "delete", "void",
    "class", "extends", "super", "yield", "async", "await",
    "with", "debugger", "export", "import", "from", "as",
])

# Three-character operators / punctuation
_THREE_CHAR_OPS = frozenset([
    "===", "!==", ">>>", "**=", "&&=", "||=", "??=", "...",
])

# Two-character operators / punctuation
_TWO_CHAR_OPS = frozenset([
    "==", "!=", "<=", ">=", "&&", "||", "??", "**", "=>",
    "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=",
    "++", "--", "<<", ">>", "?.",
])

# Single-character operators / punctuation (also used as fallback)
_ONE_CHAR_OPS = frozenset("+-*/%=<>!&|^~?.:;,()[]{}#")


# ---------------------------------------------------------------------------
#  Token
# ---------------------------------------------------------------------------
class Token:
    """A single lexical token."""
    __slots__ = ("type", "value", "line", "col")

    def __init__(self, type_: str, value, line: int = 0, col: int = 0):
        self.type = type_
        self.value = value
        self.line = line
        self.col = col

    def __repr__(self):
        return f"Token({self.type!r}, {self.value!r}, L{self.line}:{self.col})"


# ---------------------------------------------------------------------------
#  Exceptions
# ---------------------------------------------------------------------------
class LexerError(Exception):
    """Raised when the lexer encounters invalid input."""

    def __init__(self, message: str, line: int, col: int):
        super().__init__(f"Lexer error at L{line}:{col}: {message}")
        self.line = line
        self.col = col


# ---------------------------------------------------------------------------
#  Lexer
# ---------------------------------------------------------------------------
class Lexer:
    """Tokenises a JavaScript source string into a list of *Token* objects."""

    def __init__(self, source: str):
        self.source = source
        self.pos = 0
        self.line = 1
        self.col = 1
        self.tokens: list[Token] = []

    # -- helpers ----------------------------------------------------------

    @property
    def _ch(self):
        """Current character (or None if past end)."""
        return self.source[self.pos] if self.pos < len(self.source) else None

    def _peek(self, offset: int = 1):
        idx = self.pos + offset
        return self.source[idx] if idx < len(self.source) else None

    def _advance(self) -> str:
        ch = self.source[self.pos]
        self.pos += 1
        if ch == "\n":
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        return ch

    def _add(self, type_: str, value):
        self.tokens.append(Token(type_, value, self.line, self.col))

    def _error(self, msg: str):
        raise LexerError(msg, self.line, self.col)

    # -- whitespace & comments -------------------------------------------

    def _skip_ws_and_comments(self):
        while self.pos < len(self.source):
            ch = self._ch
            if ch in " \t\r\n":
                self._advance()
                continue
            if ch == "/" and self._peek() == "/":
                while self.pos < len(self.source) and self._ch != "\n":
                    self._advance()
                continue
            if ch == "/" and self._peek() == "*":
                self._advance(); self._advance()
                while self.pos < len(self.source):
                    if self._ch == "*" and self._peek() == "/":
                        self._advance(); self._advance()
                        break
                    self._advance()
                continue
            break

    # -- numbers ----------------------------------------------------------

    def _read_number(self):
        start = self.pos

        # hex / octal / binary prefix
        if self._ch == "0" and self._peek() in ("x", "X", "o", "O", "b", "B"):
            self._advance()  # 0
            prefix = self._advance().lower()
            while self.pos < len(self.source) and (self._ch.isalnum() or self._ch == "_"):
                self._advance()
            raw = self.source[start:self.pos].replace("_", "")
            bases = {"x": 16, "o": 8, "b": 2}
            self._add("NUMBER", int(raw, bases[prefix]))
            return

        has_dot = False
        while self.pos < len(self.source):
            ch = self._ch
            if ch.isdigit() or ch == "_":
                self._advance()
            elif ch == "." and not has_dot:
                nxt = self._peek()
                if nxt is not None and (nxt.isdigit() or nxt == "_"):
                    has_dot = True
                    self._advance()
                else:
                    break
            elif ch in ("e", "E"):
                self._advance()
                if self.pos < len(self.source) and self._ch in ("+", "-"):
                    self._advance()
            else:
                break

        raw = self.source[start:self.pos].replace("_", "")
        val = float(raw)
        if not has_dot and "e" not in raw.lower() and val == int(val) and abs(val) < 2**53:
            val = int(val)
        self._add("NUMBER", val)

    # -- strings ----------------------------------------------------------

    _ESCAPE_MAP = {
        "n": "\n", "t": "\t", "r": "\r", "\\": "\\",
        "0": "\0", "b": "\b", "f": "\f", "v": "\v",
    }

    def _read_escape(self) -> str:
        """Consume a backslash-escape sequence and return the character."""
        ch = self._advance()
        if ch in self._ESCAPE_MAP:
            return self._ESCAPE_MAP[ch]
        if ch in ("'", '"', "`"):
            return ch
        if ch == "u":
            if self._ch == "{":
                self._advance()
                hex_str = ""
                while self._ch != "}":
                    hex_str += self._advance()
                self._advance()
                return chr(int(hex_str, 16))
            hex_str = "".join(self._advance() for _ in range(4))
            return chr(int(hex_str, 16))
        if ch == "x":
            hex_str = self._advance() + self._advance()
            return chr(int(hex_str, 16))
        return ch  # unknown escape → literal character

    def _read_string(self, quote: str):
        self._advance()  # opening quote
        chars: list[str] = []
        while self.pos < len(self.source) and self._ch != quote:
            if self._ch == "\\":
                self._advance()
                chars.append(self._read_escape())
            else:
                chars.append(self._advance())
        if self.pos >= len(self.source):
            self._error("Unterminated string literal")
        self._advance()  # closing quote
        self._add("STRING", "".join(chars))

    # -- template literals ------------------------------------------------

    def _read_template(self):
        self._advance()  # opening backtick
        parts: list[tuple[str, str]] = []
        current: list[str] = []

        while self.pos < len(self.source) and self._ch != "`":
            if self._ch == "\\":
                self._advance()
                current.append(self._read_escape())
            elif self._ch == "$" and self._peek() == "{":
                parts.append(("str", "".join(current)))
                current = []
                self._advance()  # $
                self._advance()  # {
                depth = 1
                expr_start = self.pos
                while self.pos < len(self.source) and depth > 0:
                    if self._ch == "{":
                        depth += 1
                    elif self._ch == "}":
                        depth -= 1
                        if depth == 0:
                            break
                    self._advance()
                parts.append(("expr", self.source[expr_start:self.pos]))
                self._advance()  # closing }
            else:
                current.append(self._advance())

        parts.append(("str", "".join(current)))
        if self.pos >= len(self.source):
            self._error("Unterminated template literal")
        self._advance()  # closing backtick
        self._add("TEMPLATE", parts)

    # -- identifiers / keywords -------------------------------------------

    def _read_identifier(self):
        start = self.pos
        while self.pos < len(self.source) and (self._ch.isalnum() or self._ch in ("_", "$")):
            self._advance()
        word = self.source[start:self.pos]
        self._add("KEYWORD" if word in KEYWORDS else "IDENT", word)

    # -- operators / punctuation ------------------------------------------

    def _read_operator(self):
        three = self.source[self.pos:self.pos + 3]
        if three in _THREE_CHAR_OPS:
            self._advance(); self._advance(); self._advance()
            self._add(three, three)
            return
        two = self.source[self.pos:self.pos + 2]
        if two in _TWO_CHAR_OPS:
            self._advance(); self._advance()
            self._add(two, two)
            return
        ch = self._ch
        if ch in _ONE_CHAR_OPS:
            self._advance()
            self._add(ch, ch)
            return
        self._error(f"Unexpected character: {ch!r}")

    # -- main entry -------------------------------------------------------

    def tokenize(self) -> list[Token]:
        """Tokenise the entire source and return a list of tokens
        (always terminated by an EOF token)."""
        while self.pos < len(self.source):
            self._skip_ws_and_comments()
            if self.pos >= len(self.source):
                break
            ch = self._ch
            if ch.isdigit() or (ch == "." and self._peek() is not None and self._peek().isdigit()):
                self._read_number()
            elif ch in ("'", '"'):
                self._read_string(ch)
            elif ch == "`":
                self._read_template()
            elif ch.isalpha() or ch in ("_", "$"):
                self._read_identifier()
            else:
                self._read_operator()

        self.tokens.append(Token("EOF", None, self.line, self.col))
        return self.tokens
