#!/usr/bin/env python3
"""Repository-wide Markdown link, fence, heading and math delimiter checker."""
from __future__ import annotations
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit
from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", ".github", "node_modules", "venv", ".venv"}
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
FENCE_RE = re.compile(r"^\s{0,3}(\x60{3,}|~{3,})")

def slug(text):
    text = re.sub(r"<[^>]+>", "", text).strip().lower()
    text = re.sub(r"[^\w\- ]", "", text, flags=re.UNICODE)
    return re.sub(r"\s+", "-", text)

def resolve_target(source, raw):
    raw = unquote(raw.strip().strip("<>"))
    parsed = urlsplit(raw)
    if parsed.scheme or parsed.netloc or raw.startswith("//"):
        return None, parsed.fragment
    path, fragment = unquote(parsed.path), unquote(parsed.fragment)
    if not path:
        return source, fragment
    candidate = (source.parent / path).resolve()
    try:
        candidate.relative_to(ROOT.resolve())
    except ValueError:
        return candidate, fragment
    if candidate.is_dir():
        for name in ("README.md", "readme.md", "index.md"):
            if (candidate / name).is_file():
                return candidate / name, fragment
    return candidate, fragment

def find_math_delimiter_issues(numbered_lines):
    """Check legacy backslash delimiters and balanced inline/block dollar math."""
    issues, stack = [], []
    token_re = re.compile(r"(?<!\\)\\[()\[\]]")
    inline_dollar_re = re.compile(r"(?<!\\)(?<!\$)\$(?!\$)")
    display_dollar_re = re.compile(r"(?<!\\)\$\$")
    display_open = None
    display_has_content = False

    for number, line in numbered_lines:
        visible = re.sub(r"\x60+.*?\x60+", "", line)
        for match in token_re.finditer(visible):
            token = match.group(0)
            if token in (r"\(", r"\["):
                stack.append((token, number))
            else:
                expected = r"\(" if token == r"\)" else r"\["
                if not stack or stack[-1][0] != expected:
                    issues.append((number, "ERROR", f"数学定界符 {token} 缺少匹配起始符"))
                else:
                    stack.pop()

        cursor = 0
        for match in display_dollar_re.finditer(visible):
            if display_open is None:
                display_open = number
                display_has_content = False
            else:
                if visible[cursor:match.start()].strip():
                    display_has_content = True
                if not display_has_content:
                    issues.append((display_open, "ERROR", "块级数学定界符 $$ 之间内容不能为空"))
                display_open = None
                display_has_content = False
            cursor = match.end()
        if display_open is not None and visible[cursor:].strip():
            display_has_content = True

        inline_visible = display_dollar_re.sub("", visible)
        if len(list(inline_dollar_re.finditer(inline_visible))) % 2:
            issues.append((number, "ERROR", "行内数学定界符 $ 未闭合"))

    for token, number in stack:
        issues.append((number, "ERROR", f"数学定界符 {token} 未闭合"))
    if display_open is not None:
        issues.append((display_open, "ERROR", "块级数学定界符 $$ 未闭合"))
    return issues

def find_non_standalone_display_delimiters(numbered_lines):
    """Reject display delimiters embedded in prose; allow GitHub-supported $$ blocks."""
    issues = []
    display_dollar_re = re.compile(r"(?<!\\)\$\$")
    for number, line in numbered_lines:
        visible = re.sub(r"\x60+.*?\x60+", "", line)
        stripped = visible.strip()
        # A lone dollar is not a GitHub display-math block. Still flag it when
        # indented: it commonly results from a legacy \\[ / \\] delimiter
        # converted inside a list, where the intended display block is unsafe.
        if stripped == "$":
            indent = len(visible) - len(visible.lstrip())
            if indent:
                issues.append((number, "ERROR", "列表/缩进结构中的展示公式块不会可靠渲染；请改为行内公式或移出列表"))
            continue
        matches = list(display_dollar_re.finditer(visible))
        if not matches:
            continue
        if stripped.startswith("$$") or stripped.endswith("$$"):
            continue
        issues.append((number, "ERROR", "块级数学定界符 $$ 不应嵌入普通正文；请另起公式行或使用 GitHub math 代码围栏"))
    return issues


def find_github_unsupported_math_delimiters(numbered_lines):
    """Reject legacy TeX delimiters that GitHub Markdown displays as plain text."""
    issues = []
    token_re = re.compile(r"(?<!\\)\\[()\[\]]")
    for number, line in numbered_lines:
        visible = re.sub(r"\x60+.*?\x60+", "", line)
        if token_re.search(visible):
            issues.append((number, "ERROR", "GitHub 公式请使用 $...$ 或 $$...$$，不要使用 \\(...\\) / \\[...\\]"))
    return issues


