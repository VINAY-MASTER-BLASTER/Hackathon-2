"""
Runtime Module — JavaScript Interpreter Engine
================================================
Implements the AST evaluator (tree-walking interpreter), the environment
(scope chain), JavaScript value types, type-coercion rules, and all
built-in objects & prototype methods (Array, String, Math, Date, JSON,
console, etc.).
"""

from __future__ import annotations

import math
import random
import functools
from datetime import datetime
from typing import Any, List, Optional

from .lexer import Lexer
from .parser import (
    Parser, Node, Program, BlockStatement, VariableDeclaration,
    VariableDeclarator, FunctionDeclaration, Identifier, Literal,
    TemplateLiteral, ArrayExpression, ObjectExpression, Property,
    SpreadElement, BinaryExpression, LogicalExpression,
    UnaryExpression, UpdateExpression, AssignmentExpression,
    ConditionalExpression, SequenceExpression, CallExpression,
    NewExpression, MemberExpression, ArrowFunctionExpression,
    ThisExpression, ArrayPattern, ObjectPattern, AssignmentPattern,
    RestElement, ExpressionStatement, IfStatement, ForStatement,
    ForInStatement, ForOfStatement, WhileStatement, DoWhileStatement,
    SwitchStatement, SwitchCase, ReturnStatement, BreakStatement,
    ContinueStatement, ThrowStatement, TryStatement, CatchClause,
    ClassDeclaration, MethodDefinition,
)



# ═══════════════════════════════════════════════════════════════════════════
#  JS VALUE TYPES
# ═══════════════════════════════════════════════════════════════════════════

class _JSUndefined:
    """Singleton representing JavaScript's *undefined*."""
    _instance = None
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    def __bool__(self):  return False
    def __repr__(self): return "undefined"

class _JSNull:
    """Singleton representing JavaScript's *null*."""
    _instance = None
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    def __bool__(self):  return False
    def __repr__(self): return "null"

JS_UNDEFINED = _JSUndefined()
JS_NULL      = _JSNull()


class JSArray:
    """Wraps a Python list to represent a JavaScript Array."""
    def __init__(self, elements: list | None = None):
        self.elements: list = elements if elements is not None else []
    def __repr__(self):
        return f"JSArray({self.elements!r})"


class JSObject:
    """Wraps an ordered dict to represent a JavaScript plain object."""
    def __init__(self, properties: dict | None = None):
        self.properties: dict = properties if properties is not None else {}
    def __repr__(self):
        return f"JSObject({self.properties!r})"


class JSFunction:
    """A user-defined JavaScript function (declaration, expression, arrow)."""
    def __init__(self, name: str | None, params: list[Node],
                 body: Node, closure_env: "Environment",
                 is_arrow: bool = False):
        self.name = name
        self.params = params
        self.body = body
        self.closure_env = closure_env
        self.is_arrow = is_arrow
        self.prototype = JSObject()       # for constructor usage

    def __repr__(self):
        return f"[Function: {self.name or 'anonymous'}]"


class JSBuiltinFunction:
    """A built-in function implemented in Python."""
    def __init__(self, name: str, func):
        self.name = name
        self.func = func                  # (args, this_val) -> result
        self.prototype = JSObject()

    def __repr__(self):
        return f"[Function: {self.name}]"


class JSClassProto:
    """Prototype object for class instances."""
    def __init__(self, name, constructor, methods, static_methods, super_proto=None):
        self.name = name
        self.constructor = constructor
        self.methods = methods            # dict[str, JSFunction]
        self.static_methods = static_methods
        self.super_proto = super_proto


class JSInstance:
    """An instance of a class."""
    def __init__(self, proto: JSClassProto):
        self.proto = proto
        self.properties: dict = {}

    def __repr__(self):
        return f"{self.proto.name} {{{self.properties}}}"


# ═══════════════════════════════════════════════════════════════════════════
#  CONTROL-FLOW SIGNALS  (used as exceptions)
# ═══════════════════════════════════════════════════════════════════════════

class ReturnSignal(Exception):
    def __init__(self, value=None):
        self.value = value if value is not None else JS_UNDEFINED

class BreakSignal(Exception):
    pass

class ContinueSignal(Exception):
    pass

class ThrowSignal(Exception):
    def __init__(self, value):
        self.value = value


# ═══════════════════════════════════════════════════════════════════════════
#  ENVIRONMENT  (lexical scope chain)
# ═══════════════════════════════════════════════════════════════════════════

class Environment:
    """Represents a lexical scope with a reference to its parent."""
    __slots__ = ("parent", "variables", "constants", "is_function")

    def __init__(self, parent: Optional["Environment"] = None,
                 is_function: bool = False):
        self.parent = parent
        self.variables: dict[str, Any] = {}
        self.constants: set[str] = set()
        self.is_function = is_function

    def define(self, name: str, value, *, const: bool = False):
        self.variables[name] = value
        if const:
            self.constants.add(name)

    def get(self, name: str):
        if name in self.variables:
            return self.variables[name]
        if self.parent is not None:
            return self.parent.get(name)
        raise ThrowSignal(f"ReferenceError: {name} is not defined")

    def set(self, name: str, value):
        if name in self.variables:
            if name in self.constants:
                raise ThrowSignal(f"TypeError: Assignment to constant variable '{name}'")
            self.variables[name] = value
            return value
        if self.parent is not None:
            return self.parent.set(name, value)
        raise ThrowSignal(f"ReferenceError: {name} is not defined")

    def has(self, name: str) -> bool:
        if name in self.variables:
            return True
        return self.parent.has(name) if self.parent else False

    def define_var(self, name: str, value):
        """Define in nearest function/global scope (var-semantics)."""
        env = self
        while env.parent and not env.is_function:
            env = env.parent
        env.variables[name] = value


# ═══════════════════════════════════════════════════════════════════════════
#  INTERPRETER  (tree-walking evaluator)
# ═══════════════════════════════════════════════════════════════════════════

