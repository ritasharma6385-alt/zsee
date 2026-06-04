// Zsee does not copy Python syntax: it uses its own words and arrows.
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
