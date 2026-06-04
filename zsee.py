#!/usr/bin/env python3
"""Zsee: a small interpreted programming language with its own syntax."""
from __future__ import annotations

from dataclasses import dataclass
import argparse
import sys
from typing import Any, Callable


class ZseeError(Exception):
    """Base error for Zsee failures."""


class ZseeSyntaxError(ZseeError):
    """Raised when source text cannot be parsed."""


class ZseeRuntimeError(ZseeError):
    """Raised when a program fails at runtime."""


KEYWORDS = {
    "bind",
    "say",
    "check",
    "otherwise",
    "loop",
    "spell",
    "give",
    "yes",
    "no",
    "nil",
    "both",
    "either",
    "flip",
}


@dataclass(frozen=True)
class Token:
    kind: str
    value: Any
    line: int
    column: int


class Lexer:
    def __init__(self, source: str):
        self.source = source
        self.index = 0
        self.line = 1
        self.column = 1

    def tokenize(self) -> list[Token]:
        tokens: list[Token] = []
        while not self._at_end():
            char = self._peek()
            if char in " \t\r":
                self._advance()
            elif char == "\n":
                self._advance_line()
            elif char == "/" and self._peek_next() == "/":
                self._skip_comment()
            elif char.isdigit():
                tokens.append(self._number())
            elif char == '"':
                tokens.append(self._string())
            elif char.isalpha() or char == "_":
                tokens.append(self._word())
            else:
                tokens.append(self._symbol())
        tokens.append(Token("EOF", "", self.line, self.column))
        return tokens

    def _at_end(self) -> bool:
        return self.index >= len(self.source)

    def _peek(self) -> str:
        return "\0" if self._at_end() else self.source[self.index]

    def _peek_next(self) -> str:
        next_index = self.index + 1
        return "\0" if next_index >= len(self.source) else self.source[next_index]

    def _advance(self) -> str:
        char = self.source[self.index]
        self.index += 1
        self.column += 1
        return char

    def _advance_line(self) -> None:
        self.index += 1
        self.line += 1
        self.column = 1

    def _skip_comment(self) -> None:
        while not self._at_end() and self._peek() != "\n":
            self._advance()

    def _number(self) -> Token:
        line, column = self.line, self.column
        start = self.index
        while self._peek().isdigit():
            self._advance()
        if self._peek() == "." and self._peek_next().isdigit():
            self._advance()
            while self._peek().isdigit():
                self._advance()
            return Token("NUMBER", float(self.source[start:self.index]), line, column)
        return Token("NUMBER", int(self.source[start:self.index]), line, column)

    def _string(self) -> Token:
        line, column = self.line, self.column
        self._advance()
        chars: list[str] = []
        escapes = {"n": "\n", "t": "\t", '"': '"', "\\": "\\"}
        while not self._at_end() and self._peek() != '"':
            char = self._advance()
            if char == "\n":
                raise ZseeSyntaxError(f"String cannot span lines at {line}:{column}")
            if char == "\\":
                escaped = self._advance()
                chars.append(escapes.get(escaped, escaped))
            else:
                chars.append(char)
        if self._at_end():
            raise ZseeSyntaxError(f"Unclosed string at {line}:{column}")
        self._advance()
        return Token("STRING", "".join(chars), line, column)

    def _word(self) -> Token:
        line, column = self.line, self.column
        start = self.index
        while self._peek().isalnum() or self._peek() == "_":
            self._advance()
        text = self.source[start:self.index]
        return Token(text.upper() if text in KEYWORDS else "IDENT", text, line, column)

    def _symbol(self) -> Token:
        line, column = self.line, self.column
        two = self.source[self.index : self.index + 2]
        if two in {":=", "<-", "==", "!=", "<=", ">="}:
            self.index += 2
            self.column += 2
            return Token(two, two, line, column)
        char = self._advance()
        if char in "{}(),;+*-/%<>=":
            return Token(char, char, line, column)
        raise ZseeSyntaxError(f"Unexpected character {char!r} at {line}:{column}")


@dataclass(frozen=True)
class Literal:
    value: Any


@dataclass(frozen=True)
class Variable:
    name: str


@dataclass(frozen=True)
class Unary:
    operator: str
    right: Any


@dataclass(frozen=True)
class Binary:
    left: Any
    operator: str
    right: Any