def find_emphasis_boundary_issues(numbered_lines):
    """Detect malformed strong-emphasis boundaries without overlapping adjacent spans."""
    issues = []
    marker_re = re.compile(r"(?<!\\)(?<!\*)\*\*(?!\*)|(?<!\\)(?<!_)__(?!_)")
    word_re = re.compile(r"[A-Za-z0-9\u3400-\u9fff]")
    for number, line in numbered_lines:
        visible = re.sub(r"\x60+.*?\x60+", "", line)
        visible = re.sub(r"https?://[^\s)>]+", "", visible)
        markers = {"**": [], "__": []}
        for match in marker_re.finditer(visible):
            markers[match.group(0)].append(match)
        for spans in markers.values():
            for index in range(0, len(spans) - 1, 2):
                opening, closing = spans[index], spans[index + 1]
                inner = visible[opening.end():closing.start()]
                has_inner_boundary_space = bool(inner) and (inner[0].isspace() or inner[-1].isspace())
                touches_following_text = closing.end() < len(visible) and word_re.match(visible[closing.end():])
                if has_inner_boundary_space or touches_following_text:
                    issues.append((number, "ERROR", "加粗标记边界含空格或闭合后紧邻文字，GitHub Markdown 可能无法正确渲染"))
                    break
    return issues


def find_tex_command_boundary_issues(numbered_lines):
    """Ensure common TeX delimiter commands are separated from following letters."""
    issues = []
    command_re = re.compile(r"(?<!\\)\\(?:lvert|rvert|mid)(?=[A-Za-z])")
    for number, line in numbered_lines:
        visible = re.sub(r"\x60+.*?\x60+", "", line)
        if command_re.search(visible):
            issues.append((
                number,
                "ERROR",
                "TeX 命令 \\lvert、\\rvert、\\mid 后必须与字母分隔（加空格或花括号），避免被解析成其他命令",
            ))
    return issues

def find_table_math_pipe_issues(numbered_lines):
    """Reject unescaped vertical bars inside inline math in actual Markdown table rows."""
    issues = []
    inline_math_re = re.compile(r"(?<!\\)\$(?!\$)([^$\n]+?)(?<!\\)\$(?!\$)")
    separator_re = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$")
    lines = [line for _, line in numbered_lines]
    table_active = False

    for index, (number, line) in enumerate(numbered_lines):
        visible = re.sub(r"\x60+.*?\x60+", "", line)
        stripped = visible.strip()
        if not stripped:
            table_active = False
            continue

        if separator_re.match(stripped):
            table_active = True
            continue

        starts_table = (
            index + 1 < len(lines)
            and separator_re.match(lines[index + 1].strip()) is not None
        )
        if starts_table:
            table_active = True

        if not table_active:
            continue
        if "|" not in stripped:
            table_active = False
            continue

        for match in inline_math_re.finditer(visible):
            if re.search(r"(?<!\\)\|", match.group(1)):
                issues.append((
                    number,
                    "ERROR",
                    "表格单元格内公式含未转义 |，会被 Markdown 当作列分隔符；请改用 \\lvert/\\rvert、\\mid 或移出表格",
                ))
                break
    return issues

def extract_markdown_links(source_text):
    """Extract CommonMark links and images, excluding code spans and fenced blocks."""
    parser = MarkdownIt("commonmark")
    links = []
    for token in parser.parse(source_text):
        if token.type != "inline" or not token.children:
            continue
        line = token.map[0] + 1 if token.map else 1
        for child in token.children:
            if child.type in ("link_open", "image"):
                href = child.attrGet("href")
                if href:
                    links.append((line, href))
    return links


def extract_heading_slugs(source_text):
    """Build GitHub-style heading slugs, including duplicate-heading suffixes."""
    parser = MarkdownIt("commonmark")
    slugs, counts = set(), {}
    tokens = parser.parse(source_text)
    for index, token in enumerate(tokens):
        if token.type != "heading_open" or index + 1 >= len(tokens):
            continue
        inline = tokens[index + 1]
        if inline.type != "inline":
            continue
        base = slug(inline.content)
        count = counts.get(base, 0)
        counts[base] = count + 1
        slugs.add(base if count == 0 else f"{base}-{count}")
    return slugs

