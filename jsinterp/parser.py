"""
Parser Module — AST Nodes & Recursive-Descent Parser
======================================================
Defines all AST node types and a recursive-descent parser that converts
a token stream into an Abstract Syntax Tree.  Supports the full subset
of JavaScript required by the spec: variable declarations, control flow,
functions (declaration/expression/arrow), classes (basic), arrays, objects,
spread/rest, destructuring, template literals, and all operators.
"""

from __future__ import annotations
from typing import List, Optional


# ═══════════════════════════════════════════════════════════════════════════
#  AST NODE DEFINITIONS
# ═══════════════════════════════════════════════════════════════════════════

class Node:
    """Base class for all AST nodes."""
    pass


# -- Programme / Block ----------------------------------------------------

class Program(Node):
    def __init__(self, body: List[Node]):
        self.body = body

class BlockStatement(Node):
    def __init__(self, body: List[Node]):
        self.body = body


# -- Declarations ---------------------------------------------------------

class VariableDeclaration(Node):
    def __init__(self, kind: str, declarations: List["VariableDeclarator"]):
        self.kind = kind                # "let" | "const" | "var"
        self.declarations = declarations

class VariableDeclarator(Node):
    def __init__(self, id: Node, init: Optional[Node] = None):
        self.id = id
        self.init = init

class FunctionDeclaration(Node):
    def __init__(self, id: Optional["Identifier"], params: List[Node],
                 body: BlockStatement, is_expression: bool = False):
        self.id = id
        self.params = params
        self.body = body
        self.is_expression = is_expression


# -- Identifiers & Literals ----------------------------------------------

class Identifier(Node):
    def __init__(self, name: str):
        self.name = name

class Literal(Node):
    def __init__(self, value, kind: Optional[str] = None):
        self.value = value
        self.kind = kind                # "null" | "undefined" | None

class TemplateLiteral(Node):
    def __init__(self, parts: list):
        self.parts = parts              # list of ("str", text) | ("expr", source)


# -- Expressions ----------------------------------------------------------

class ArrayExpression(Node):
    def __init__(self, elements: List[Optional[Node]]):
        self.elements = elements

class ObjectExpression(Node):
    def __init__(self, properties: List[Node]):
        self.properties = properties

class Property(Node):
    def __init__(self, key: Node, value: Node,
                 computed: bool = False, shorthand: bool = False,
                 method: bool = False):
        self.key = key
        self.value = value
        self.computed = computed
        self.shorthand = shorthand
        self.method = method

class SpreadElement(Node):
    def __init__(self, argument: Node):
        self.argument = argument

class BinaryExpression(Node):
    def __init__(self, operator: str, left: Node, right: Node):
        self.operator = operator
        self.left = left
        self.right = right

class LogicalExpression(Node):
    def __init__(self, operator: str, left: Node, right: Node):
        self.operator = operator
        self.left = left
        self.right = right

class UnaryExpression(Node):
    def __init__(self, operator: str, argument: Node, prefix: bool = True):
        self.operator = operator
        self.argument = argument
        self.prefix = prefix

class UpdateExpression(Node):
    def __init__(self, operator: str, argument: Node, prefix: bool = True):
        self.operator = operator
        self.argument = argument
        self.prefix = prefix

class AssignmentExpression(Node):
    def __init__(self, operator: str, left: Node, right: Node):
        self.operator = operator
        self.left = left
        self.right = right

class ConditionalExpression(Node):
    def __init__(self, test: Node, consequent: Node, alternate: Node):
        self.test = test
        self.consequent = consequent
        self.alternate = alternate

class SequenceExpression(Node):
    def __init__(self, expressions: List[Node]):
        self.expressions = expressions

class CallExpression(Node):
    def __init__(self, callee: Node, arguments: List[Node]):
        self.callee = callee
        self.arguments = arguments

class NewExpression(Node):
    def __init__(self, callee: Node, arguments: List[Node]):
        self.callee = callee
        self.arguments = arguments

class MemberExpression(Node):
    def __init__(self, object: Node, property: Node, computed: bool = False):
        self.object = object
        self.property = property
        self.computed = computed