@dataclass(frozen=True)
class Call:
    name: str
    args: list[Any]


@dataclass(frozen=True)
class Bind:
    name: str
    expr: Any


@dataclass(frozen=True)
class Assign:
    name: str
    expr: Any


@dataclass(frozen=True)
class Say:
    expr: Any


@dataclass(frozen=True)
class Check:
    condition: Any
    then_body: list[Any]
    else_body: list[Any]


@dataclass(frozen=True)
class Loop:
    condition: Any
    body: list[Any]


@dataclass(frozen=True)
class Spell:
    name: str
    params: list[str]
    body: list[Any]


@dataclass(frozen=True)
class Give:
    expr: Any


@dataclass(frozen=True)
class ExprStmt:
    expr: Any


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.current = 0

    def parse(self) -> list[Any]:
        statements: list[Any] = []
        while not self._check("EOF"):
            statements.append(self._statement())
        return statements

    def _statement(self) -> Any:
        if self._match("BIND"):
            name = self._consume("IDENT", "Expected a name after 'bind'").value
            self._consume(":=", "Expected ':=' after bound name")
            expr = self._expression()
            self._consume(";", "Expected ';' after binding")
            return Bind(name, expr)
        if self._match("SAY"):
            expr = self._expression()
            self._consume(";", "Expected ';' after say")
            return Say(expr)
        if self._match("CHECK"):
            condition = self._expression()
            then_body = self._block()
            else_body: list[Any] = []
            if self._match("OTHERWISE"):
                else_body = self._block()
            return Check(condition, then_body, else_body)
        if self._match("LOOP"):
            condition = self._expression()
            return Loop(condition, self._block())
        if self._match("SPELL"):
            name = self._consume("IDENT", "Expected spell name").value
            self._consume("(", "Expected '(' after spell name")
            params: list[str] = []
            if not self._check(")"):
                while True:
                    params.append(self._consume("IDENT", "Expected parameter name").value)
                    if not self._match(","):
                        break
            self._consume(")", "Expected ')' after parameters")
            return Spell(name, params, self._block())
        if self._match("GIVE"):
            expr = self._expression()
            self._consume(";", "Expected ';' after give")
            return Give(expr)
        if self._check("IDENT") and self._check_next("<-"):
            name = self._advance().value
            self._advance()
            expr = self._expression()
            self._consume(";", "Expected ';' after assignment")
            return Assign(name, expr)
        expr = self._expression()
        self._consume(";", "Expected ';' after expression")
        return ExprStmt(expr)

    def _block(self) -> list[Any]:
        self._consume("{", "Expected '{' before block")
        statements: list[Any] = []
        while not self._check("}") and not self._check("EOF"):
            statements.append(self._statement())
        self._consume("}", "Expected '}' after block")
        return statements

    def _expression(self) -> Any:
        return self._either()

    def _either(self) -> Any:
        expr = self._both()
        while self._match("EITHER"):
            expr = Binary(expr, "either", self._both())
        return expr

    def _both(self) -> Any:
        expr = self._equality()
        while self._match("BOTH"):
            expr = Binary(expr, "both", self._equality())
        return expr

    def _equality(self) -> Any:
        expr = self._comparison()
        while self._match("==", "!="):
            operator = self._previous().kind
            expr = Binary(expr, operator, self._comparison())
        return expr

    def _comparison(self) -> Any:
        expr = self._term()
        while self._match("<", "<=", ">", ">="):
            operator = self._previous().kind
            expr = Binary(expr, operator, self._term())
        return expr

    def _term(self) -> Any:
        expr = self._factor()
        while self._match("+", "-"):
            operator = self._previous().kind
            expr = Binary(expr, operator, self._factor())
        return expr

    def _factor(self) -> Any:
        expr = self._unary()
        while self._match("*", "/", "%"):
            operator = self._previous().kind
            expr = Binary(expr, operator, self._unary())
        return expr

    def _unary(self) -> Any:
        if self._match("-", "FLIP"):
            return Unary(self._previous().kind.lower(), self._unary())
        return self._primary()

    def _primary(self) -> Any:
        if self._match("NUMBER", "STRING"):
            return Literal(self._previous().value)
        if self._match("YES"):
            return Literal(True)
        if self._match("NO"):
            return Literal(False)
        if self._match("NIL"):
            return Literal(None)
        if self._match("IDENT"):
            name = self._previous().value
            if self._match("("):
                args: list[Any] = []
                if not self._check(")"):
                    while True:
                        args.append(self._expression())
                        if not self._match(","):
                            break
                self._consume(")", "Expected ')' after call arguments")
                return Call(name, args)
            return Variable(name)
        if self._match("("):
            expr = self._expression()
            self._consume(")", "Expected ')' after expression")
            return expr
        token = self._peek()
        raise ZseeSyntaxError(f"Expected expression at {token.line}:{token.column}")

    def _match(self, *kinds: str) -> bool:
        if any(self._check(kind) for kind in kinds):
            self._advance()
            return True
        return False

    def _consume(self, kind: str, message: str) -> Token:
        if self._check(kind):
            return self._advance()
        token = self._peek()
        raise ZseeSyntaxError(f"{message} at {token.line}:{token.column}")

    def _check(self, kind: str) -> bool:
        return self._peek().kind == kind

    def _check_next(self, kind: str) -> bool:
        return self.current + 1 < len(self.tokens) and self.tokens[self.current + 1].kind == kind

    def _advance(self) -> Token:
        if not self._check("EOF"):
            self.current += 1
        return self._previous()

    def _peek(self) -> Token:
        return self.tokens[self.current]

    def _previous(self) -> Token:
        return self.tokens[self.current - 1]