def find_math_fence_issues(source):
    """Validate non-empty GitHub math fences and basic TeX brace balance."""
    issues = []
    lines = source.splitlines()
    in_fence = False
    fence_char = None
    fence_len = 0
    is_math = False
    opening_line = 0
    content = []

    for number, line in enumerate(lines, 1):
        fence = FENCE_RE.match(line)
        if fence:
            token = fence.group(1)
            info = line[fence.end():].strip()
            if not in_fence:
                in_fence = True
                fence_char = token[0]
                fence_len = len(token)
                is_math = info.lower() == "math"
                opening_line = number
                content = []
                if is_math and line[:len(line) - len(line.lstrip())]:
                    issues.append((opening_line, "ERROR", "缩进列表中的 math 代码围栏不会可靠渲染；请改为行内公式或移出列表"))
            elif token[0] == fence_char and len(token) >= fence_len:
                if is_math:
                    tex = "\n".join(content)
                    if not tex.strip():
                        issues.append((opening_line, "ERROR", "math 代码围栏内容不能为空"))
                    if re.search(r"(?<!\\)\$|(?<!\\)\\(?:\(|\[)", tex):
                        issues.append((opening_line, "ERROR", "math 代码围栏内不应再次包裹数学定界符"))
                    balance = 0
                    escaped = False
                    for char in tex:
                        if escaped:
                            escaped = False
                            continue
                        if char == "\\":
                            escaped = True
                        elif char == "{":
                            balance += 1
                        elif char == "}":
                            balance -= 1
                            if balance < 0:
                                break
                    if balance != 0:
                        issues.append((opening_line, "ERROR", "math 代码围栏内 TeX 花括号不平衡"))
                in_fence = False
                fence_char = None
                fence_len = 0
                is_math = False
                content = []
            continue
        if in_fence and is_math:
            content.append(line)

    if in_fence and is_math:
        issues.append((opening_line, "ERROR", "math 代码围栏未闭合"))
    return issues

def check_file(path):
    rel = path.relative_to(ROOT).as_posix()
    text = path.read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    issues, in_fence, fence_char, fence_len = [], False, None, 0
    math_lines, heading_level = [], 0
    for number, line in enumerate(lines, 1):
        fence = FENCE_RE.match(line)
        if fence:
            token = fence.group(1)
            if not in_fence:
                in_fence, fence_char, fence_len = True, token[0], len(token)
            elif token[0] == fence_char and len(token) >= fence_len:
                in_fence = False
            continue
        if in_fence:
            continue
        h = HEADING_RE.match(line)
        if h:
            level = len(h.group(1))
            if heading_level and level > heading_level + 1:
                issues.append((number, "WARN", "标题层级跳级"))
            heading_level = level
        math_lines.append((number, line))
    if in_fence:
        issues.append((len(lines), "ERROR", "代码围栏未闭合"))
    issues.extend(find_math_delimiter_issues(math_lines))
    issues.extend(find_math_fence_issues(text))
    issues.extend(find_github_unsupported_math_delimiters(math_lines))
    issues.extend(find_non_standalone_display_delimiters(math_lines))
    issues.extend(find_emphasis_boundary_issues(math_lines))
    issues.extend(find_table_math_pipe_issues(math_lines))
    issues.extend(find_tex_command_boundary_issues(math_lines))
    for number, raw in extract_markdown_links(text):
        target, fragment = resolve_target(path, raw)
        if target is None:
            continue
        if not target.exists():
            issues.append((number, "ERROR", f"内部链接目标不存在：{raw}"))
        elif fragment and target.suffix.lower() == ".md":
            headings = extract_heading_slugs(target.read_text(encoding="utf-8-sig"))
            if fragment not in headings:
                issues.append((number, "WARN", f"目标标题锚点未匹配：{raw}#{fragment}"))
    return rel, issues

def main():
    files = sorted(p for p in ROOT.rglob("*.md")
                   if not any(part in SKIP_DIRS for part in p.relative_to(ROOT).parts))
    errors = warnings = 0
    print(f"Markdown files: {len(files)}")
    for path in files:
        rel, issues = check_file(path)
        for line, level, message in issues:
            print(f"{rel}:{line}: {level}: {message}")
            if level == "ERROR": errors += 1
            else: warnings += 1
    print(f"Summary: {errors} error(s), {warnings} warning(s)")
    print("Manual review is still required for mathematical correctness and visual rendering.")
    return 1 if errors else 0

if __name__ == "__main__":
    raise SystemExit(main())