class ArrowFunctionExpression(Node):
    def __init__(self, params: List[Node], body: Node, expression: bool = False):
        self.params = params
        self.body = body
        self.expression = expression    # True → body is a single expression

class ThisExpression(Node):
    pass


# -- Patterns (destructuring) --------------------------------------------

class ArrayPattern(Node):
    def __init__(self, elements: List[Optional[Node]]):
        self.elements = elements

class ObjectPattern(Node):
    def __init__(self, properties: List[Node]):
        self.properties = properties

class AssignmentPattern(Node):
    def __init__(self, left: Node, right: Node):
        self.left = left
        self.right = right

class RestElement(Node):
    def __init__(self, argument: Node):
        self.argument = argument


# -- Statements -----------------------------------------------------------

class ExpressionStatement(Node):
    def __init__(self, expression: Node):
        self.expression = expression

class IfStatement(Node):
    def __init__(self, test: Node, consequent: Node,
                 alternate: Optional[Node] = None):
        self.test = test
        self.consequent = consequent
        self.alternate = alternate

class ForStatement(Node):
    def __init__(self, init: Optional[Node], test: Optional[Node],
                 update: Optional[Node], body: Node):
        self.init = init
        self.test = test
        self.update = update
        self.body = body

class ForInStatement(Node):
    def __init__(self, left: Node, right: Node, body: Node):
        self.left = left
        self.right = right
        self.body = body

class ForOfStatement(Node):
    def __init__(self, left: Node, right: Node, body: Node):
        self.left = left
        self.right = right
        self.body = body

class WhileStatement(Node):
    def __init__(self, test: Node, body: Node):
        self.test = test
        self.body = body

class DoWhileStatement(Node):
    def __init__(self, test: Node, body: Node):
        self.test = test
        self.body = body

class SwitchStatement(Node):
    def __init__(self, discriminant: Node, cases: List["SwitchCase"]):
        self.discriminant = discriminant
        self.cases = cases

class SwitchCase(Node):
    def __init__(self, test: Optional[Node], consequent: List[Node]):
        self.test = test                # None for default
        self.consequent = consequent

class ReturnStatement(Node):
    def __init__(self, argument: Optional[Node] = None):
        self.argument = argument

class BreakStatement(Node):
    pass

class ContinueStatement(Node):
    pass

class ThrowStatement(Node):
    def __init__(self, argument: Node):
        self.argument = argument

class TryStatement(Node):
    def __init__(self, block: BlockStatement,
                 handler: Optional["CatchClause"] = None,
                 finalizer: Optional[BlockStatement] = None):
        self.block = block
        self.handler = handler
        self.finalizer = finalizer

class CatchClause(Node):
    def __init__(self, param: Optional[Identifier], body: BlockStatement):
        self.param = param
        self.body = body

class ClassDeclaration(Node):
    def __init__(self, id: Optional[Identifier],
                 super_class: Optional[Node],
                 body: List[Node]):
        self.id = id
        self.super_class = super_class
        self.body = body                # list of MethodDefinition

class MethodDefinition(Node):
    def __init__(self, key: Node, value: FunctionDeclaration,
                 kind: str = "method", is_static: bool = False,
                 computed: bool = False):
        self.key = key
        self.value = value
        self.kind = kind                # "method" | "constructor" | "get" | "set"
        self.is_static = is_static
        self.computed = computed


# ═══════════════════════════════════════════════════════════════════════════
#  PARSER ERROR
# ═══════════════════════════════════════════════════════════════════════════

class ParseError(Exception):
    def __init__(self, message: str, token):
        super().__init__(
            f"Parse error at L{token.line}:{token.col}: {message}"
        )
        self.token = token


# ═══════════════════════════════════════════════════════════════════════════
#  RECURSIVE-DESCENT PARSER
# ═══════════════════════════════════════════════════════════════════════════

_ASSIGNMENT_OPS = frozenset([
    "=", "+=", "-=", "*=", "/=", "%=", "**=",
    "&&=", "||=", "??=", "&=", "|=", "^=",
])


