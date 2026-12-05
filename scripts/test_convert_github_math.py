import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("convert_github_math.py")
SPEC = importlib.util.spec_from_file_location("convert_github_math", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class GitHubMathMigrationTests(unittest.TestCase):
    def test_inline_math_is_converted(self):
        converted, stats = MODULE.convert_text("Value \\(x+1\\) is positive.\n")
        self.assertEqual("Value $x+1$ is positive.\n", converted)
        self.assertEqual(1, stats["inline_open"])
        self.assertEqual(1, stats["inline_close"])

    def test_inline_math_after_cjk_punctuation_gets_leading_space(self):
        source = "积分时，$x$ 是常数；对 y 积分。\\n"
        converted, stats = MODULE.convert_text(source)
        self.assertEqual("积分时， $x$ 是常数；对 y 积分。\\n", converted)
        self.assertEqual(1, stats["inline_spacing_fixes"])

    def test_inline_math_with_adjacent_cjk_text_gets_both_boundaries(self):
        source = "区域为$x^2<x$，因此积分。\\n"
        converted, stats = MODULE.convert_text(source)
        self.assertEqual("区域为 $x^2<x$，因此积分。\\n", converted)
        self.assertEqual(1, stats["inline_spacing_fixes"])

    def test_inline_math_inside_code_is_not_modified(self):
        tick = chr(96)
        source = "示例 " + tick + "$x$" + tick + " 保留。\\n"
        converted, stats = MODULE.convert_text(source)
        self.assertEqual(source, converted)
        self.assertEqual(0, stats["inline_spacing_fixes"])

    def test_display_math_is_converted(self):
        source = "\\[\nx^2+1\n\\]\n"
        converted, stats = MODULE.convert_text(source)
        self.assertEqual(chr(96) * 3 + "math\nx^2+1\n" + chr(96) * 3 + "\n", converted)
        self.assertEqual(1, stats["display_open"])
        self.assertEqual(1, stats["display_close"])

    def test_tex_linebreak_spacing_is_preserved(self):
        source = r"\begin{cases}x,&x>0,\\[5pt]0,&x=0.\end{cases}"
        converted, _ = MODULE.convert_text(source)
        self.assertEqual(source, converted)

    def test_inline_code_is_preserved(self):
        tick = chr(96)
        source = "Use " + tick + r"\(x+1\)" + tick + " literally.\n"
        converted, _ = MODULE.convert_text(source)
        self.assertEqual(source, converted)

    def test_fenced_code_is_preserved(self):
        fence = chr(96) * 3
        source = fence + "md\n\\(x+1\\)\n\\[x^2\\]\n" + fence + "\n"
        converted, _ = MODULE.convert_text(source)
        self.assertEqual(source, converted)

    def test_escaped_backslash_is_not_converted(self):
        source = r"TeX linebreak \\(not a delimiter)"
        converted, _ = MODULE.convert_text(source)
        self.assertEqual(source, converted)


    def test_standalone_inline_delimiters_become_display_blocks(self):
        source = "\\(\nx^2+1\n\\)\n"
        converted, stats = MODULE.convert_text(source)
        self.assertEqual(chr(96) * 3 + "math\nx^2+1\n" + chr(96) * 3 + "\n", converted)
        self.assertEqual(0, stats["inline_open"] + stats["inline_close"])
        self.assertEqual(1, stats["display_open"])
        self.assertEqual(1, stats["display_close"])

    def test_conversion_is_idempotent(self):
        source = "Inline \\(x\\), block:\n\\[\nx^2\n\\]\n"
        once, _ = MODULE.convert_text(source)
        twice, stats = MODULE.convert_text(once)
        self.assertEqual(once, twice)
        self.assertEqual(0, stats["changed_lines"])



    def test_bold_label_followed_by_chinese_gets_boundary_space(self):
        source = "**标签：**中文内容\\n"
        converted, stats = MODULE.convert_text(source)
        self.assertEqual("**标签：** 中文内容\\n", converted)
        self.assertEqual(1, stats["emphasis_fixes"])

    def test_bold_label_followed_by_latin_gets_boundary_space(self):
        source = "**Label:**content\\n"
        converted, stats = MODULE.convert_text(source)
        self.assertEqual("**Label:** content\\n", converted)
        self.assertEqual(1, stats["emphasis_fixes"])

    def test_separate_bold_phrases_with_spaces_are_preserved(self):
        source = "检查**积分区域** 与**被积函数**。\\n"
        converted, stats = MODULE.convert_text(source)
        self.assertEqual(source, converted)
        self.assertEqual(0, stats["emphasis_fixes"])

    def test_bold_label_and_later_bold_sentence_are_preserved(self):
        source = "**一票否决项：** 本轮发现并修正问题。**本轮未触发一票否决项。** \\n"
        converted, stats = MODULE.convert_text(source)
        self.assertEqual(source, converted)
        self.assertEqual(0, stats["emphasis_fixes"])

    def test_bold_marker_inside_inline_code_is_preserved(self):
        tick = chr(96)
        source = "Use " + tick + "**标签：**中文" + tick + " literally.\\n"
        converted, stats = MODULE.convert_text(source)
        self.assertEqual(source, converted)
        self.assertEqual(0, stats["emphasis_fixes"])



    def test_bold_markers_trim_inner_boundary_spaces(self):
        source = "| **总分** | ** 100** |\n"
        converted, _ = MODULE.convert_text(source)
        self.assertEqual("| **总分** | **100** |\n", converted)

    def test_bold_markers_trim_trailing_inner_spaces(self):
        source = "| **100 ** |\\n"
        converted, _ = MODULE.convert_text(source)
        self.assertEqual("| **100** |\\n", converted)


    def test_same_line_display_formula_is_split_into_block(self):
        source = "\\[\\iint_D f(x,y)\\,dA\\]\n"
        converted, _ = MODULE.convert_text(source)
        self.assertEqual(chr(96) * 3 + "math\n\\iint_D f(x,y)\\,dA\n" + chr(96) * 3 + "\n", converted)


    def test_existing_multiline_display_block_becomes_math_fence(self):
        source = "$$\n\\begin{aligned}\nx&=1\\\\\ny&=2\n\\end{aligned}\n$$\n"
        converted, stats = MODULE.convert_text(source)
        fence = chr(96) * 3
        self.assertEqual(fence + "math\n\\begin{aligned}\nx&=1\\\\\ny&=2\n\\end{aligned}\n" + fence + "\n", converted)
        self.assertEqual(1, stats["display_blocks_to_fences"])

    def test_existing_single_line_display_pair_becomes_math_fence(self):
        display = chr(36) * 2
        source = display + "x^2+1=2" + display + "\n"
        converted, _ = MODULE.convert_text(source)
        fence = chr(96) * 3
        self.assertEqual(fence + "math\nx^2+1=2\n" + fence + "\n", converted)

    def test_nested_display_math_block_in_list_is_preserved(self):
        display = chr(36) * 2
        source = "- item\n  " + display + "\n  x^2+1=2\n  " + display + "\n"
        converted, stats = MODULE.convert_text(source)
        self.assertEqual(source, converted)
        self.assertEqual(0, stats["display_blocks_to_fences"])

    def test_math_fence_is_idempotent(self):
        fence = chr(96) * 3
        source = fence + "math\nx^2+1\n" + fence + "\n"
        converted, stats = MODULE.convert_text(source)
        self.assertEqual(source, converted)
        self.assertEqual(0, stats["display_blocks_to_fences"])

    def test_display_formula_in_table_becomes_inline_math(self):
        source = "| Area | Formula |\n|---|---|\n| D | \\[x^2+y^2\\] |\n"
        converted, _ = MODULE.convert_text(source)
        self.assertEqual("| Area | Formula |\n|---|---|\n| D | $x^2+y^2$ |\n", converted)

    def test_inline_code_with_display_marker_is_not_split(self):
        tick = chr(96)
        source = "Literal " + tick + "$$" + tick + " marker.\n"
        converted, _ = MODULE.convert_text(source)
        self.assertEqual(source, converted)

if __name__ == "__main__":
    unittest.main()