class ReturnSignal(Exception):
    def __init__(self, value: Any):
        self.value = value


class Environment:
    def __init__(self, parent: Environment | None = None):
        self.parent = parent
        self.values: dict[str, Any] = {}

    def define(self, name: str, value: Any) -> None:
        self.values[name] = value

    def assign(self, name: str, value: Any) -> None:
        if name in self.values:
            self.values[name] = value
            return
        if self.parent is not None:
            self.parent.assign(name, value)
            return
        raise ZseeRuntimeError(f"Unknown name '{name}'")

    def get(self, name: str) -> Any:
        if name in self.values:
            return self.values[name]
        if self.parent is not None:
            return self.parent.get(name)
        raise ZseeRuntimeError(f"Unknown name '{name}'")


class Function:
    def __init__(self, params: list[str], body: list[Any], closure: Environment, interpreter: Interpreter):
        self.params = params
        self.body = body
        self.closure = closure
        self.interpreter = interpreter

    def __call__(self, args: list[Any]) -> Any:
        if len(args) != len(self.params):
            raise ZseeRuntimeError(f"Expected {len(self.params)} arguments but got {len(args)}")
        env = Environment(self.closure)
        for name, value in zip(self.params, args):
            env.define(name, value)
        try:
            self.interpreter.execute_block(self.body, env)
        except ReturnSignal as returned:
            return returned.value
        return None