class Parser:
    """Parses a list of tokens into an AST (Program node)."""

    def __init__(self, tokens: list):
        self.tokens = tokens
        self.pos = 0

    # -- Helpers -----------------------------------------------------------

    @property
    def _cur(self):
        return self.tokens[self.pos]

    def _peek(self, offset: int = 1):
        idx = self.pos + offset
        return self.tokens[idx] if idx < len(self.tokens) else self.tokens[-1]

    def _advance(self):
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def _expect(self, type_: str, value=None):
        tok = self._cur
        if tok.type != type_ or (value is not None and tok.value != value):
            expected = repr(type_) + (f" {value!r}" if value is not None else "")
            raise ParseError(
                f"Expected {expected}, got {tok.type!r} {tok.value!r}", tok
            )
        return self._advance()

    def _eat(self, type_: str, value=None) -> bool:
        if self._cur.type == type_ and (value is None or self._cur.value == value):
            self._advance()
            return True
        return False

    def _eat_semi(self):
        """Consume an optional semicolon (automatic semicolon insertion)."""
        self._eat(";")

    def _error(self, msg: str):
        raise ParseError(msg, self._cur)

    # =====================================================================
    #  Top-level
    # =====================================================================

    def parse(self) -> Program:
        body: list[Node] = []
        while self._cur.type != "EOF":
            stmt = self._parse_statement()
            if stmt is not None:
                body.append(stmt)
        return Program(body)

    # =====================================================================
    #  Statements
    # =====================================================================

    def _parse_statement(self) -> Optional[Node]:
        tok = self._cur
        if tok.type == "KEYWORD":
            v = tok.value
            if v in ("let", "const", "var"):
                return self._parse_var_decl()
            if v == "if":
                return self._parse_if()
            if v == "for":
                return self._parse_for()
            if v == "while":
                return self._parse_while()
            if v == "do":
                return self._parse_do_while()
            if v == "switch":
                return self._parse_switch()
            if v == "function":
                return self._parse_func_decl()
            if v == "return":
                return self._parse_return()
            if v == "break":
                self._advance(); self._eat_semi()
                return BreakStatement()
            if v == "continue":
                self._advance(); self._eat_semi()
                return ContinueStatement()
            if v == "throw":
                return self._parse_throw()
            if v == "try":
                return self._parse_try()
            if v == "class":
                return self._parse_class()
        if tok.type == "{":
            return self._parse_block()
        if tok.type == ";":
            self._advance()
            return None
        expr = self._parse_expression()
        self._eat_semi()
        return ExpressionStatement(expr)

    # -- Block ------------------------------------------------------------

    def _parse_block(self) -> BlockStatement:
        self._expect("{")
        body: list[Node] = []
        while self._cur.type != "}" and self._cur.type != "EOF":
            stmt = self._parse_statement()
            if stmt is not None:
                body.append(stmt)
        self._expect("}")
        return BlockStatement(body)

    def _parse_stmt_or_block(self) -> Node:
        return self._parse_block() if self._cur.type == "{" else self._parse_statement()

    # -- Variable declaration ---------------------------------------------

    def _parse_var_decl(self) -> VariableDeclaration:
        kind = self._advance().value
        decls: list[VariableDeclarator] = []
        while True:
            id_node = self._parse_binding()
            init = self._parse_assignment_expr() if self._eat("=") else None
            decls.append(VariableDeclarator(id_node, init))
            if not self._eat(","):
                break
        self._eat_semi()
        return VariableDeclaration(kind, decls)

    def _parse_binding(self) -> Node:
        """Parse a binding target (identifier, array pattern, or object pattern)."""
        if self._cur.type == "[":
            return self._parse_array_pattern()
        if self._cur.type == "{":
            return self._parse_object_pattern()
        return Identifier(self._expect("IDENT").value)

    def _parse_array_pattern(self) -> ArrayPattern:
        self._expect("[")
        elts: list[Optional[Node]] = []
        while self._cur.type != "]":
            if self._cur.type == ",":
                elts.append(None)
                self._advance()
                continue
            if self._cur.type == "...":
                self._advance()
                elts.append(RestElement(self._parse_binding()))
            else:
                pat = self._parse_binding()
                if self._eat("="):
                    pat = AssignmentPattern(pat, self._parse_assignment_expr())
                elts.append(pat)
            if not self._eat(","):
                break
        self._expect("]")
        return ArrayPattern(elts)

    def _parse_object_pattern(self) -> ObjectPattern:
        self._expect("{")
        props: list[Node] = []
        while self._cur.type != "}":
            if self._cur.type == "...":
                self._advance()
                props.append(RestElement(self._parse_binding()))
            else:
                key_tok = self._expect("IDENT")
                key = Identifier(key_tok.value)
                if self._eat(":"):
                    val = self._parse_binding()
                else:
                    val = Identifier(key_tok.value)
                if self._eat("="):
                    val = AssignmentPattern(val, self._parse_assignment_expr())
                props.append(Property(key, val))
            if not self._eat(","):
                break
        self._expect("}")
        return ObjectPattern(props)

    # -- If ---------------------------------------------------------------

    def _parse_if(self) -> IfStatement:
        self._expect("KEYWORD", "if")
        self._expect("(")
        test = self._parse_expression()
        self._expect(")")
        cons = self._parse_stmt_or_block()
        alt = self._parse_stmt_or_block() if self._eat("KEYWORD", "else") else None
        return IfStatement(test, cons, alt)

    # -- Loops ------------------------------------------------------------

    def _parse_for(self) -> Node:
        self._expect("KEYWORD", "for")
        self._expect("(")

        # — variable-declared init —
        if self._cur.type == "KEYWORD" and self._cur.value in ("let", "const", "var"):
            kind = self._advance().value
            id_node = self._parse_binding()

            # for ... in
            if self._cur.type == "KEYWORD" and self._cur.value == "in":
                self._advance()
                right = self._parse_expression()
                self._expect(")")
                body = self._parse_stmt_or_block()
                return ForInStatement(
                    VariableDeclaration(kind, [VariableDeclarator(id_node)]),
                    right, body,
                )
            # for ... of
            if self._cur.type == "KEYWORD" and self._cur.value == "of":
                self._advance()
                right = self._parse_expression()
                self._expect(")")
                body = self._parse_stmt_or_block()
                return ForOfStatement(
                    VariableDeclaration(kind, [VariableDeclarator(id_node)]),
                    right, body,
                )

            # standard for — finish the declaration list
            init_val = self._parse_assignment_expr() if self._eat("=") else None
            decls = [VariableDeclarator(id_node, init_val)]
            while self._eat(","):
                id2 = self._parse_binding()
                iv2 = self._parse_assignment_expr() if self._eat("=") else None
                decls.append(VariableDeclarator(id2, iv2))
            init_node: Node = VariableDeclaration(kind, decls)

        elif self._cur.type != ";":
            expr = self._parse_expression()
            # for ... in / of (expression form)
            if self._cur.type == "KEYWORD" and self._cur.value == "in":
                self._advance()
                right = self._parse_expression()
                self._expect(")")
                return ForInStatement(expr, right, self._parse_stmt_or_block())
            if self._cur.type == "KEYWORD" and self._cur.value == "of":
                self._advance()
                right = self._parse_expression()
                self._expect(")")
                return ForOfStatement(expr, right, self._parse_stmt_or_block())
            init_node = ExpressionStatement(expr)
        else:
            init_node = None

        self._expect(";")
        test = self._parse_expression() if self._cur.type != ";" else None
        self._expect(";")
        update = self._parse_expression() if self._cur.type != ")" else None
        self._expect(")")
        return ForStatement(init_node, test, update, self._parse_stmt_or_block())

    def _parse_while(self) -> WhileStatement:
        self._expect("KEYWORD", "while")
        self._expect("(")
        test = self._parse_expression()
        self._expect(")")
        return WhileStatement(test, self._parse_stmt_or_block())

    def _parse_do_while(self) -> DoWhileStatement:
        self._expect("KEYWORD", "do")
        body = self._parse_stmt_or_block()
        self._expect("KEYWORD", "while")
        self._expect("(")
        test = self._parse_expression()
        self._expect(")")
        self._eat_semi()
        return DoWhileStatement(test, body)

    # -- Switch -----------------------------------------------------------

    def _parse_switch(self) -> SwitchStatement:
        self._expect("KEYWORD", "switch")
        self._expect("(")
        disc = self._parse_expression()
        self._expect(")")
        self._expect("{")
        cases: list[SwitchCase] = []
        while self._cur.type != "}":
            if self._eat("KEYWORD", "case"):
                test = self._parse_expression()
                self._expect(":")
            elif self._eat("KEYWORD", "default"):
                test = None
                self._expect(":")
            else:
                self._error("Expected 'case' or 'default'")
            body: list[Node] = []
            while (self._cur.type != "}" and
                   not (self._cur.type == "KEYWORD" and
                        self._cur.value in ("case", "default"))):
                s = self._parse_statement()
                if s:
                    body.append(s)
            cases.append(SwitchCase(test, body))
        self._expect("}")
        return SwitchStatement(disc, cases)

    # -- Function ---------------------------------------------------------

    def _parse_func_decl(self, as_expr: bool = False) -> FunctionDeclaration:
        self._expect("KEYWORD", "function")
        id_node = Identifier(self._advance().value) if self._cur.type == "IDENT" else None
        params = self._parse_params()
        body = self._parse_block()
        return FunctionDeclaration(id_node, params, body, is_expression=as_expr)

    def _parse_params(self) -> List[Node]:
        self._expect("(")
        params: list[Node] = []
        while self._cur.type != ")":
            if self._cur.type == "...":
                self._advance()
                params.append(RestElement(Identifier(self._expect("IDENT").value)))
            else:
                p = Identifier(self._expect("IDENT").value)
                if self._eat("="):
                    p = AssignmentPattern(p, self._parse_assignment_expr())
                params.append(p)
            if not self._eat(","):
                break
        self._expect(")")
        return params

    # -- Return / Throw / Try ---------------------------------------------

    def _parse_return(self) -> ReturnStatement:
        self._expect("KEYWORD", "return")
        arg = None
        if self._cur.type not in (";", "}", "EOF"):
            arg = self._parse_expression()
        self._eat_semi()
        return ReturnStatement(arg)

    def _parse_throw(self) -> ThrowStatement:
        self._expect("KEYWORD", "throw")
        arg = self._parse_expression()
        self._eat_semi()
        return ThrowStatement(arg)

    def _parse_try(self) -> TryStatement:
        self._expect("KEYWORD", "try")
        block = self._parse_block()
        handler = None
        if self._eat("KEYWORD", "catch"):
            param = None
            if self._eat("("):
                param = Identifier(self._expect("IDENT").value)
                self._expect(")")
            handler = CatchClause(param, self._parse_block())
        finalizer = self._parse_block() if self._eat("KEYWORD", "finally") else None
        return TryStatement(block, handler, finalizer)

    # -- Class (basic) ----------------------------------------------------

    def _parse_class(self) -> ClassDeclaration:
        self._expect("KEYWORD", "class")
        id_node = Identifier(self._advance().value) if self._cur.type == "IDENT" else None
        super_class = None
        if self._eat("KEYWORD", "extends"):
            super_class = self._parse_assignment_expr()
        self._expect("{")
        body: list[Node] = []
        while self._cur.type != "}":
            if self._eat(";"):
                continue
            is_static = self._eat("KEYWORD", "static") if (
                self._cur.type == "KEYWORD" and self._cur.value == "static") else False
            kind = "method"
            if self._cur.type == "IDENT" and self._cur.value == "get" and self._peek().type == "IDENT":
                kind = "get"; self._advance()
            elif self._cur.type == "IDENT" and self._cur.value == "set" and self._peek().type == "IDENT":
                kind = "set"; self._advance()
            computed = False
            if self._cur.type == "[":
                computed = True; self._advance()
                key = self._parse_assignment_expr()
                self._expect("]")
            else:
                key_tok = self._advance()
                key = Identifier(key_tok.value) if key_tok.type == "IDENT" else Literal(key_tok.value)
            if key.name == "constructor" if isinstance(key, Identifier) else False:
                kind = "constructor"
            params = self._parse_params()
            method_body = self._parse_block()
            fn = FunctionDeclaration(None, params, method_body, is_expression=True)
            body.append(MethodDefinition(key, fn, kind, is_static, computed))
        self._expect("}")
        return ClassDeclaration(id_node, super_class, body)

    # =====================================================================
    #  Expressions  (precedence climbing)
    # =====================================================================

    def _parse_expression(self) -> Node:
        expr = self._parse_assignment_expr()
        if self._cur.type == ",":
            exprs = [expr]
            while self._eat(","):
                exprs.append(self._parse_assignment_expr())
            return SequenceExpression(exprs)
        return expr

    def _parse_assignment_expr(self) -> Node:
        # Arrow shorthand: ident => ...
        if self._cur.type == "IDENT" and self._peek().type == "=>":
            param = Identifier(self._advance().value)
            self._advance()  # =>
            return self._parse_arrow_body([param])

        left = self._parse_ternary()

        # Arrow after parenthesised params: (...) => ...
        if self._cur.type == "=>":
            self._advance()
            return self._parse_arrow_body(self._expr_to_params(left))

        # Assignment
        if self._cur.type in _ASSIGNMENT_OPS:
            op = self._advance().value
            right = self._parse_assignment_expr()
            return AssignmentExpression(op, left, right)

        return left

    # -- helpers for arrow functions --------------------------------------

    @staticmethod
    def _expr_to_params(expr) -> List[Node]:
        """Re-interpret a parsed expression as arrow-function parameters."""
        if expr is None:
            return []
        if isinstance(expr, Identifier):
            return [expr]
        if isinstance(expr, AssignmentExpression) and expr.operator == "=":
            if isinstance(expr.left, Identifier):
                return [AssignmentPattern(expr.left, expr.right)]
        if isinstance(expr, SequenceExpression):
            params: list[Node] = []
            for e in expr.expressions:
                if isinstance(e, Identifier):
                    params.append(e)
                elif isinstance(e, AssignmentExpression) and e.operator == "=" and isinstance(e.left, Identifier):
                    params.append(AssignmentPattern(e.left, e.right))
                elif isinstance(e, SpreadElement) and isinstance(e.argument, Identifier):
                    params.append(RestElement(e.argument))
                else:
                    raise ParseError("Invalid arrow-function parameter", e if hasattr(e, 'line') else None)
            return params
        if isinstance(expr, SpreadElement) and isinstance(expr.argument, Identifier):
            return [RestElement(expr.argument)]
        raise ParseError("Invalid arrow-function parameter list", expr if hasattr(expr, 'line') else None)

    def _parse_arrow_body(self, params: List[Node]) -> ArrowFunctionExpression:
        if self._cur.type == "{":
            body = self._parse_block()
            return ArrowFunctionExpression(params, body, expression=False)
        body = self._parse_assignment_expr()
        return ArrowFunctionExpression(params, body, expression=True)

    # -- Ternary ----------------------------------------------------------

    def _parse_ternary(self) -> Node:
        expr = self._parse_nullish()
        if self._eat("?"):
            cons = self._parse_assignment_expr()
            self._expect(":")
            alt = self._parse_assignment_expr()
            return ConditionalExpression(expr, cons, alt)
        return expr

    # -- Binary precedence ladder -----------------------------------------

    def _parse_nullish(self) -> Node:
        left = self._parse_or()
        while self._cur.type == "??":
            self._advance(); left = LogicalExpression("??", left, self._parse_or())
        return left

    def _parse_or(self) -> Node:
        left = self._parse_and()
        while self._cur.type == "||":
            self._advance(); left = LogicalExpression("||", left, self._parse_and())
        return left

    def _parse_and(self) -> Node:
        left = self._parse_bit_or()
        while self._cur.type == "&&":
            self._advance(); left = LogicalExpression("&&", left, self._parse_bit_or())
        return left

    def _parse_bit_or(self) -> Node:
        left = self._parse_bit_xor()
        while self._cur.type == "|":
            self._advance(); left = BinaryExpression("|", left, self._parse_bit_xor())
        return left

    def _parse_bit_xor(self) -> Node:
        left = self._parse_bit_and()
        while self._cur.type == "^":
            self._advance(); left = BinaryExpression("^", left, self._parse_bit_and())
        return left

    def _parse_bit_and(self) -> Node:
        left = self._parse_equality()
        while self._cur.type == "&":
            self._advance(); left = BinaryExpression("&", left, self._parse_equality())
        return left

    def _parse_equality(self) -> Node:
        left = self._parse_relational()
        while self._cur.type in ("==", "!=", "===", "!=="):
            op = self._advance().value; left = BinaryExpression(op, left, self._parse_relational())
        return left

    def _parse_relational(self) -> Node:
        left = self._parse_shift()
        while (self._cur.type in ("<", ">", "<=", ">=") or
               (self._cur.type == "KEYWORD" and self._cur.value in ("instanceof", "in"))):
            op = self._advance().value; left = BinaryExpression(op, left, self._parse_shift())
        return left

    def _parse_shift(self) -> Node:
        left = self._parse_additive()
        while self._cur.type in ("<<", ">>", ">>>"):
            op = self._advance().value; left = BinaryExpression(op, left, self._parse_additive())
        return left

    def _parse_additive(self) -> Node:
        left = self._parse_multiplicative()
        while self._cur.type in ("+", "-"):
            op = self._advance().value; left = BinaryExpression(op, left, self._parse_multiplicative())
        return left

    def _parse_multiplicative(self) -> Node:
        left = self._parse_exponentiation()
        while self._cur.type in ("*", "/", "%"):
            op = self._advance().value; left = BinaryExpression(op, left, self._parse_exponentiation())
        return left

    def _parse_exponentiation(self) -> Node:
        left = self._parse_unary()
        if self._cur.type == "**":
            self._advance()
            right = self._parse_exponentiation()  # right-associative
            return BinaryExpression("**", left, right)
        return left

    def _parse_unary(self) -> Node:
        if self._cur.type in ("!", "~"):
            op = self._advance().value; return UnaryExpression(op, self._parse_unary())
        if self._cur.type in ("+", "-"):
            op = self._advance().value; return UnaryExpression(op, self._parse_unary())
        if self._cur.type == "KEYWORD" and self._cur.value == "typeof":
            self._advance(); return UnaryExpression("typeof", self._parse_unary())
        if self._cur.type == "KEYWORD" and self._cur.value == "void":
            self._advance(); return UnaryExpression("void", self._parse_unary())
        if self._cur.type == "KEYWORD" and self._cur.value == "delete":
            self._advance(); return UnaryExpression("delete", self._parse_unary())
        if self._cur.type in ("++", "--"):
            op = self._advance().value; return UpdateExpression(op, self._parse_unary(), prefix=True)
        return self._parse_postfix()

    def _parse_postfix(self) -> Node:
        expr = self._parse_call_member()
        if self._cur.type in ("++", "--"):
            op = self._advance().value
            return UpdateExpression(op, expr, prefix=False)
        return expr

    # -- Call / Member access ---------------------------------------------

    def _parse_call_member(self) -> Node:
        expr = self._parse_primary()
        while True:
            if self._cur.type == ".":
                self._advance()
                prop = self._expect("IDENT")
                expr = MemberExpression(expr, Identifier(prop.value), computed=False)
            elif self._cur.type == "?.":
                self._advance()
                if self._cur.type == "(":
                    expr = CallExpression(expr, self._parse_arguments())
                elif self._cur.type == "[":
                    self._advance()
                    prop = self._parse_expression()
                    self._expect("]")
                    expr = MemberExpression(expr, prop, computed=True)
                else:
                    prop = self._expect("IDENT")
                    expr = MemberExpression(expr, Identifier(prop.value), computed=False)
            elif self._cur.type == "[":
                self._advance()
                prop = self._parse_expression()
                self._expect("]")
                expr = MemberExpression(expr, prop, computed=True)
            elif self._cur.type == "(":
                expr = CallExpression(expr, self._parse_arguments())
            elif self._cur.type == "TEMPLATE":
                # tagged template literal — treat as call
                tmpl = self._advance()
                expr = CallExpression(expr, [TemplateLiteral(tmpl.value)])
            else:
                break
        return expr

    def _parse_arguments(self) -> List[Node]:
        self._expect("(")
        args: list[Node] = []
        while self._cur.type != ")":
            if self._cur.type == "...":
                self._advance()
                args.append(SpreadElement(self._parse_assignment_expr()))
            else:
                args.append(self._parse_assignment_expr())
            if not self._eat(","):
                break
        self._expect(")")
        return args

    # -- Primary -----------------------------------------------------------

    def _parse_primary(self) -> Optional[Node]:
        tok = self._cur

        if tok.type == "NUMBER":
            self._advance()
            return Literal(tok.value)

        if tok.type == "STRING":
            self._advance()
            return Literal(tok.value)

        if tok.type == "TEMPLATE":
            self._advance()
            return TemplateLiteral(tok.value)

        if tok.type == "KEYWORD":
            v = tok.value
            if v == "true":
                self._advance(); return Literal(True)
            if v == "false":
                self._advance(); return Literal(False)
            if v == "null":
                self._advance(); return Literal(None, kind="null")
            if v == "undefined":
                self._advance(); return Literal(None, kind="undefined")
            if v == "this":
                self._advance(); return ThisExpression()
            if v == "new":
                return self._parse_new()
            if v == "function":
                return self._parse_func_decl(as_expr=True)
            if v == "typeof":
                self._advance(); return UnaryExpression("typeof", self._parse_unary())
            if v == "void":
                self._advance(); return UnaryExpression("void", self._parse_unary())
            if v == "delete":
                self._advance(); return UnaryExpression("delete", self._parse_unary())
            if v == "class":
                return self._parse_class()

        if tok.type == "IDENT":
            self._advance()
            return Identifier(tok.value)

        if tok.type == "(":
            return self._parse_paren()

        if tok.type == "[":
            return self._parse_array_expr()

        if tok.type == "{":
            return self._parse_object_expr()

        if tok.type == "...":
            self._advance()
            return SpreadElement(self._parse_assignment_expr())

        self._error(f"Unexpected token {tok.type!r} {tok.value!r}")

    # -- Parenthesised expression (or empty arrow params) -----------------

    def _parse_paren(self) -> Optional[Node]:
        self._expect("(")
        if self._cur.type == ")":
            self._advance()
            return None  # empty parens → will become () => ...
        expr = self._parse_expression()
        self._expect(")")
        return expr

    # -- new ---------------------------------------------------------------

    def _parse_new(self) -> NewExpression:
        self._expect("KEYWORD", "new")
        callee = self._parse_primary()
        while self._cur.type == ".":
            self._advance()
            prop = self._expect("IDENT")
            callee = MemberExpression(callee, Identifier(prop.value), computed=False)
        args = self._parse_arguments() if self._cur.type == "(" else []
        return NewExpression(callee, args)

    # -- Array / Object expressions ---------------------------------------

    def _parse_array_expr(self) -> ArrayExpression:
        self._expect("[")
        elts: list[Optional[Node]] = []
        while self._cur.type != "]":
            if self._cur.type == ",":
                elts.append(None)
                self._advance()
                continue
            if self._cur.type == "...":
                self._advance()
                elts.append(SpreadElement(self._parse_assignment_expr()))
            else:
                elts.append(self._parse_assignment_expr())
            if not self._eat(","):
                break
        self._expect("]")
        return ArrayExpression(elts)

    def _parse_object_expr(self) -> ObjectExpression:
        self._expect("{")
        props: list[Node] = []
        while self._cur.type != "}":
            # spread
            if self._cur.type == "...":
                self._advance()
                props.append(SpreadElement(self._parse_assignment_expr()))
                self._eat(",")
                continue

            computed = False
            if self._cur.type == "[":
                computed = True
                self._advance()
                key = self._parse_assignment_expr()
                self._expect("]")
            elif self._cur.type == "STRING":
                key = Literal(self._advance().value)
            elif self._cur.type == "NUMBER":
                key = Literal(self._advance().value)
            else:
                # Could be a getter/setter or method
                key_tok = self._advance()
                key = Identifier(key_tok.value)

            # method shorthand: key(...) { ... }
            if self._cur.type == "(":
                params = self._parse_params()
                body = self._parse_block()
                fn = FunctionDeclaration(None, params, body, is_expression=True)
                props.append(Property(key, fn, computed=computed, method=True))
            elif self._eat(":"):
                val = self._parse_assignment_expr()
                props.append(Property(key, val, computed=computed))
            else:
                # shorthand {x} → {x: x}
                if isinstance(key, Identifier):
                    props.append(Property(key, Identifier(key.name), shorthand=True))
                else:
                    props.append(Property(key, key, shorthand=True))

            self._eat(",")
        self._expect("}")
        return ObjectExpression(props)
