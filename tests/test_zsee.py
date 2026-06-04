import unittest

import zsee


class ZseeTests(unittest.TestCase):
    def capture(self, source):
        output = []
        zsee.run(source, output.append)
        return output

    def test_bind_assignment_and_loop(self):
        output = self.capture(
            """
            bind total := 0;
            bind i := 1;
            loop i <= 4 {
              total <- total + i;
              i <- i + 1;
            }
            say total;
            """
        )
        self.assertEqual(output, ["10"])

    def test_check_otherwise_and_boolean_words(self):
        output = self.capture(
            """
            bind ready := yes;
            check ready both flip no {
              say "go";
            } otherwise {
              say "stop";
            }
            """
        )
        self.assertEqual(output, ["go"])

    def test_spell_function_return(self):
        output = self.capture(
            """
            spell twice(x) {
              give x * 2;
            }
            say twice(9);
            """
        )
        self.assertEqual(output, ["18"])

    def test_builtin_conversion_and_size(self):
        output = self.capture('say number("4") + size("abc");')
        self.assertEqual(output, ["7"])

    def test_syntax_error_mentions_location(self):
        with self.assertRaises(zsee.ZseeSyntaxError) as raised:
            zsee.run("bind x = 1;")
        self.assertIn("Expected ':='", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