class Interpreter:
    def __init__(self, output: Callable[[str], None] | None = None):
        self.output = output or print
        self.globals = Environment()
        self.environment = self.globals
        self._install_builtins()

    def _install_builtins(self) -> None:
        self.globals.define("text", lambda args: self.stringify(args[0]) if len(args) == 1 else self._arity("text", 1, len(args)))
        self.globals.define("number", lambda args: self._to_number(args))
        self.globals.define("size", lambda args: len(args[0]) if len(args) == 1 else self._arity("size", 1, len(args)))

    def _arity(self, name: str, expected: int, actual: int) -> None:
        raise ZseeRuntimeError(f"{name} expected {expected} arguments but got {actual}")

    def _to_number(self, args: list[Any]) -> int | float:
        if len(args) != 1:
            self._arity("number", 1, len(args))
        try:
            value = float(args[0])
        except (TypeError, ValueError) as exc:
            raise ZseeRuntimeError(f"Cannot convert {self.stringify(args[0])!r} to number") from exc
        return int(value) if value.is_integer() else value

    def interpret(self, statements: list[Any]) -> None:
        for statement in statements:
            self.execute(statement)

    def execute_block(self, statements: list[Any], environment: Environment) -> None:
        previous = self.environment
        self.environment = environment
        try:
            for statement in statements:
                self.execute(statement)
        finally:
            self.environment = previous

    def execute(self, statement: Any) -> None:
        if isinstance(statement, Bind):
            self.environment.define(statement.name, self.evaluate(statement.expr))
        elif isinstance(statement, Assign):
            self.environment.assign(statement.name, self.evaluate(statement.expr))
        elif isinstance(statement, Say):
            self.output(self.stringify(self.evaluate(statement.expr)))
        elif isinstance(statement, Check):
            branch = statement.then_body if self.truthy(self.evaluate(statement.condition)) else statement.else_body
            self.execute_block(branch, Environment(self.environment))
        elif isinstance(statement, Loop):
            while self.truthy(self.evaluate(statement.condition)):
                self.execute_block(statement.body, Environment(self.environment))
        elif isinstance(statement, Spell):
            self.environment.define(statement.name, Function(statement.params, statement.body, self.environment, self))
        elif isinstance(statement, Give):
            raise ReturnSignal(self.evaluate(statement.expr))
        elif isinstance(statement, ExprStmt):
            self.evaluate(statement.expr)
        else:
            raise ZseeRuntimeError(f"Unknown statement {statement!r}")

    def evaluate(self, expr: Any) -> Any:
        if isinstance(expr, Literal):
            return expr.value
        if isinstance(expr, Variable):
            return self.environment.get(expr.name)
        if isinstance(expr, Unary):
            right = self.evaluate(expr.right)
            if expr.operator == "-":
                self._require_number(right, "-")
                return -right
            if expr.operator == "flip":
                return not self.truthy(right)
        if isinstance(expr, Binary):
            left = self.evaluate(expr.left)
            if expr.operator == "both":
                return self.evaluate(expr.right) if self.truthy(left) else left
            if expr.operator == "either":
                return left if self.truthy(left) else self.evaluate(expr.right)
            right = self.evaluate(expr.right)
            return self._binary(left, expr.operator, right)
        if isinstance(expr, Call):
            callee = self.environment.get(expr.name)
            args = [self.evaluate(arg) for arg in expr.args]
            if not callable(callee):
                raise ZseeRuntimeError(f"'{expr.name}' is not callable")
            return callee(args)
        raise ZseeRuntimeError(f"Unknown expression {expr!r}")

    def _binary(self, left: Any, operator: str, right: Any) -> Any:
        if operator == "+":
            if isinstance(left, str) or isinstance(right, str):
                return self.stringify(left) + self.stringify(right)
            self._require_number(left, "+")
            self._require_number(right, "+")
            return left + right
        if operator == "-":
            self._require_number(left, "-")
            self._require_number(right, "-")
            return left - right
        if operator == "*":
            self._require_number(left, "*")
            self._require_number(right, "*")
            return left * right
        if operator == "/":
            self._require_number(left, "/")
            self._require_number(right, "/")
            if right == 0:
                raise ZseeRuntimeError("Cannot divide by zero")
            return left / right
        if operator == "%":
            self._require_number(left, "%")
            self._require_number(right, "%")
            return left % right
        if operator in {"<", "<=", ">", ">="}:
            self._require_number(left, operator)
            self._require_number(right, operator)
            return {"<": left < right, "<=": left <= right, ">": left > right, ">=": left >= right}[operator]
        if operator == "==":
            return left == right
        if operator == "!=":
            return left != right
        raise ZseeRuntimeError(f"Unknown operator '{operator}'")

    def _require_number(self, value: Any, operator: str) -> None:
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise ZseeRuntimeError(f"Operator '{operator}' needs numbers")

    def truthy(self, value: Any) -> bool:
        return bool(value)

    def stringify(self, value: Any) -> str:
        if value is True:
            return "yes"
        if value is False:
            return "no"
        if value is None:
            return "nil"
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value)


def run(source: str, output: Callable[[str], None] | None = None) -> None:
    tokens = Lexer(source).tokenize()
    statements = Parser(tokens).parse()
    Interpreter(output).interpret(statements)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run a Zsee program")
    parser.add_argument("file", nargs="?", help="Path to a .zs program. Reads stdin when omitted.")
    args = parser.parse_args(argv)
    try:
        source = open(args.file, encoding="utf-8").read() if args.file else sys.stdin.read()
        run(source)
    except OSError as exc:
        print(f"zsee: {exc}", file=sys.stderr)
        return 1
    except ZseeError as exc:
        print(f"zsee: {exc}", file=sys.stderr)
        return 65
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
