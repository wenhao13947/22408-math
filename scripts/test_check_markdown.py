import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("check_markdown.py")
SPEC = importlib.util.spec_from_file_location("check_markdown", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class MathDelimiterTests(unittest.TestCase):
    def test_balanced_display_math(self):
        self.assertEqual([], MODULE.find_math_delimiter_issues([(1, r"\[x+1\]")]))

    def test_tex_linebreak_spacing_is_not_a_delimiter(self):
        line = r"\begin{cases}x,&x>0,\\[5pt]0,&x=0.\end{cases}"
        self.assertEqual([], MODULE.find_math_delimiter_issues([(1, line)]))

    def test_unclosed_display_math_is_reported(self):
        issues = MODULE.find_math_delimiter_issues([(7, r"\[x+1")])
        self.assertEqual(1, len(issues))
        self.assertIn("未闭合", issues[0][2])

    def test_unmatched_closing_delimiter_is_reported(self):
        issues = MODULE.find_math_delimiter_issues([(9, r"x+1\]")])
        self.assertEqual(1, len(issues))
        self.assertIn("缺少匹配起始符", issues[0][2])


if __name__ == "__main__":
    unittest.main()
