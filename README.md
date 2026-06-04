# Zsee

Zsee is a small programming language implemented in Python. It deliberately avoids Python-like statement syntax by using its own vocabulary and punctuation:

- `bind name := value;` creates a value.
- `name <- value;` changes an existing value.
- `say value;` prints a value.
- `check condition { ... } otherwise { ... }` branches.
- `loop condition { ... }` repeats.
- `spell name(a, b) { give result; }` defines a function.
- `yes`, `no`, and `nil` are boolean/nothing literals.
- `both`, `either`, and `flip` are logical operators.
- `//` starts a comment.

## Example

```zsee
bind name := "Zsee";
say "hello, " + name + "!";

spell fib(n) {
  check n <= 1 {
    give n;
  } otherwise {
    give fib(n - 1) + fib(n - 2);
  }
}

bind i := 0;
loop i < 7 {
  say "fib(" + i + ") = " + fib(i);
  i <- i + 1;
}
```

Run it with:

```bash
python zsee.py examples/hello.zs
```

Or pipe source code through stdin:

```bash
printf 'say "hi";' | python zsee.py
```

## Built-ins

- `text(value)` converts a value to Zsee text.
- `number(value)` converts text or numeric values to a number.
- `size(value)` returns the length of a sized value such as text.

## Grammar sketch

```text
program     := statement* EOF
statement   := bind | assignment | say | check | loop | spell | give | expression ";"
bind        := "bind" IDENT ":=" expression ";"
assignment  := IDENT "<-" expression ";"
say         := "say" expression ";"
check       := "check" expression block ("otherwise" block)?
loop        := "loop" expression block
spell       := "spell" IDENT "(" parameters? ")" block
give        := "give" expression ";"
block       := "{" statement* "}"
```
