import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("check_markdown.py")
SPEC = importlib.util.spec_from_file_location("check_markdown", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class MathDelimiterTests(unittest.TestCase):

    def test_link_in_code_fence_is_ignored(self):
        fence = chr(96) * 3
        source = fence + "md\n[not a real link](missing.md)\n" + fence + "\n"
        self.assertEqual([], MODULE.extract_markdown_links(source))

    def test_reference_link_is_extracted(self):
        source = "[guide][ref]\n\n[ref]: ./guide.md\n"
        self.assertEqual([(1, "./guide.md")], MODULE.extract_markdown_links(source))

    def test_nested_parentheses_in_destination_are_extracted(self):
        source = "[guide](docs/chapter_(a).md)\n"
        self.assertEqual([(1, "docs/chapter_(a).md")], MODULE.extract_markdown_links(source))



    def test_standalone_display_dollar_block_is_accepted(self):
        source = [(1, "$$"), (2, "x+1"), (3, "$$")]
        self.assertEqual([], MODULE.find_math_delimiter_issues(source))
        self.assertEqual([], MODULE.find_non_standalone_display_delimiters(source))


    def test_display_block_does_not_create_unclosed_inline_dollars(self):
        source = [(1, "$$"), (2, r"0<u_n<\\int_0^1 t^n dt"), (3, "$$")]
        self.assertEqual([], MODULE.find_math_delimiter_issues(source))

    def test_inline_math_after_display_block_is_checked_independently(self):
        source = [(1, "$$"), (2, "x+1"), (3, "$$"), (4, "Value $x+1$")]
        self.assertEqual([], MODULE.find_math_delimiter_issues(source))

    def test_unclosed_display_dollar_math_is_rejected(self):
        issues = MODULE.find_math_delimiter_issues([(1, "$$"), (2, "x+1")])
        self.assertTrue(any("块级数学定界符" in issue[2] for issue in issues))

    def test_balanced_inline_dollar_math(self):
        self.assertEqual([], MODULE.find_math_delimiter_issues([(1, "$x+1$")]))

    def test_unclosed_inline_dollar_math_is_reported(self):
        issues = MODULE.find_math_delimiter_issues([(2, "$x+1")])
        self.assertTrue(any("行内数学定界符" in issue[2] for issue in issues))

    def test_duplicate_heading_slugs_get_suffixes(self):
        source = "# Intro\n\n# Intro\n"
        self.assertEqual({"intro", "intro-1"}, MODULE.extract_heading_slugs(source))





    def test_double_underscores_inside_urls_are_not_emphasis(self):
        line = "[PDF](https://example.com/__local/ABCD/file.pdf)"
        self.assertEqual([], MODULE.find_emphasis_boundary_issues([(1, line)]))

    def test_adjacent_bold_spans_do_not_overlap(self):
        line = "**积分区域** 与 **被积函数**。"
        self.assertEqual([], MODULE.find_emphasis_boundary_issues([(1, line)]))


    def test_whitespace_inside_bold_markers_is_reported(self):
        line = "| **总分** | ** 100** |"
        self.assertEqual(1, len(MODULE.find_emphasis_boundary_issues([(1, line)])))

    def test_absolute_value_bars_inside_table_math_are_rejected(self):
        lines = [
            (1, "| 类型 | 表达式 |"),
            (2, "|---|---|"),
            (3, "| 结论 | $|\\int f|\\le\\int|f|$ |"),
        ]
        issues = MODULE.find_table_math_pipe_issues(lines)
        self.assertEqual(1, len(issues))
        self.assertIn("列分隔符", issues[0][2])

    def test_lvert_rvert_inside_table_math_are_accepted(self):
        lines = [
            (1, "| 类型 | 表达式 |"),
            (2, "|---|---|"),
            (3, "| 结论 | $\\lvert\\int f\\rvert\\le\\int\\lvert f\\rvert$ |"),
        ]
        self.assertEqual([], MODULE.find_table_math_pipe_issues(lines))

    def test_absolute_value_bars_in_prose_are_not_table_errors(self):
        lines = [(1, "若 $|f(x)|\\le M$，则可用夹逼。")]
        self.assertEqual([], MODULE.find_table_math_pipe_issues(lines))

    def test_tex_delimiter_commands_need_a_word_boundary(self):
        bad = MODULE.find_tex_command_boundary_issues([(1, "$\\lvertx\\rvert+ A\\midb$")])
        self.assertEqual(1, len(bad))

    def test_tex_delimiter_commands_with_spaces_are_accepted(self):
        good = MODULE.find_tex_command_boundary_issues([(1, "$\\lvert x\\rvert + A\\mid b$")])
        self.assertEqual([], good)

    def test_bold_label_without_space_is_reported(self):
        line = "**标签：**后续文字"
        self.assertEqual(1, len(MODULE.find_emphasis_boundary_issues([(1, line)])))

    def test_one_line_display_dollar_block_is_accepted(self):
        self.assertEqual([], MODULE.find_non_standalone_display_delimiters([(1, "$$ x^2 $$")]))

    def test_display_dollars_embedded_in_prose_are_rejected(self):
        issues = MODULE.find_non_standalone_display_delimiters([(1, "Text $$ x^2 $$ continues.")])
        self.assertEqual(1, len(issues))

    def test_indented_display_math_in_list_is_accepted(self):
        # GitHub renders standalone $$ blocks nested in list items; keep this supported form.
        issues = MODULE.find_non_standalone_display_delimiters([(1, "  $$"), (2, "  x^2"), (3, "  $$")])
        self.assertEqual([], issues)

    def test_top_level_display_dollar_is_accepted(self):
        self.assertEqual([], MODULE.find_non_standalone_display_delimiters([(1, "$")]))


    def test_valid_math_fence_is_accepted(self):
        fence = chr(96) * 3
        source = fence + "math\n\\frac{a}{b}+x^2\n" + fence + "\n"
        self.assertEqual([], MODULE.find_math_fence_issues(source))

    def test_indented_math_fence_is_rejected(self):
        fence = chr(96) * 3
        source = "- item\n  " + fence + "math\n  x^2\n  " + fence + "\n"
        issues = MODULE.find_math_fence_issues(source)
        self.assertTrue(any("缩进列表" in issue[2] for issue in issues))

    def test_unbalanced_math_fence_braces_are_rejected(self):
        fence = chr(96) * 3
        source = fence + "math\n\\frac{a}{b\n" + fence + "\n"
        self.assertTrue(any("花括号不平衡" in issue[2] for issue in MODULE.find_math_fence_issues(source)))

    def test_math_fence_must_not_contain_dollar_delimiters(self):
        fence = chr(96) * 3
        source = fence + "math\n$x+1$\n" + fence + "\n"
        self.assertTrue(any("不应再次包裹" in issue[2] for issue in MODULE.find_math_fence_issues(source)))

    def test_tex_row_spacing_inside_math_fence_is_not_a_delimiter(self):
        fence = chr(96) * 3
        source = fence + "math\n\\begin{cases}x,&x>0,\\\\[5pt]0,&x=0.\\end{cases}\n" + fence + "\n"
        self.assertEqual([], MODULE.find_math_fence_issues(source))

    def test_legacy_display_delimiter_inside_math_fence_is_rejected(self):
        fence = chr(96) * 3
        source = fence + "math\n\\[x+1\\]\n" + fence + "\n"
        self.assertTrue(any("不应再次包裹" in issue[2] for issue in MODULE.find_math_fence_issues(source)))

    def test_empty_display_math_block_is_rejected(self):
        display = chr(36) * 2
        issues = MODULE.find_math_delimiter_issues([(1, display), (2, display)])
        self.assertTrue(any("内容不能为空" in issue[2] for issue in issues))

    def test_nonempty_single_line_display_math_is_accepted(self):
        display = chr(36) * 2
        self.assertEqual([], MODULE.find_math_delimiter_issues([(1, display + "x^2" + display)]))

    def test_display_delimiters_in_inline_code_are_ignored(self):
        tick = chr(96)
        line = "Literal " + tick + "$$" + tick + " marker."
        self.assertEqual([], MODULE.find_non_standalone_display_delimiters([(1, line)]))

    def test_github_legacy_math_delimiters_are_rejected(self):
        issues = MODULE.find_github_unsupported_math_delimiters([(1, r"Use \(x+1\) here.")])
        self.assertEqual(1, len(issues))
        self.assertIn("GitHub 公式", issues[0][2])

    def test_tex_linebreak_spacing_is_not_rejected(self):
        line = r"\begin{cases}x,&x>0,\\[5pt]0,&x=0.\end{cases}"
        self.assertEqual([], MODULE.find_github_unsupported_math_delimiters([(1, line)]))

    def test_legacy_delimiters_inside_code_span_are_ignored(self):
        tick = chr(96)
        line = "Use " + tick + r"\(x+1\)" + tick + " as a literal example."
        self.assertEqual([], MODULE.find_github_unsupported_math_delimiters([(1, line)]))

    def test_balanced_legacy_display_math_is_rejected(self):
        issues = MODULE.find_github_unsupported_math_delimiters([(1, r"\[x+1\]")])
        self.assertEqual(1, len(issues))

    def test_tex_linebreak_spacing_is_not_a_delimiter(self):
        line = r"\begin{cases}x,&x>0,\\[5pt]0,&x=0.\end{cases}"
        self.assertEqual([], MODULE.find_math_delimiter_issues([(1, line)]))

    def test_unclosed_legacy_display_math_is_reported(self):
        issues = MODULE.find_math_delimiter_issues([(7, r"\[x+1")])
        self.assertEqual(1, len(issues))
        self.assertIn("未闭合", issues[0][2])

    def test_unmatched_closing_delimiter_is_reported(self):
        issues = MODULE.find_math_delimiter_issues([(9, r"x+1\]")])
        self.assertEqual(1, len(issues))
        self.assertIn("缺少匹配起始符", issues[0][2])



    def test_bold_label_followed_by_chinese_is_reported(self):
        issues = MODULE.find_emphasis_boundary_issues([(1, "**标签：**中文内容")])
        self.assertEqual(1, len(issues))
        self.assertIn("闭合后紧邻文字", issues[0][2])

    def test_bold_label_with_space_is_valid(self):
        self.assertEqual([], MODULE.find_emphasis_boundary_issues([(1, "**标签：** 中文内容")]))

    def test_separate_bold_phrases_with_spaces_are_not_false_positive(self):
        line = "对称性可以减少计算量，但必须同时检查**积分区域** 与**被积函数**。"
        self.assertEqual([], MODULE.find_emphasis_boundary_issues([(1, line)]))

    def test_bold_label_and_later_bold_sentence_are_not_false_positive(self):
        line = "**一票否决项：** 本轮发现并修正问题。**本轮未触发一票否决项。** "
        self.assertEqual([], MODULE.find_emphasis_boundary_issues([(1, line)]))

    def test_bold_label_inside_code_span_is_ignored(self):
        tick = chr(96)
        line = "示例 " + tick + "**标签：**中文" + tick + " 保持字面形式"
        self.assertEqual([], MODULE.find_emphasis_boundary_issues([(1, line)]))

if __name__ == "__main__":
    unittest.main()
