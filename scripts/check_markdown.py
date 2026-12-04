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
    """Find unmatched \\(, \\), \\[, \\] while ignoring escaped TeX linebreaks."""
    issues, stack = [], []
    token_re = re.compile(r"(?<!\\)\\[()\[\]]")
    dollar_re = re.compile(r"(?<!\\)(\$\$|\$)")
    display_dollar_open = None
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
        inline_dollar_open = False
        # Display delimiters are standalone lines in the repository standard.
        # Remove $ tokens before checking inline $ pairs so they cannot be
        # miscounted as two independent inline delimiters.
        if visible.strip() == "$$":
            display_dollar_open = None if display_dollar_open else number
            continue
        inline_visible = dollar_re.sub(
            lambda match: "" if match.group(0) == "$$" else "$",
            visible,
        )
        for _ in dollar_re.finditer(inline_visible):
            inline_dollar_open = not inline_dollar_open
        if inline_dollar_open:
            issues.append((number, "ERROR", "行内数学定界符 $ 未闭合"))
    if display_dollar_open is not None:
        issues.append((display_dollar_open, "ERROR", "块级数学定界符 $$ 未闭合"))
    for token, number in stack:
        issues.append((number, "ERROR", f"数学定界符 {token} 未闭合"))
    return issues

def find_non_standalone_display_delimiters(numbered_lines):
    """GitHub block math delimiters must occupy their own Markdown line."""
    issues = []
    for number, line in numbered_lines:
        visible = re.sub(r"\x60+.*?\x60+", "", line)
        if "$$" in visible and visible.strip() != "$$":
            issues.append((number, "ERROR", "块级公式定界符 $$ 必须独占一行；表格内公式请使用 $...$"))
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
    issues.extend(find_github_unsupported_math_delimiters(math_lines))
    issues.extend(find_non_standalone_display_delimiters(math_lines))
    issues.extend(find_emphasis_boundary_issues(math_lines))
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