class Interpreter:
    """Evaluates an AST produced by the *Parser*."""

    def __init__(self):
        self.global_env = Environment(is_function=True)
        self._setup_globals()

    # -----------------------------------------------------------------
    #  Public interface
    # -----------------------------------------------------------------

    def execute(self, program: Program):
        self._hoist(program.body, self.global_env)
        for stmt in program.body:
            if isinstance(stmt, FunctionDeclaration) and not stmt.is_expression:
                continue  # already hoisted
            self._exec(stmt, self.global_env)

    # -----------------------------------------------------------------
    #  Dispatchers
    # -----------------------------------------------------------------

    def _exec(self, node: Node, env: Environment):
        name = type(node).__name__
        handler = getattr(self, f"_eval_{name}", None)
        if handler is None:
            raise ThrowSignal(f"Unsupported node type: {name}")
        return handler(node, env)

    # -----------------------------------------------------------------
    #  Hoisting
    # -----------------------------------------------------------------

    def _hoist(self, body: list[Node], env: Environment):
        for stmt in body:
            if isinstance(stmt, FunctionDeclaration) and not stmt.is_expression and stmt.id:
                fn = JSFunction(stmt.id.name, stmt.params, stmt.body, env)
                env.define(stmt.id.name, fn)

    # -----------------------------------------------------------------
    #  Statements
    # -----------------------------------------------------------------

    def _eval_Program(self, node: Program, env: Environment):
        result = JS_UNDEFINED
        self._hoist(node.body, env)
        for stmt in node.body:
            if isinstance(stmt, FunctionDeclaration) and not stmt.is_expression:
                continue
            result = self._exec(stmt, env)
        return result

    def _eval_BlockStatement(self, node: BlockStatement, env: Environment):
        block_env = Environment(parent=env)
        self._hoist(node.body, block_env)
        result = JS_UNDEFINED
        for stmt in node.body:
            if isinstance(stmt, FunctionDeclaration) and not stmt.is_expression:
                continue
            result = self._exec(stmt, block_env)
        return result

    def _eval_ExpressionStatement(self, node: ExpressionStatement, env: Environment):
        return self._exec(node.expression, env)

    def _eval_VariableDeclaration(self, node: VariableDeclaration, env: Environment):
        for decl in node.declarations:
            value = self._exec(decl.init, env) if decl.init else JS_UNDEFINED
            self._bind_pattern(decl.id, value, env, const=(node.kind == "const"),
                               use_var=(node.kind == "var"))
        return JS_UNDEFINED

    def _eval_IfStatement(self, node: IfStatement, env: Environment):
        if self.to_boolean(self._exec(node.test, env)):
            return self._exec(node.consequent, env)
        elif node.alternate:
            return self._exec(node.alternate, env)
        return JS_UNDEFINED

    def _eval_ForStatement(self, node: ForStatement, env: Environment):
        loop_env = Environment(parent=env)
        if node.init:
            self._exec(node.init, loop_env)
        while True:
            if node.test and not self.to_boolean(self._exec(node.test, loop_env)):
                break
            try:
                self._exec(node.body, loop_env)
            except BreakSignal:
                break
            except ContinueSignal:
                pass
            if node.update:
                self._exec(node.update, loop_env)
        return JS_UNDEFINED

    def _eval_ForInStatement(self, node: ForInStatement, env: Environment):
        obj = self._exec(node.right, env)
        keys = self._get_keys(obj)
        for key in keys:
            loop_env = Environment(parent=env)
            self._bind_for_left(node.left, key, loop_env)
            try:
                self._exec(node.body, loop_env)
            except BreakSignal:
                break
            except ContinueSignal:
                continue
        return JS_UNDEFINED

    def _eval_ForOfStatement(self, node: ForOfStatement, env: Environment):
        iterable = self._exec(node.right, env)
        items = self._to_iterable(iterable)
        for item in items:
            loop_env = Environment(parent=env)
            self._bind_for_left(node.left, item, loop_env)
            try:
                self._exec(node.body, loop_env)
            except BreakSignal:
                break
            except ContinueSignal:
                continue
        return JS_UNDEFINED

    def _eval_WhileStatement(self, node: WhileStatement, env: Environment):
        while self.to_boolean(self._exec(node.test, env)):
            try:
                self._exec(node.body, env)
            except BreakSignal:
                break
            except ContinueSignal:
                continue
        return JS_UNDEFINED

    def _eval_DoWhileStatement(self, node: DoWhileStatement, env: Environment):
        while True:
            try:
                self._exec(node.body, env)
            except BreakSignal:
                break
            except ContinueSignal:
                pass
            if not self.to_boolean(self._exec(node.test, env)):
                break
        return JS_UNDEFINED

    def _eval_SwitchStatement(self, node: SwitchStatement, env: Environment):
        disc = self._exec(node.discriminant, env)
        matched = False
        try:
            for case in node.cases:
                if not matched:
                    if case.test is None:
                        matched = True
                    else:
                        test_val = self._exec(case.test, env)
                        if self._strict_eq(disc, test_val):
                            matched = True
                if matched:
                    for stmt in case.consequent:
                        self._exec(stmt, env)
        except BreakSignal:
            pass
        return JS_UNDEFINED

    def _eval_ReturnStatement(self, node: ReturnStatement, env: Environment):
        val = self._exec(node.argument, env) if node.argument else JS_UNDEFINED
        raise ReturnSignal(val)

    def _eval_BreakStatement(self, _node, _env):
        raise BreakSignal()

    def _eval_ContinueStatement(self, _node, _env):
        raise ContinueSignal()

    def _eval_ThrowStatement(self, node: ThrowStatement, env: Environment):
        raise ThrowSignal(self._exec(node.argument, env))

    def _eval_TryStatement(self, node: TryStatement, env: Environment):
        try:
            self._eval_BlockStatement(node.block, env)
        except ThrowSignal as ts:
            if node.handler:
                catch_env = Environment(parent=env)
                if node.handler.param:
                    catch_env.define(node.handler.param.name, ts.value)
                self._eval_BlockStatement(node.handler.body, catch_env)
            elif not node.finalizer:
                raise
        finally:
            if node.finalizer:
                self._eval_BlockStatement(node.finalizer, env)
        return JS_UNDEFINED

    # -----------------------------------------------------------------
    #  Function declaration (as expression)
    # -----------------------------------------------------------------

    def _eval_FunctionDeclaration(self, node: FunctionDeclaration, env: Environment):
        fn = JSFunction(
            name=node.id.name if node.id else None,
            params=node.params,
            body=node.body,
            closure_env=env,
        )
        if node.id and not node.is_expression:
            env.define(node.id.name, fn)
        return fn

    # -----------------------------------------------------------------
    #  Expressions
    # -----------------------------------------------------------------

    def _eval_Identifier(self, node: Identifier, env: Environment):
        return env.get(node.name)

    def _eval_Literal(self, node: Literal, env: Environment):
        if node.kind == "null":
            return JS_NULL
        if node.kind == "undefined":
            return JS_UNDEFINED
        return node.value

    def _eval_TemplateLiteral(self, node: TemplateLiteral, env: Environment):
        parts: list[str] = []
        for tag, content in node.parts:
            if tag == "str":
                parts.append(content)
            else:
                sub_tokens = Lexer(content).tokenize()
                sub_ast = Parser(sub_tokens).parse()
                val = JS_UNDEFINED
                for s in sub_ast.body:
                    val = self._exec(s, env)
                parts.append(self.to_string(val))
        return "".join(parts)

    def _eval_ArrayExpression(self, node: ArrayExpression, env: Environment):
        elts: list = []
        for el in node.elements:
            if el is None:
                elts.append(JS_UNDEFINED)
            elif isinstance(el, SpreadElement):
                val = self._exec(el.argument, env)
                elts.extend(self._to_iterable(val))
            else:
                elts.append(self._exec(el, env))
        return JSArray(elts)

    def _eval_ObjectExpression(self, node: ObjectExpression, env: Environment):
        obj = JSObject()
        for prop in node.properties:
            if isinstance(prop, SpreadElement):
                src = self._exec(prop.argument, env)
                if isinstance(src, JSObject):
                    obj.properties.update(src.properties)
                elif isinstance(src, JSArray):
                    for i, v in enumerate(src.elements):
                        obj.properties[str(i)] = v
            else:
                if prop.computed:
                    key = self.to_string(self._exec(prop.key, env))
                elif isinstance(prop.key, Identifier):
                    key = prop.key.name
                else:
                    key = self.to_string(prop.key.value) if isinstance(prop.key, Literal) else str(prop.key)
                if prop.method:
                    fn = self._exec(prop.value, env)
                    fn.name = key
                    obj.properties[key] = fn
                else:
                    obj.properties[key] = self._exec(prop.value, env)
        return obj

    def _eval_SpreadElement(self, node: SpreadElement, env: Environment):
        return self._exec(node.argument, env)

    def _eval_BinaryExpression(self, node: BinaryExpression, env: Environment):
        left = self._exec(node.left, env)
        right = self._exec(node.right, env)
        return self._apply_binary(node.operator, left, right)

    def _eval_LogicalExpression(self, node: LogicalExpression, env: Environment):
        left = self._exec(node.left, env)
        if node.operator == "||":
            return left if self.to_boolean(left) else self._exec(node.right, env)
        if node.operator == "&&":
            return self._exec(node.right, env) if self.to_boolean(left) else left
        if node.operator == "??":
            return left if (left is not JS_NULL and left is not JS_UNDEFINED) else self._exec(node.right, env)
        raise ThrowSignal(f"Unknown logical operator: {node.operator}")

    def _eval_UnaryExpression(self, node: UnaryExpression, env: Environment):
        if node.operator == "typeof":
            try:
                val = self._exec(node.argument, env)
            except ThrowSignal:
                return "undefined"
            return self._typeof(val)
        if node.operator == "void":
            self._exec(node.argument, env)
            return JS_UNDEFINED
        if node.operator == "delete":
            if isinstance(node.argument, MemberExpression):
                obj = self._exec(node.argument.object, env)
                key = self._resolve_prop_key(node.argument, env)
                if isinstance(obj, JSObject):
                    obj.properties.pop(key, None)
                    return True
                if isinstance(obj, JSArray) and isinstance(key, int):
                    if 0 <= key < len(obj.elements):
                        obj.elements[key] = JS_UNDEFINED
                    return True
            return True
        arg = self._exec(node.argument, env)
        op = node.operator
        if op == "-":
            return -self.to_number(arg)
        if op == "+":
            return self.to_number(arg)
        if op == "!":
            return not self.to_boolean(arg)
        if op == "~":
            return ~int(self.to_number(arg))
        raise ThrowSignal(f"Unknown unary operator: {op}")

    def _eval_UpdateExpression(self, node: UpdateExpression, env: Environment):
        if isinstance(node.argument, Identifier):
            old = self.to_number(env.get(node.argument.name))
            new_val = old + 1 if node.operator == "++" else old - 1
            if isinstance(old, float) and new_val == int(new_val):
                new_val = int(new_val)
            env.set(node.argument.name, new_val)
            return old if not node.prefix else new_val
        if isinstance(node.argument, MemberExpression):
            obj = self._exec(node.argument.object, env)
            key = self._resolve_prop_key(node.argument, env)
            old = self.to_number(self._get_property(obj, key))
            new_val = old + 1 if node.operator == "++" else old - 1
            if isinstance(old, float) and new_val == int(new_val):
                new_val = int(new_val)
            self._set_property(obj, key, new_val)
            return old if not node.prefix else new_val
        raise ThrowSignal("Invalid update target")

    def _eval_AssignmentExpression(self, node: AssignmentExpression, env: Environment):
        rhs = self._exec(node.right, env)
        return self._do_assignment(node.operator, node.left, rhs, env)

    def _eval_ConditionalExpression(self, node: ConditionalExpression, env: Environment):
        if self.to_boolean(self._exec(node.test, env)):
            return self._exec(node.consequent, env)
        return self._exec(node.alternate, env)

    def _eval_SequenceExpression(self, node: SequenceExpression, env: Environment):
        result = JS_UNDEFINED
        for expr in node.expressions:
            result = self._exec(expr, env)
        return result

    def _eval_CallExpression(self, node: CallExpression, env: Environment):
        # Expand arguments (handle spread)
        args = self._expand_args(node.arguments, env)

        # Method call: obj.method(...)
        if isinstance(node.callee, MemberExpression):
            obj = self._exec(node.callee.object, env)
            key = self._resolve_prop_key(node.callee, env)
            return self._call_member(obj, key, args, env)

        callee = self._exec(node.callee, env)
        return self._call_value(callee, args, env)

    def _eval_NewExpression(self, node: NewExpression, env: Environment):
        args = self._expand_args(node.arguments, env)
        callee = self._exec(node.callee, env)

        # Class constructor
        if isinstance(callee, JSClassProto):
            inst = JSInstance(callee)
            if callee.constructor:
                self._call_function(callee.constructor, args, env, this=inst)
            return inst

        # Function as constructor
        if isinstance(callee, JSFunction):
            inst = JSObject()
            self._call_function(callee, args, env, this=inst)
            return inst

        # Builtin constructors
        if isinstance(callee, JSBuiltinFunction):
            return callee.func(args, JS_UNDEFINED)

        raise ThrowSignal(f"{callee} is not a constructor")

    def _eval_MemberExpression(self, node: MemberExpression, env: Environment):
        obj = self._exec(node.object, env)
        if obj is JS_UNDEFINED or obj is JS_NULL:
            key = self._resolve_prop_key(node, env)
            type_name = "null" if obj is JS_NULL else "undefined"
            raise ThrowSignal(
                f"TypeError: Cannot read properties of {type_name} (reading '{key}')")
        key = self._resolve_prop_key(node, env)
        return self._get_property(obj, key)

    def _eval_ArrowFunctionExpression(self, node: ArrowFunctionExpression, env: Environment):
        return JSFunction(None, node.params, node.body, env, is_arrow=True)

    def _eval_ThisExpression(self, _node, env: Environment):
        try:
            return env.get("this")
        except ThrowSignal:
            return JS_UNDEFINED

    def _eval_ClassDeclaration(self, node: ClassDeclaration, env: Environment):
        super_proto = None
        if node.super_class:
            super_proto = self._exec(node.super_class, env)

        methods = {}
        static_methods = {}
        constructor = None

        for md in node.body:
            fn = JSFunction(
                name=md.key.name if isinstance(md.key, Identifier) else None,
                params=md.value.params,
                body=md.value.body,
                closure_env=env,
            )
            key = md.key.name if isinstance(md.key, Identifier) else self.to_string(md.key.value)
            if md.kind == "constructor":
                constructor = fn
            elif md.is_static:
                static_methods[key] = fn
            else:
                methods[key] = fn

        proto = JSClassProto(
            name=node.id.name if node.id else "anonymous",
            constructor=constructor,
            methods=methods,
            static_methods=static_methods,
            super_proto=super_proto,
        )

        if node.id:
            env.define(node.id.name, proto)
        return proto

    # -----------------------------------------------------------------
    #  Helpers: property access
    # -----------------------------------------------------------------

    def _resolve_prop_key(self, member: MemberExpression, env: Environment):
        if member.computed:
            key = self._exec(member.property, env)
            if isinstance(key, (int, float)):
                if key == int(key):
                    return int(key)
            return self.to_string(key) if not isinstance(key, str) else key
        return member.property.name

    def _get_property(self, obj, key) -> Any:
        # --- Array ---
        if isinstance(obj, JSArray):
            if key == "length":
                return len(obj.elements)
            if isinstance(key, int) or (isinstance(key, str) and key.lstrip("-").isdigit()):
                idx = int(key)
                if idx < 0:
                    idx = len(obj.elements) + idx
                if 0 <= idx < len(obj.elements):
                    return obj.elements[idx]
                return JS_UNDEFINED
            if isinstance(key, str) and key in (
                "push", "pop", "shift", "unshift", "slice", "splice",
                "concat", "includes", "indexOf", "lastIndexOf", "sort",
                "reverse", "join", "map", "filter", "reduce", "reduceRight",
                "find", "findIndex", "some", "every", "forEach", "flat",
                "flatMap", "fill", "keys", "values", "entries", "toString",
                "at", "copyWithin",
            ):
                return ("__array_method__", obj, key)
            return JS_UNDEFINED

        # --- String ---
        if isinstance(obj, str):
            if key == "length":
                return len(obj)
            if isinstance(key, int) or (isinstance(key, str) and key.lstrip("-").isdigit()):
                idx = int(key)
                if 0 <= idx < len(obj):
                    return obj[idx]
                return JS_UNDEFINED
            if isinstance(key, str) and key in (
                "charAt", "charCodeAt", "codePointAt", "indexOf", "lastIndexOf",
                "includes", "startsWith", "endsWith", "slice", "substring",
                "toUpperCase", "toLowerCase", "trim", "trimStart", "trimEnd",
                "trimLeft", "trimRight", "split", "replace", "replaceAll",
                "repeat", "padStart", "padEnd", "match", "search", "concat",
                "at", "toString", "valueOf",
            ):
                return ("__string_method__", obj, key)
            return JS_UNDEFINED

        # --- Object ---
        if isinstance(obj, JSObject):
            k = str(key)
            return obj.properties.get(k, JS_UNDEFINED)

        # --- Class instance ---
        if isinstance(obj, JSInstance):
            k = str(key)
            if k in obj.properties:
                return obj.properties[k]
            # look up prototype chain
            proto = obj.proto
            while proto:
                if k in proto.methods:
                    return ("__instance_method__", obj, proto.methods[k])
                proto = proto.super_proto
            return JS_UNDEFINED

        # --- Class proto static ---
        if isinstance(obj, JSClassProto):
            k = str(key)
            if k in obj.static_methods:
                return ("__static_method__", obj, obj.static_methods[k])
            return JS_UNDEFINED

        # --- Number ---
        if isinstance(obj, (int, float)):
            if key == "toString":
                return ("__number_method__", obj, "toString")
            if key == "toFixed":
                return ("__number_method__", obj, "toFixed")
            return JS_UNDEFINED

        # --- Boolean ---
        if isinstance(obj, bool):
            if key == "toString":
                return ("__bool_method__", obj, "toString")
            return JS_UNDEFINED

        # --- Builtin function properties ---
        if isinstance(obj, (JSFunction, JSBuiltinFunction)):
            if key == "name":
                return obj.name or ""
            if key == "prototype":
                return obj.prototype
            if key == "length":
                return len(obj.params) if isinstance(obj, JSFunction) else 0
            if key == "call":
                return ("__func_method__", obj, "call")
            if key == "apply":
                return ("__func_method__", obj, "apply")
            if key == "bind":
                return ("__func_method__", obj, "bind")
            # Check static methods stored on prototype.properties
            # (e.g. Object.keys, Array.isArray, Array.from)
            if hasattr(obj, 'prototype') and isinstance(obj.prototype, JSObject):
                val = obj.prototype.properties.get(str(key), JS_UNDEFINED)
                if val is not JS_UNDEFINED:
                    return val
            return JS_UNDEFINED

        return JS_UNDEFINED

    def _set_property(self, obj, key, value):
        if isinstance(obj, JSArray):
            if key == "length":
                new_len = int(self.to_number(value))
                if new_len < len(obj.elements):
                    obj.elements = obj.elements[:new_len]
                else:
                    obj.elements.extend([JS_UNDEFINED] * (new_len - len(obj.elements)))
                return value
            if isinstance(key, int) or (isinstance(key, str) and key.lstrip("-").isdigit()):
                idx = int(key)
                if idx < 0:
                    return value
                while idx >= len(obj.elements):
                    obj.elements.append(JS_UNDEFINED)
                obj.elements[idx] = value
                return value
        if isinstance(obj, JSObject):
            obj.properties[str(key)] = value
            return value
        if isinstance(obj, JSInstance):
            obj.properties[str(key)] = value
            return value
        return value

    # -----------------------------------------------------------------
    #  Helpers: function calling
    # -----------------------------------------------------------------

    def _expand_args(self, arg_nodes: list[Node], env: Environment) -> list:
        result: list = []
        for a in arg_nodes:
            if isinstance(a, SpreadElement):
                val = self._exec(a.argument, env)
                result.extend(self._to_iterable(val))
            else:
                result.append(self._exec(a, env))
        return result

    def _call_value(self, callee, args: list, env: Environment, *, this=JS_UNDEFINED):
        if isinstance(callee, JSFunction):
            return self._call_function(callee, args, env, this=this)
        if isinstance(callee, JSBuiltinFunction):
            return callee.func(args, this)
        if isinstance(callee, JSClassProto):
            inst = JSInstance(callee)
            if callee.constructor:
                self._call_function(callee.constructor, args, env, this=inst)
            return inst
        if isinstance(callee, tuple) and callee[0] in (
                "__array_method__", "__string_method__", "__number_method__",
                "__bool_method__", "__instance_method__", "__func_method__",
                "__static_method__"):
            return self._dispatch_method_tuple(callee, args, env)
        raise ThrowSignal(f"TypeError: {self.to_string(callee)} is not a function")

    def _call_function(self, fn: JSFunction, args: list, _env: Environment,
                       *, this=JS_UNDEFINED):
        func_env = Environment(parent=fn.closure_env, is_function=True)
        if not fn.is_arrow:
            func_env.define("this", this)
        # bind params
        for i, param in enumerate(fn.params):
            if isinstance(param, RestElement):
                func_env.define(param.argument.name, JSArray(list(args[i:])))
                break
            elif isinstance(param, AssignmentPattern):
                val = args[i] if i < len(args) and args[i] is not JS_UNDEFINED else self._exec(param.right, func_env)
                self._bind_pattern(param.left, val, func_env)
            elif isinstance(param, Identifier):
                func_env.define(param.name, args[i] if i < len(args) else JS_UNDEFINED)
            else:
                self._bind_pattern(param, args[i] if i < len(args) else JS_UNDEFINED, func_env)
        func_env.define("arguments", JSArray(list(args)))
        try:
            if isinstance(fn.body, BlockStatement):
                self._eval_BlockStatement(fn.body, func_env)
            else:
                return self._exec(fn.body, func_env)
        except ReturnSignal as rs:
            return rs.value
        return JS_UNDEFINED

    def _call_member(self, obj, key, args: list, env: Environment):
        prop = self._get_property(obj, key)
        if isinstance(prop, tuple):
            return self._dispatch_method_tuple(prop, args, env)
        if isinstance(prop, (JSFunction, JSBuiltinFunction)):
            return self._call_value(prop, args, env, this=obj)
        raise ThrowSignal(f"TypeError: {self.to_string(obj)}.{key} is not a function")

    def _dispatch_method_tuple(self, tup, args, env):
        tag = tup[0]
        if tag == "__array_method__":
            return self._call_array_method(tup[1], tup[2], args, env)
        if tag == "__string_method__":
            return self._call_string_method(tup[1], tup[2], args, env)
        if tag == "__number_method__":
            return self._call_number_method(tup[1], tup[2], args, env)
        if tag == "__bool_method__":
            return self._call_bool_method(tup[1], tup[2], args, env)
        if tag == "__instance_method__":
            return self._call_function(tup[2], args, env, this=tup[1])
        if tag == "__func_method__":
            return self._call_func_method(tup[1], tup[2], args, env)
        if tag == "__static_method__":
            return self._call_function(tup[2], args, env, this=tup[1])
        raise ThrowSignal("Internal error")

    # -----------------------------------------------------------------
    #  Helpers: assignment & binding
    # -----------------------------------------------------------------

    def _do_assignment(self, op: str, target: Node, rhs, env: Environment):
        if op != "=":
            old = self._exec(target, env)
            base_op = op[:-1]       # += → +, **= → **
            rhs = self._apply_binary(base_op, old, rhs)

        if isinstance(target, Identifier):
            env.set(target.name, rhs)
            return rhs
        if isinstance(target, MemberExpression):
            obj = self._exec(target.object, env)
            key = self._resolve_prop_key(target, env)
            self._set_property(obj, key, rhs)
            return rhs
        if isinstance(target, (ArrayPattern, ObjectPattern)):
            self._bind_pattern(target, rhs, env)
            return rhs
        raise ThrowSignal("Invalid assignment target")

    def _bind_pattern(self, pat: Node, value, env: Environment,
                      *, const: bool = False, use_var: bool = False):
        if isinstance(pat, Identifier):
            if use_var:
                env.define_var(pat.name, value)
            else:
                env.define(pat.name, value, const=const)
        elif isinstance(pat, ArrayPattern):
            items = self._to_iterable(value)
            for i, el in enumerate(pat.elements):
                if el is None:
                    continue
                if isinstance(el, RestElement):
                    self._bind_pattern(el.argument, JSArray(list(items[i:])), env, const=const, use_var=use_var)
                    break
                elif isinstance(el, AssignmentPattern):
                    v = items[i] if i < len(items) else JS_UNDEFINED
                    if v is JS_UNDEFINED:
                        v = self._exec(el.right, env)
                    self._bind_pattern(el.left, v, env, const=const, use_var=use_var)
                else:
                    v = items[i] if i < len(items) else JS_UNDEFINED
                    self._bind_pattern(el, v, env, const=const, use_var=use_var)
        elif isinstance(pat, ObjectPattern):
            for prop in pat.properties:
                if isinstance(prop, RestElement):
                    used_keys = set()
                    for p in pat.properties:
                        if isinstance(p, Property):
                            used_keys.add(p.key.name if isinstance(p.key, Identifier) else str(p.key))
                    rest = JSObject()
                    if isinstance(value, JSObject):
                        for k, v in value.properties.items():
                            if k not in used_keys:
                                rest.properties[k] = v
                    self._bind_pattern(prop.argument, rest, env, const=const, use_var=use_var)
                elif isinstance(prop, Property):
                    key = prop.key.name if isinstance(prop.key, Identifier) else str(prop.key)
                    v = self._get_property(value, key)
                    target = prop.value
                    if isinstance(target, AssignmentPattern):
                        if v is JS_UNDEFINED:
                            v = self._exec(target.right, env)
                        self._bind_pattern(target.left, v, env, const=const, use_var=use_var)
                    else:
                        self._bind_pattern(target, v, env, const=const, use_var=use_var)

    def _bind_for_left(self, left: Node, value, env: Environment):
        if isinstance(left, VariableDeclaration):
            decl = left.declarations[0]
            self._bind_pattern(decl.id, value, env)
        elif isinstance(left, Identifier):
            env.set(left.name, value)
        elif isinstance(left, (ExpressionStatement,)):
            if isinstance(left.expression, Identifier):
                env.set(left.expression.name, value)

    # -----------------------------------------------------------------
    #  Binary operator implementation
    # -----------------------------------------------------------------

    def _apply_binary(self, op: str, left, right):
        # --- Addition / concatenation ---
        if op == "+":
            if isinstance(left, str) or isinstance(right, str):
                return self.to_string(left) + self.to_string(right)
            if isinstance(left, (JSArray, JSObject)) or isinstance(right, (JSArray, JSObject)):
                return self.to_string(left) + self.to_string(right)
            l, r = self.to_number(left), self.to_number(right)
            result = l + r
            if isinstance(l, int) and isinstance(r, int):
                return result
            if isinstance(result, float) and result == int(result) and not (math.isinf(result) or math.isnan(result)):
                return int(result)
            return result

        # --- Numeric operators ---
        l = self.to_number(left)
        r = self.to_number(right)

        if op == "-":   return l - r
        if op == "*":
            res = l * r
            if isinstance(l, int) and isinstance(r, int):
                return res
            return res
        if op == "/":
            if r == 0:
                if l == 0: return float("nan")
                return float("inf") if l > 0 else float("-inf")
            res = l / r
            if res == int(res) and not math.isinf(res):
                return int(res)
            return res
        if op == "%":
            if r == 0: return float("nan")
            res = l % r
            # Handle JS modulo sign convention
            if isinstance(l, float) or isinstance(r, float):
                return math.fmod(l, r)
            return res
        if op == "**":
            res = l ** r
            if isinstance(l, int) and isinstance(r, int) and r >= 0:
                return int(res)
            if isinstance(res, float) and res == int(res) and not math.isinf(res):
                return int(res)
            return res

        # --- Comparison ---
        if op == "===": return self._strict_eq(left, right)
        if op == "!==": return not self._strict_eq(left, right)
        if op == "==":  return self._loose_eq(left, right)
        if op == "!=":  return not self._loose_eq(left, right)
        if op == "<":   return self._compare(left, right) < 0
        if op == ">":   return self._compare(left, right) > 0
        if op == "<=":  return self._compare(left, right) <= 0
        if op == ">=":  return self._compare(left, right) >= 0

        # --- Bitwise ---
        li, ri = int(self.to_number(left)), int(self.to_number(right))
        if op == "&":   return li & ri
        if op == "|":   return li | ri
        if op == "^":   return li ^ ri
        if op == "<<":  return li << (ri & 0x1F)
        if op == ">>":  return li >> (ri & 0x1F)
        if op == ">>>":
            if li < 0:
                li = li + (1 << 32)
            return (li >> (ri & 0x1F)) & 0xFFFFFFFF

        # --- instanceof ---
        if op == "instanceof":
            if isinstance(right, JSClassProto):
                if isinstance(left, JSInstance):
                    proto = left.proto
                    while proto:
                        if proto is right:
                            return True
                        proto = proto.super_proto
                return False
            return False

        # --- in ---
        if op == "in":
            key = self.to_string(left)
            if isinstance(right, JSObject):
                return key in right.properties
            if isinstance(right, JSArray):
                return key.isdigit() and int(key) < len(right.elements)
            return False

        raise ThrowSignal(f"Unknown binary operator: {op}")

    # -----------------------------------------------------------------
    #  Equality & comparison helpers
    # -----------------------------------------------------------------

    def _strict_eq(self, a, b) -> bool:
        if isinstance(a, bool) and isinstance(b, bool):
            return a == b
        if isinstance(a, bool) or isinstance(b, bool):
            return False
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            if math.isnan(a) or math.isnan(b):
                return False
            return float(a) == float(b)
        if isinstance(a, str) and isinstance(b, str):
            return a == b
        if a is JS_NULL and b is JS_NULL:
            return True
        if a is JS_UNDEFINED and b is JS_UNDEFINED:
            return True
        return a is b

    def _loose_eq(self, a, b) -> bool:
        if (a is JS_NULL or a is JS_UNDEFINED) and (b is JS_NULL or b is JS_UNDEFINED):
            return True
        if (a is JS_NULL or a is JS_UNDEFINED) or (b is JS_NULL or b is JS_UNDEFINED):
            return False
        if type(a) == type(b):
            return self._strict_eq(a, b)
        if isinstance(a, bool):
            return self._loose_eq(self.to_number(a), b)
        if isinstance(b, bool):
            return self._loose_eq(a, self.to_number(b))
        if isinstance(a, (int, float)) and isinstance(b, str):
            return self._loose_eq(a, self.to_number(b))
        if isinstance(a, str) and isinstance(b, (int, float)):
            return self._loose_eq(self.to_number(a), b)
        if isinstance(a, (int, float)) and not isinstance(a, bool):
            if isinstance(b, (int, float)) and not isinstance(b, bool):
                return float(a) == float(b)
        return self._strict_eq(a, b)

    def _compare(self, a, b):
        if isinstance(a, str) and isinstance(b, str):
            return (a > b) - (a < b)
        na, nb = self.to_number(a), self.to_number(b)
        if math.isnan(na) or math.isnan(nb):
            return 0  # NaN comparisons
        return (na > nb) - (na < nb)

    # -----------------------------------------------------------------
    #  Type conversion (public)
    # -----------------------------------------------------------------

    def to_number(self, value) -> int | float:
        if isinstance(value, bool):
            return 1 if value else 0
        if isinstance(value, int):
            return value
        if isinstance(value, float):
            return value
        if isinstance(value, str):
            s = value.strip()
            if s == "":
                return 0
            if s == "Infinity" or s == "+Infinity":
                return float("inf")
            if s == "-Infinity":
                return float("-inf")
            try:
                v = float(s)
                if v == int(v) and "." not in s and "e" not in s.lower() and abs(v) < 2**53:
                    return int(v)
                return v
            except ValueError:
                return float("nan")
        if value is JS_NULL:
            return 0
        if value is JS_UNDEFINED:
            return float("nan")
        if isinstance(value, JSArray):
            if len(value.elements) == 0:
                return 0
            if len(value.elements) == 1:
                return self.to_number(value.elements[0])
            return float("nan")
        return float("nan")

    def to_string(self, value) -> str:
        if isinstance(value, str):
            return value
        if isinstance(value, bool):
            return "true" if value else "false"
        if isinstance(value, int):
            return str(value)
        if isinstance(value, float):
            if math.isnan(value):
                return "NaN"
            if math.isinf(value):
                return "Infinity" if value > 0 else "-Infinity"
            if value == 0:
                return "0"
            if value == int(value) and abs(value) < 1e20:
                return str(int(value))
            # Mimic JS number formatting — use repr for correct precision
            s = repr(value)
            # Remove trailing zeros after decimal but keep at least one digit
            return s
        if value is JS_NULL:
            return "null"
        if value is JS_UNDEFINED:
            return "undefined"
        if isinstance(value, JSArray):
            return ",".join(self.to_string(el) for el in value.elements)
        if isinstance(value, JSObject):
            return "[object Object]"
        if isinstance(value, (JSFunction, JSBuiltinFunction)):
            name = value.name or "anonymous"
            return f"function {name}() {{ [native code] }}"
        if isinstance(value, JSInstance):
            return "[object Object]"
        if isinstance(value, JSClassProto):
            return f"class {value.name} {{}}"
        return str(value)

    def to_boolean(self, value) -> bool:
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            if isinstance(value, bool):
                return value
            return value != 0 and not math.isnan(value)
        if isinstance(value, str):
            return len(value) > 0
        if value is JS_NULL or value is JS_UNDEFINED:
            return False
        return True

    def _typeof(self, value) -> str:
        if value is JS_UNDEFINED:
            return "undefined"
        if value is JS_NULL:
            return "object"
        if isinstance(value, bool):
            return "boolean"
        if isinstance(value, (int, float)):
            return "number"
        if isinstance(value, str):
            return "string"
        if isinstance(value, (JSFunction, JSBuiltinFunction)):
            return "function"
        return "object"

    # -----------------------------------------------------------------
    #  Iterables
    # -----------------------------------------------------------------

    def _to_iterable(self, value) -> list:
        if isinstance(value, JSArray):
            return list(value.elements)
        if isinstance(value, str):
            return list(value)
        if isinstance(value, JSObject):
            return list(value.properties.values())
        return []

    def _get_keys(self, obj) -> list:
        if isinstance(obj, JSObject):
            return list(obj.properties.keys())
        if isinstance(obj, JSArray):
            return [str(i) for i in range(len(obj.elements))]
        if isinstance(obj, str):
            return [str(i) for i in range(len(obj))]
        return []

    # ═══════════════════════════════════════════════════════════════════
    #  ARRAY METHODS
    # ═══════════════════════════════════════════════════════════════════

    def _call_callback(self, fn, args, env):
        if isinstance(fn, JSFunction):
            return self._call_function(fn, args, env)
        if isinstance(fn, JSBuiltinFunction):
            return fn.func(args, JS_UNDEFINED)
        raise ThrowSignal("TypeError: callback is not a function")

    def _call_array_method(self, arr: JSArray, method: str, args: list,
                           env: Environment):
        m = method
        if m == "push":
            arr.elements.extend(args)
            return len(arr.elements)
        if m == "pop":
            return arr.elements.pop() if arr.elements else JS_UNDEFINED
        if m == "shift":
            return arr.elements.pop(0) if arr.elements else JS_UNDEFINED
        if m == "unshift":
            for i, a in enumerate(args):
                arr.elements.insert(i, a)
            return len(arr.elements)
        if m == "reverse":
            arr.elements.reverse()
            return arr
        if m == "join":
            sep = self.to_string(args[0]) if args else ","
            return sep.join(self.to_string(el) for el in arr.elements)
        if m == "slice":
            start = int(self.to_number(args[0])) if args else 0
            if start < 0:
                start = max(0, len(arr.elements) + start)
            end = int(self.to_number(args[1])) if len(args) > 1 else len(arr.elements)
            if end < 0:
                end = max(0, len(arr.elements) + end)
            return JSArray(arr.elements[start:end])
        if m == "splice":
            start = int(self.to_number(args[0])) if args else 0
            if start < 0:
                start = max(0, len(arr.elements) + start)
            dc = int(self.to_number(args[1])) if len(args) > 1 else len(arr.elements) - start
            items = args[2:]
            removed = arr.elements[start:start + dc]
            arr.elements[start:start + dc] = items
            return JSArray(removed)
        if m == "concat":
            result = list(arr.elements)
            for a in args:
                if isinstance(a, JSArray):
                    result.extend(a.elements)
                else:
                    result.append(a)
            return JSArray(result)
        if m == "includes":
            target = args[0] if args else JS_UNDEFINED
            from_idx = int(self.to_number(args[1])) if len(args) > 1 else 0
            if from_idx < 0:
                from_idx = max(0, len(arr.elements) + from_idx)
            for i in range(from_idx, len(arr.elements)):
                if self._strict_eq(arr.elements[i], target):
                    return True
            return False
        if m == "indexOf":
            target = args[0] if args else JS_UNDEFINED
            from_idx = int(self.to_number(args[1])) if len(args) > 1 else 0
            if from_idx < 0:
                from_idx = max(0, len(arr.elements) + from_idx)
            for i in range(from_idx, len(arr.elements)):
                if self._strict_eq(arr.elements[i], target):
                    return i
            return -1
        if m == "lastIndexOf":
            target = args[0] if args else JS_UNDEFINED
            from_idx = int(self.to_number(args[1])) if len(args) > 1 else len(arr.elements) - 1
            for i in range(from_idx, -1, -1):
                if self._strict_eq(arr.elements[i], target):
                    return i
            return -1
        if m == "sort":
            if args and (isinstance(args[0], JSFunction) or isinstance(args[0], JSBuiltinFunction)):
                compare_fn = args[0]
                def comparator(a, b):
                    r = self._call_callback(compare_fn, [a, b], env)
                    return int(self.to_number(r))
                arr.elements.sort(key=functools.cmp_to_key(comparator))
            else:
                arr.elements.sort(key=lambda x: self.to_string(x))
            return arr
        if m == "map":
            cb = args[0]; result = []
            for i, el in enumerate(arr.elements):
                result.append(self._call_callback(cb, [el, i, arr], env))
            return JSArray(result)
        if m == "filter":
            cb = args[0]; result = []
            for i, el in enumerate(arr.elements):
                if self.to_boolean(self._call_callback(cb, [el, i, arr], env)):
                    result.append(el)
            return JSArray(result)
        if m == "reduce":
            cb = args[0]
            acc = args[1] if len(args) > 1 else None
            start_i = 0
            if acc is None:
                if not arr.elements:
                    raise ThrowSignal("TypeError: Reduce of empty array with no initial value")
                acc = arr.elements[0]
                start_i = 1
            for i in range(start_i, len(arr.elements)):
                acc = self._call_callback(cb, [acc, arr.elements[i], i, arr], env)
            return acc
        if m == "reduceRight":
            cb = args[0]
            acc = args[1] if len(args) > 1 else None
            start_i = len(arr.elements) - 1
            if acc is None:
                if not arr.elements:
                    raise ThrowSignal("TypeError: Reduce of empty array with no initial value")
                acc = arr.elements[start_i]
                start_i -= 1
            for i in range(start_i, -1, -1):
                acc = self._call_callback(cb, [acc, arr.elements[i], i, arr], env)
            return acc
        if m == "find":
            cb = args[0]
            for i, el in enumerate(arr.elements):
                if self.to_boolean(self._call_callback(cb, [el, i, arr], env)):
                    return el
            return JS_UNDEFINED
        if m == "findIndex":
            cb = args[0]
            for i, el in enumerate(arr.elements):
                if self.to_boolean(self._call_callback(cb, [el, i, arr], env)):
                    return i
            return -1
        if m == "some":
            cb = args[0]
            for i, el in enumerate(arr.elements):
                if self.to_boolean(self._call_callback(cb, [el, i, arr], env)):
                    return True
            return False
        if m == "every":
            cb = args[0]
            for i, el in enumerate(arr.elements):
                if not self.to_boolean(self._call_callback(cb, [el, i, arr], env)):
                    return False
            return True
        if m == "forEach":
            cb = args[0]
            for i, el in enumerate(arr.elements):
                self._call_callback(cb, [el, i, arr], env)
            return JS_UNDEFINED
        if m == "flat":
            depth = int(self.to_number(args[0])) if args else 1
            return JSArray(self._flatten(arr.elements, depth))
        if m == "flatMap":
            cb = args[0]; result = []
            for i, el in enumerate(arr.elements):
                val = self._call_callback(cb, [el, i, arr], env)
                if isinstance(val, JSArray):
                    result.extend(val.elements)
                else:
                    result.append(val)
            return JSArray(result)
        if m == "fill":
            value = args[0] if args else JS_UNDEFINED
            start = int(self.to_number(args[1])) if len(args) > 1 else 0
            end = int(self.to_number(args[2])) if len(args) > 2 else len(arr.elements)
            if start < 0: start = max(0, len(arr.elements) + start)
            if end < 0: end = max(0, len(arr.elements) + end)
            for i in range(start, min(end, len(arr.elements))):
                arr.elements[i] = value
            return arr
        if m == "keys":
            return JSArray(list(range(len(arr.elements))))
        if m == "values":
            return JSArray(list(arr.elements))
        if m == "entries":
            return JSArray([JSArray([i, el]) for i, el in enumerate(arr.elements)])
        if m == "toString":
            return ",".join(self.to_string(el) for el in arr.elements)
        if m == "at":
            idx = int(self.to_number(args[0])) if args else 0
            if idx < 0:
                idx = len(arr.elements) + idx
            if 0 <= idx < len(arr.elements):
                return arr.elements[idx]
            return JS_UNDEFINED
        if m == "copyWithin":
            target_idx = int(self.to_number(args[0])) if args else 0
            start = int(self.to_number(args[1])) if len(args) > 1 else 0
            end = int(self.to_number(args[2])) if len(args) > 2 else len(arr.elements)
            seq = arr.elements[start:end]
            for i, v in enumerate(seq):
                if target_idx + i < len(arr.elements):
                    arr.elements[target_idx + i] = v
            return arr
        raise ThrowSignal(f"TypeError: arr.{m} is not a function")

    def _flatten(self, elts, depth):
        result = []
        for el in elts:
            if isinstance(el, JSArray) and depth > 0:
                result.extend(self._flatten(el.elements, depth - 1))
            else:
                result.append(el)
        return result

    # ═══════════════════════════════════════════════════════════════════
    #  STRING METHODS
    # ═══════════════════════════════════════════════════════════════════

    def _call_string_method(self, s: str, method: str, args: list,
                            env: Environment):
        m = method
        if m == "charAt":
            idx = int(self.to_number(args[0])) if args else 0
            return s[idx] if 0 <= idx < len(s) else ""
        if m == "charCodeAt":
            idx = int(self.to_number(args[0])) if args else 0
            return ord(s[idx]) if 0 <= idx < len(s) else float("nan")
        if m == "codePointAt":
            idx = int(self.to_number(args[0])) if args else 0
            return ord(s[idx]) if 0 <= idx < len(s) else JS_UNDEFINED
        if m == "indexOf":
            search = self.to_string(args[0]) if args else "undefined"
            from_idx = int(self.to_number(args[1])) if len(args) > 1 else 0
            return s.find(search, max(0, from_idx))
        if m == "lastIndexOf":
            search = self.to_string(args[0]) if args else "undefined"
            from_idx = int(self.to_number(args[1])) if len(args) > 1 else len(s)
            return s.rfind(search, 0, from_idx + len(search))
        if m == "includes":
            search = self.to_string(args[0]) if args else "undefined"
            pos = int(self.to_number(args[1])) if len(args) > 1 else 0
            return search in s[pos:]
        if m == "startsWith":
            search = self.to_string(args[0]) if args else "undefined"
            pos = int(self.to_number(args[1])) if len(args) > 1 else 0
            return s[pos:].startswith(search)
        if m == "endsWith":
            search = self.to_string(args[0]) if args else "undefined"
            if len(args) > 1:
                end_pos = int(self.to_number(args[1]))
                return s[:end_pos].endswith(search)
            return s.endswith(search)
        if m == "slice":
            start = int(self.to_number(args[0])) if args else 0
            if start < 0:
                start = max(0, len(s) + start)
            if len(args) > 1:
                end = int(self.to_number(args[1]))
                if end < 0:
                    end = max(0, len(s) + end)
                return s[start:end]
            return s[start:]
        if m == "substring":
            start = int(self.to_number(args[0])) if args else 0
            start = max(0, min(start, len(s)))
            if len(args) > 1:
                end = int(self.to_number(args[1]))
                end = max(0, min(end, len(s)))
                if start > end:
                    start, end = end, start
                return s[start:end]
            return s[start:]
        if m == "toUpperCase":
            return s.upper()
        if m == "toLowerCase":
            return s.lower()
        if m == "trim":
            return s.strip()
        if m == "trimStart" or m == "trimLeft":
            return s.lstrip()
        if m == "trimEnd" or m == "trimRight":
            return s.rstrip()
        if m == "split":
            if not args or args[0] is JS_UNDEFINED:
                return JSArray([s])
            sep = self.to_string(args[0])
            limit = int(self.to_number(args[1])) if len(args) > 1 else -1
            if sep == "":
                parts = list(s)
            elif limit >= 0:
                parts = s.split(sep, limit)
            else:
                parts = s.split(sep)
            return JSArray(parts)
        if m == "replace":
            search = self.to_string(args[0]) if args else ""
            repl = args[1] if len(args) > 1 else JS_UNDEFINED
            if isinstance(repl, (JSFunction, JSBuiltinFunction)):
                idx = s.find(search)
                if idx == -1:
                    return s
                match_val = search
                replacement = self.to_string(self._call_callback(repl, [match_val, idx, s], env))
                return s[:idx] + replacement + s[idx + len(search):]
            return s.replace(search, self.to_string(repl), 1)
        if m == "replaceAll":
            search = self.to_string(args[0]) if args else ""
            repl = args[1] if len(args) > 1 else JS_UNDEFINED
            if isinstance(repl, (JSFunction, JSBuiltinFunction)):
                result_parts = []
                last_idx = 0
                if search == "":
                    # Special case: replace at every position
                    for i in range(len(s) + 1):
                        replacement = self.to_string(self._call_callback(repl, ["", i, s], env))
                        result_parts.append(replacement)
                        if i < len(s):
                            result_parts.append(s[i])
                    return "".join(result_parts)
                idx = s.find(search, last_idx)
                while idx != -1:
                    result_parts.append(s[last_idx:idx])
                    replacement = self.to_string(self._call_callback(repl, [search, idx, s], env))
                    result_parts.append(replacement)
                    last_idx = idx + len(search)
                    idx = s.find(search, last_idx)
                result_parts.append(s[last_idx:])
                return "".join(result_parts)
            return s.replace(search, self.to_string(repl))
        if m == "repeat":
            count = int(self.to_number(args[0])) if args else 0
            return s * max(0, count)
        if m == "padStart":
            tlen = int(self.to_number(args[0])) if args else 0
            pad = self.to_string(args[1]) if len(args) > 1 else " "
            if not pad:
                return s
            while len(s) < tlen:
                s = pad + s
            return s[:tlen] if len(s) > tlen else s
        if m == "padEnd":
            tlen = int(self.to_number(args[0])) if args else 0
            pad = self.to_string(args[1]) if len(args) > 1 else " "
            if not pad:
                return s
            while len(s) < tlen:
                s = s + pad
            return s[:tlen] if len(s) > tlen else s
        if m == "concat":
            result = s
            for a in args:
                result += self.to_string(a)
            return result
        if m == "at":
            idx = int(self.to_number(args[0])) if args else 0
            if idx < 0:
                idx = len(s) + idx
            return s[idx] if 0 <= idx < len(s) else JS_UNDEFINED
        if m == "match" or m == "search":
            return JS_NULL
        if m == "toString" or m == "valueOf":
            return s
        raise ThrowSignal(f"TypeError: str.{m} is not a function")

    # ═══════════════════════════════════════════════════════════════════
    #  NUMBER / BOOL / FUNCTION METHODS
    # ═══════════════════════════════════════════════════════════════════

    def _call_number_method(self, num, method, args, env):
        if method == "toString":
            radix = int(self.to_number(args[0])) if args else 10
            if radix == 10:
                return self.to_string(num)
            n = int(num)
            if radix == 16:
                return hex(n)[2:]
            if radix == 2:
                return bin(n)[2:]
            if radix == 8:
                return oct(n)[2:]
            # General radix conversion
            if n == 0:
                return "0"
            digits = "0123456789abcdefghijklmnopqrstuvwxyz"
            result = []
            neg = n < 0
            n = abs(n)
            while n > 0:
                result.append(digits[n % radix])
                n //= radix
            if neg:
                result.append("-")
            return "".join(reversed(result))
        if method == "toFixed":
            digits = int(self.to_number(args[0])) if args else 0
            return f"{float(num):.{digits}f}"
        raise ThrowSignal(f"TypeError: num.{method} is not a function")

    def _call_bool_method(self, val, method, args, env):
        if method == "toString":
            return "true" if val else "false"
        raise ThrowSignal(f"TypeError: bool.{method} is not a function")

    def _call_func_method(self, fn, method, args, env):
        if method == "call":
            this_val = args[0] if args else JS_UNDEFINED
            call_args = args[1:]
            return self._call_value(fn, call_args, env, this=this_val)
        if method == "apply":
            this_val = args[0] if args else JS_UNDEFINED
            call_args = self._to_iterable(args[1]) if len(args) > 1 else []
            return self._call_value(fn, call_args, env, this=this_val)
        if method == "bind":
            this_val = args[0] if args else JS_UNDEFINED
            bound_args = args[1:]
            def bound(a, _t):
                return self._call_value(fn, bound_args + a, env, this=this_val)
            return JSBuiltinFunction(fn.name or "bound", bound)
        raise ThrowSignal(f"TypeError: fn.{method} is not a function")

    # ═══════════════════════════════════════════════════════════════════
    #  GLOBAL SETUP — built-in objects
    # ═══════════════════════════════════════════════════════════════════

    def _setup_globals(self):
        g = self.global_env

        # --- console ---
        console = JSObject({
            "log":   JSBuiltinFunction("log",   self._console_log),
            "error": JSBuiltinFunction("error", self._console_log),
            "warn":  JSBuiltinFunction("warn",  self._console_log),
            "info":  JSBuiltinFunction("info",  self._console_log),
            "dir":   JSBuiltinFunction("dir",   self._console_log),
        })
        g.define("console", console)

        # --- Math ---
        math_obj = JSObject({
            "PI":      math.pi,
            "E":       math.e,
            "LN2":     math.log(2),
            "LN10":    math.log(10),
            "LOG2E":   math.log2(math.e),
            "LOG10E":  math.log10(math.e),
            "SQRT2":   math.sqrt(2),
            "SQRT1_2": math.sqrt(0.5),
            "floor":   JSBuiltinFunction("floor",   lambda a, _: self._math_int(math.floor, a)),
            "ceil":    JSBuiltinFunction("ceil",    lambda a, _: self._math_int(math.ceil, a)),
            "round":   JSBuiltinFunction("round",   lambda a, _: self._math_int(self._js_round, a)),
            "trunc":   JSBuiltinFunction("trunc",   lambda a, _: self._math_int(math.trunc, a)),
            "abs":     JSBuiltinFunction("abs",     lambda a, _: abs(self.to_number(a[0]))),
            "sqrt":    JSBuiltinFunction("sqrt",    lambda a, _: math.sqrt(self.to_number(a[0]))),
            "cbrt":    JSBuiltinFunction("cbrt",    lambda a, _: self.to_number(a[0]) ** (1/3)),
            "pow":     JSBuiltinFunction("pow",     lambda a, _: self._pow(a)),
            "min":     JSBuiltinFunction("min",     lambda a, _: min((self.to_number(x) for x in a), default=float("inf"))),
            "max":     JSBuiltinFunction("max",     lambda a, _: max((self.to_number(x) for x in a), default=float("-inf"))),
            "random":  JSBuiltinFunction("random",  lambda a, _: random.random()),
            "sign":    JSBuiltinFunction("sign",    lambda a, _: self._sign(a)),
            "log":     JSBuiltinFunction("log",     lambda a, _: math.log(self.to_number(a[0]))),
            "log2":    JSBuiltinFunction("log2",    lambda a, _: math.log2(self.to_number(a[0]))),
            "log10":   JSBuiltinFunction("log10",   lambda a, _: math.log10(self.to_number(a[0]))),
            "sin":     JSBuiltinFunction("sin",     lambda a, _: math.sin(self.to_number(a[0]))),
            "cos":     JSBuiltinFunction("cos",     lambda a, _: math.cos(self.to_number(a[0]))),
            "tan":     JSBuiltinFunction("tan",     lambda a, _: math.tan(self.to_number(a[0]))),
            "asin":    JSBuiltinFunction("asin",    lambda a, _: math.asin(self.to_number(a[0]))),
            "acos":    JSBuiltinFunction("acos",    lambda a, _: math.acos(self.to_number(a[0]))),
            "atan":    JSBuiltinFunction("atan",    lambda a, _: math.atan(self.to_number(a[0]))),
            "atan2":   JSBuiltinFunction("atan2",   lambda a, _: math.atan2(self.to_number(a[0]), self.to_number(a[1]))),
            "hypot":   JSBuiltinFunction("hypot",   lambda a, _: math.hypot(*(self.to_number(x) for x in a))),
        })
        g.define("Math", math_obj)

        # --- Global functions ---
        g.define("parseInt",   JSBuiltinFunction("parseInt",   self._builtin_parseInt))
        g.define("parseFloat", JSBuiltinFunction("parseFloat", self._builtin_parseFloat))
        g.define("isNaN",      JSBuiltinFunction("isNaN",      lambda a, _: math.isnan(self.to_number(a[0])) if a else True))
        g.define("isFinite",   JSBuiltinFunction("isFinite",   lambda a, _: math.isfinite(self.to_number(a[0])) if a else False))
        g.define("Number",     JSBuiltinFunction("Number",     self._builtin_Number))
        g.define("String",     JSBuiltinFunction("String",     self._builtin_String))
        g.define("Boolean",    JSBuiltinFunction("Boolean",    lambda a, _: self.to_boolean(a[0]) if a else False))

        # Array constructor / static methods
        array_ctor = JSBuiltinFunction("Array", self._builtin_Array)
        array_ctor.prototype.properties["isArray"] = JSBuiltinFunction("isArray",
            lambda a, _: isinstance(a[0], JSArray) if a else False)
        array_ctor.prototype.properties["from"] = JSBuiltinFunction("from", self._array_from)
        array_ctor.prototype.properties["of"] = JSBuiltinFunction("of",
            lambda a, _: JSArray(list(a)))
        g.define("Array", array_ctor)

        # Object constructor / static methods
        obj_ctor = JSBuiltinFunction("Object", self._builtin_Object)
        obj_ctor.prototype.properties["keys"] = JSBuiltinFunction("keys",
            lambda a, _: JSArray(list(a[0].properties.keys())) if a and isinstance(a[0], JSObject) else JSArray([]))
        obj_ctor.prototype.properties["values"] = JSBuiltinFunction("values",
            lambda a, _: JSArray(list(a[0].properties.values())) if a and isinstance(a[0], JSObject) else JSArray([]))
        obj_ctor.prototype.properties["entries"] = JSBuiltinFunction("entries",
            lambda a, _: JSArray([JSArray([k, v]) for k, v in a[0].properties.items()]) if a and isinstance(a[0], JSObject) else JSArray([]))
        obj_ctor.prototype.properties["assign"] = JSBuiltinFunction("assign", self._object_assign)
        obj_ctor.prototype.properties["freeze"] = JSBuiltinFunction("freeze", lambda a, _: a[0] if a else JS_UNDEFINED)
        obj_ctor.prototype.properties["create"] = JSBuiltinFunction("create", lambda a, _: JSObject())
        obj_ctor.prototype.properties["defineProperty"] = JSBuiltinFunction("defineProperty", self._object_define_prop)
        obj_ctor.prototype.properties["hasOwnProperty"] = JSBuiltinFunction("hasOwnProperty",
            lambda a, _: self.to_string(a[0]) in _.properties if isinstance(_, JSObject) and a else False)
        g.define("Object", obj_ctor)

        # JSON
        json_obj = JSObject({
            "stringify": JSBuiltinFunction("stringify", self._json_stringify),
            "parse":     JSBuiltinFunction("parse",     self._json_parse),
        })
        g.define("JSON", json_obj)

        # Date constructor
        g.define("Date", JSBuiltinFunction("Date", self._builtin_Date))

        # Global constants
        g.define("NaN",       float("nan"))
        g.define("Infinity",  float("inf"))
        g.define("undefined", JS_UNDEFINED)
        g.define("null",      JS_NULL)

        # Utility
        g.define("setTimeout",  JSBuiltinFunction("setTimeout",  lambda a, _: JS_UNDEFINED))
        g.define("setInterval", JSBuiltinFunction("setInterval", lambda a, _: JS_UNDEFINED))
        g.define("clearTimeout", JSBuiltinFunction("clearTimeout", lambda a, _: JS_UNDEFINED))
        g.define("clearInterval", JSBuiltinFunction("clearInterval", lambda a, _: JS_UNDEFINED))
        g.define("alert",       JSBuiltinFunction("alert", lambda a, _: JS_UNDEFINED))
        g.define("prompt",      JSBuiltinFunction("prompt", lambda a, _: JS_NULL))

    # -----------------------------------------------------------------
    #  console.log
    # -----------------------------------------------------------------

    def _console_log(self, args, _this):
        parts = [self._display(a) for a in args]
        print(" ".join(parts))
        return JS_UNDEFINED

    def _display(self, value):
        """Format a value for console.log (same as toString for most)."""
        if isinstance(value, str):
            return value
        return self.to_string(value)

    # -----------------------------------------------------------------
    #  Math helpers
    # -----------------------------------------------------------------

    def _math_int(self, fn, args):
        if not args:
            return float("nan")
        n = self.to_number(args[0])
        if math.isnan(n) or math.isinf(n):
            return n
        result = fn(n)
        return int(result) if isinstance(result, float) and result == int(result) else result

    @staticmethod
    def _js_round(n):
        if n - math.floor(n) == 0.5:
            return math.ceil(n)  # JS rounds 0.5 up
        return round(n)

    def _pow(self, args):
        base = self.to_number(args[0])
        exp = self.to_number(args[1]) if len(args) > 1 else float("nan")
        result = base ** exp
        if isinstance(result, complex):
            return float("nan")
        if isinstance(result, float) and result == int(result) and not math.isinf(result):
            return int(result)
        return result

    def _sign(self, args):
        n = self.to_number(args[0]) if args else float("nan")
        if math.isnan(n):
            return float("nan")
        if n > 0: return 1
        if n < 0: return -1
        return 0

    # -----------------------------------------------------------------
    #  Global function implementations
    # -----------------------------------------------------------------

    def _builtin_parseInt(self, args, _this):
        if not args:
            return float("nan")
        s = self.to_string(args[0]).strip()
        radix = int(self.to_number(args[1])) if len(args) > 1 and args[1] is not JS_UNDEFINED else 0
        if not s:
            return float("nan")
        neg = False
        if s[0] in ("+", "-"):
            neg = s[0] == "-"
            s = s[1:]
        if radix == 0:
            if s.startswith("0x") or s.startswith("0X"):
                radix = 16; s = s[2:]
            else:
                radix = 10
        if radix < 2 or radix > 36:
            return float("nan")
        digits = "0123456789abcdefghijklmnopqrstuvwxyz"[:radix]
        result = 0; found = False
        for ch in s.lower():
            if ch not in digits:
                break
            result = result * radix + digits.index(ch)
            found = True
        if not found:
            return float("nan")
        return -result if neg else result

    def _builtin_parseFloat(self, args, _this):
        if not args:
            return float("nan")
        s = self.to_string(args[0]).strip()
        num_str = ""
        for ch in s:
            if ch.isdigit() or ch in ".+-eE":
                num_str += ch
            else:
                break
        if not num_str:
            return float("nan")
        try:
            return float(num_str)
        except ValueError:
            return float("nan")

    def _builtin_Number(self, args, _this):
        if not args:
            return 0
        return self.to_number(args[0])

    def _builtin_String(self, args, _this):
        if not args:
            return ""
        return self.to_string(args[0])

    def _builtin_Array(self, args, _this):
        if len(args) == 1 and isinstance(args[0], (int, float)):
            return JSArray([JS_UNDEFINED] * int(args[0]))
        return JSArray(list(args))

    def _builtin_Object(self, args, _this):
        if args and isinstance(args[0], JSObject):
            return args[0]
        return JSObject()

    def _builtin_Date(self, args, _this):
        now = datetime.now()
        date_obj = JSObject()
        if not args:
            ts = now.timestamp() * 1000
        elif len(args) == 1:
            ts = self.to_number(args[0])
        else:
            parts = [int(self.to_number(a)) if i < len(args) else 0 for i, a in enumerate(args)]
            while len(parts) < 7:
                parts.append(0)
            try:
                dt = datetime(parts[0], max(1, parts[1] + 1), max(1, parts[2]),
                              parts[3], parts[4], parts[5])
                ts = dt.timestamp() * 1000
            except (ValueError, OverflowError):
                ts = float("nan")

        date_obj.properties["__timestamp__"] = ts

        date_obj.properties["getTime"] = JSBuiltinFunction("getTime",
            lambda a, _: ts)
        date_obj.properties["getFullYear"] = JSBuiltinFunction("getFullYear",
            lambda a, _: datetime.fromtimestamp(ts / 1000).year if not math.isnan(ts) else float("nan"))
        date_obj.properties["getMonth"] = JSBuiltinFunction("getMonth",
            lambda a, _: datetime.fromtimestamp(ts / 1000).month - 1 if not math.isnan(ts) else float("nan"))
        date_obj.properties["getDate"] = JSBuiltinFunction("getDate",
            lambda a, _: datetime.fromtimestamp(ts / 1000).day if not math.isnan(ts) else float("nan"))
        date_obj.properties["getDay"] = JSBuiltinFunction("getDay",
            lambda a, _: datetime.fromtimestamp(ts / 1000).weekday() if not math.isnan(ts) else float("nan"))
        date_obj.properties["getHours"] = JSBuiltinFunction("getHours",
            lambda a, _: datetime.fromtimestamp(ts / 1000).hour if not math.isnan(ts) else float("nan"))
        date_obj.properties["getMinutes"] = JSBuiltinFunction("getMinutes",
            lambda a, _: datetime.fromtimestamp(ts / 1000).minute if not math.isnan(ts) else float("nan"))
        date_obj.properties["getSeconds"] = JSBuiltinFunction("getSeconds",
            lambda a, _: datetime.fromtimestamp(ts / 1000).second if not math.isnan(ts) else float("nan"))
        date_obj.properties["getMilliseconds"] = JSBuiltinFunction("getMilliseconds",
            lambda a, _: int(ts % 1000) if not math.isnan(ts) else float("nan"))
        date_obj.properties["toISOString"] = JSBuiltinFunction("toISOString",
            lambda a, _: datetime.fromtimestamp(ts / 1000).isoformat() if not math.isnan(ts) else "Invalid Date")
        date_obj.properties["toString"] = JSBuiltinFunction("toString",
            lambda a, _: str(datetime.fromtimestamp(ts / 1000)) if not math.isnan(ts) else "Invalid Date")
        date_obj.properties["toLocaleDateString"] = JSBuiltinFunction("toLocaleDateString",
            lambda a, _: datetime.fromtimestamp(ts / 1000).strftime("%m/%d/%Y") if not math.isnan(ts) else "Invalid Date")
        date_obj.properties["valueOf"] = JSBuiltinFunction("valueOf",
            lambda a, _: ts)

        # Static method Date.now()
        date_obj.properties["now"] = JSBuiltinFunction("now",
            lambda a, _: int(datetime.now().timestamp() * 1000))

        return date_obj

    # --- Array.from ---
    def _array_from(self, args, _this):
        if not args:
            return JSArray()
        src = args[0]
        map_fn = args[1] if len(args) > 1 else None
        items = self._to_iterable(src)
        if map_fn:
            items = [self._call_callback(map_fn, [el, i], Environment()) for i, el in enumerate(items)]
        return JSArray(items)

    # --- Object.assign ---
    def _object_assign(self, args, _this):
        if not args:
            return JSObject()
        target = args[0]
        for src in args[1:]:
            if isinstance(src, JSObject):
                for k, v in src.properties.items():
                    self._set_property(target, k, v)
            elif isinstance(src, JSArray):
                for i, v in enumerate(src.elements):
                    self._set_property(target, str(i), v)
        return target

    # --- Object.defineProperty ---
    def _object_define_prop(self, args, _this):
        if len(args) < 3:
            return args[0] if args else JS_UNDEFINED
        obj = args[0]
        key = self.to_string(args[1])
        desc = args[2]
        if isinstance(desc, JSObject):
            val = desc.properties.get("value", JS_UNDEFINED)
            self._set_property(obj, key, val)
        return obj

    # --- JSON ---
    def _json_stringify(self, args, _this):
        if not args:
            return JS_UNDEFINED
        val = args[0]
        return self._json_ser(val)

    def _json_ser(self, val):
        if val is JS_UNDEFINED:
            return JS_UNDEFINED
        if val is JS_NULL:
            return "null"
        if isinstance(val, bool):
            return "true" if val else "false"
        if isinstance(val, (int, float)):
            if math.isnan(val) or math.isinf(val):
                return "null"
            return self.to_string(val)
        if isinstance(val, str):
            # Escape
            s = val.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r")
            return f'"{s}"'
        if isinstance(val, JSArray):
            items = [self._json_ser(el) for el in val.elements]
            items = ["null" if i is JS_UNDEFINED else i for i in items]
            return "[" + ",".join(items) + "]"
        if isinstance(val, (JSObject, JSInstance)):
            props = val.properties if isinstance(val, JSObject) else val.properties
            pairs = []
            for k, v in props.items():
                sv = self._json_ser(v)
                if sv is not JS_UNDEFINED:
                    pairs.append(f'"{k}":{sv}')
            return "{" + ",".join(pairs) + "}"
        return JS_UNDEFINED

    def _json_parse(self, args, _this):
        import json as _json
        if not args:
            raise ThrowSignal("SyntaxError: Unexpected end of JSON input")
        s = self.to_string(args[0])
        try:
            py_val = _json.loads(s)
        except _json.JSONDecodeError as e:
            raise ThrowSignal(f"SyntaxError: {e}")
        return self._py_to_js(py_val)

    def _py_to_js(self, val):
        if val is None:
            return JS_NULL
        if isinstance(val, bool):
            return val
        if isinstance(val, (int, float)):
            return val
        if isinstance(val, str):
            return val
        if isinstance(val, list):
            return JSArray([self._py_to_js(v) for v in val])
        if isinstance(val, dict):
            return JSObject({k: self._py_to_js(v) for k, v in val.items()})
        return JS_UNDEFINED
