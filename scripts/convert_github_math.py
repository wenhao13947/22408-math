#!/usr/bin/env python3
"""Normalize GitHub Markdown math delimiters and emphasis boundaries."""
from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", ".github", "node_modules", "venv", ".venv"}
FENCE_RE = re.compile(r"^\s{0,3}(\x60{3,}|~{3,})")
INLINE_CODE_RE = re.compile(r"(\x60+)(.+?)\1")
EMPHASIS_MARKER_RE = re.compile(r"(?<!\\)(?<!\*)\*\*(?!\*)|(?<!\\)(?<!_)__(?!_)")
WORD_CHAR_RE = re.compile(r"[A-Za-z0-9\u3400-\u9fff]")

INLINE_DOLLAR_RE = re.compile(r"(?<!\\)(?<!\$)\$(?!\$)([^$\n]+?)(?<!\\)\$(?!\$)")


def fix_inline_math_boundaries(text: str) -> tuple[str, int]:
    """Separate inline math from adjacent CJK/text characters for GitHub rendering."""
    insertions: set[int] = set()
    for match in INLINE_DOLLAR_RE.finditer(text):
        start, end = match.span()
        before = text[start - 1] if start > 0 else ""
        after = text[end] if end < len(text) else ""
        if before and not before.isspace() and before not in "([{":
            insertions.add(start)
        if after and not after.isspace() and after.isalnum() and ord(after) > 127:
            insertions.add(end)
    for position in sorted(insertions, reverse=True):
        text = text[:position] + " " + text[position:]
    return text, len(insertions)


def fix_emphasis_boundaries(text: str) -> tuple[str, int]:
    """Normalize paired strong-emphasis markers without overlapping adjacent spans."""
    saved_urls: list[str] = []

    def protect_url(match: re.Match[str]) -> str:
        saved_urls.append(match.group(0))
        return f"\x00URL{len(saved_urls) - 1}\x00"

    safe = re.sub(r"https?://[^\s)>]+", protect_url, text)
    markers = {"**": [], "__": []}
    for match in EMPHASIS_MARKER_RE.finditer(safe):
        markers[match.group(0)].append(match)

    edits: list[tuple[int, int, str]] = []
    for spans in markers.values():
        for index in range(0, len(spans) - 1, 2):
            opening, closing = spans[index], spans[index + 1]
            inner = safe[opening.end():closing.start()]
            trimmed = inner.strip(" \t")
            if trimmed != inner:
                edits.append((opening.end(), closing.start(), trimmed))
            if closing.end() < len(safe) and WORD_CHAR_RE.match(safe[closing.end():]):
                edits.append((closing.end(), closing.end(), " "))

    for start, end, replacement in sorted(edits, key=lambda edit: edit[0], reverse=True):
        safe = safe[:start] + replacement + safe[end:]

    for index, url in enumerate(saved_urls):
        safe = safe.replace(f"\x00URL{index}\x00", url)
    return safe, len(edits)


def convert_line(line: str) -> tuple[str, dict[str, int]]:
    """Convert math delimiters outside inline code; preserve TeX linebreak spacing."""
    saved: list[str] = []

    def protect(match: re.Match[str]) -> str:
        saved.append(match.group(0))
        return f"\x00INLINE{len(saved) - 1}\x00"

    safe = INLINE_CODE_RE.sub(protect, line)
    safe, inline_open = re.subn(r"(?<!\\)\\\(", "$", safe)
    safe, inline_close = re.subn(r"(?<!\\)\\\)", "$", safe)
    safe, display_open = re.subn(r"(?<!\\)\\\[", "$$", safe)
    safe, display_close = re.subn(r"(?<!\\)\\\]", "$$", safe)

    safe, inline_spacing_fixes = fix_inline_math_boundaries(safe)
    safe, emphasis_fixes = fix_emphasis_boundaries(safe)

    if "$$" in safe and safe.strip() != "$$":
        if safe.lstrip().startswith("|"):
            pair_count = safe.count("$$") // 2
            safe = safe.replace("$$", "$")
            shift_open = min(display_open, pair_count)
            shift_close = min(display_close, pair_count)
            display_open -= shift_open
            display_close -= shift_close
            inline_open += shift_open
            inline_close += shift_close
        else:
            line_ending = "\r\n" if safe.endswith("\r\n") else "\n" if safe.endswith("\n") else ""
            body = safe[:-len(line_ending)] if line_ending else safe
            parts = body.split("$$")
            normalized = []
            for index, part in enumerate(parts):
                if part.strip():
                    normalized.append(part.strip())
                if index < len(parts) - 1:
                    normalized.append("$$")
            safe = "\n".join(normalized) + line_ending

    for index, code in enumerate(saved):
        safe = safe.replace(f"\x00INLINE{index}\x00", code)

    return safe, {
        "inline_open": inline_open,
        "inline_close": inline_close,
        "display_open": display_open,
        "display_close": display_close,
        "emphasis_fixes": emphasis_fixes,
        "inline_spacing_fixes": inline_spacing_fixes,
    }


def convert_display_blocks_to_math_fences(source: str) -> tuple[str, int]:
    """Convert paired block-dollar delimiters into GitHub-supported math fences."""
    lines = source.splitlines(keepends=True)
    output: list[str] = []
    in_fence = False
    fence_char: str | None = None
    fence_len = 0
    converted_blocks = 0
    index = 0

    while index < len(lines):
        line = lines[index]
        fence = FENCE_RE.match(line)
        if fence:
            token = fence.group(1)
            if not in_fence:
                in_fence, fence_char, fence_len = True, token[0], len(token)
            elif token[0] == fence_char and len(token) >= fence_len:
                in_fence = False
                fence_char = None
                fence_len = 0
            output.append(line)
            index += 1
            continue

        if in_fence:
            output.append(line)
            index += 1
            continue

        body = line.rstrip("\r\n")
        newline = "\r\n" if line.endswith("\r\n") else "\n" if line.endswith("\n") else ""
        if body.strip() != "$$":
            output.append(line)
            index += 1
            continue

        indent = body[:len(body) - len(body.lstrip())]
        content: list[str] = []
        closing = index + 1
        while closing < len(lines):
            candidate = lines[closing]
            candidate_body = candidate.rstrip("\r\n")
            if candidate_body.strip() == "$$":
                break
            content.append(candidate)
            closing += 1

        if closing >= len(lines):
            output.append(line)
            index += 1
            continue

        if indent:
            output.extend(lines[index:closing + 1])
            index = closing + 1
            continue

        while content and not content[0].strip():
            content.pop(0)
        while content and not content[-1].strip():
            content.pop()

        output.append(indent + chr(96) * 3 + "math" + (newline or "\n"))
        for content_line in content:
            output.append(content_line)
            if not content_line.endswith(("\n", "\r")):
                output.append(newline or "\n")
        output.append(indent + chr(96) * 3 + (newline or "\n"))
        converted_blocks += 1
        index = closing + 1

    return "".join(output), converted_blocks


def convert_text(source: str) -> tuple[str, dict[str, int]]:
    lines = source.splitlines(keepends=True)
    output: list[str] = []
    stats = {
        "inline_open": 0,
        "inline_close": 0,
        "display_open": 0,
        "display_close": 0,
        "emphasis_fixes": 0,
        "inline_spacing_fixes": 0,
        "display_blocks_to_fences": 0,
        "changed_lines": 0,
    }
    in_fence = False
    fence_char: str | None = None
    fence_len = 0
    in_display_block = False
    double_dollar = chr(36) * 2

    for line in lines:
        fence = FENCE_RE.match(line)
        if fence:
            token = fence.group(1)
            if not in_fence:
                in_fence, fence_char, fence_len = True, token[0], len(token)
            elif token[0] == fence_char and len(token) >= fence_len:
                in_fence = False
            output.append(line)
            continue

        if in_fence:
            output.append(line)
            continue

        original_newline = "\r\n" if line.endswith("\r\n") else "\n" if line.endswith("\n") else ""
        original_body = line[:-len(original_newline)] if original_newline else line
        single_line_display = re.match(r"^(\s*)\$\$(.+)\$\$\s*$", original_body)
        if single_line_display:
            indent, formula = single_line_display.groups()
            if indent:
                output.extend([indent + double_dollar + (original_newline or "\n"),
                               indent + formula + (original_newline or "\n"),
                               indent + double_dollar + (original_newline or "\n")])
            else:
                output.extend([chr(96) * 3 + "math" + (original_newline or "\n"),
                               formula + (original_newline or "\n"),
                               chr(96) * 3 + (original_newline or "\n")])
                stats["display_blocks_to_fences"] += 1
            continue

        if original_body.strip() == double_dollar:
            in_display_block = not in_display_block
            output.append(line)
            continue
        if in_display_block:
            output.append(line)
            continue

        converted, counts = convert_line(line)
        newline = "\r\n" if converted.endswith("\r\n") else "\n" if converted.endswith("\n") else ""
        body = converted[:-len(newline)] if newline else converted
        if body.strip() == "$":
            indent = body[:len(body) - len(body.lstrip())]
            trailing = body[len(body.rstrip()):]
            converted = indent + "$$" + trailing + newline
            if counts["inline_open"]:
                counts["inline_open"] -= 1
                counts["display_open"] += 1
            elif counts["inline_close"]:
                counts["inline_close"] -= 1
                counts["display_close"] += 1
        if converted != line:
            stats["changed_lines"] += 1
        for key, value in counts.items():
            stats[key] += value
        output.append(converted)

    converted_text, display_blocks = convert_display_blocks_to_math_fences("".join(output))
    stats["display_blocks_to_fences"] += display_blocks
    return converted_text, stats


def markdown_files():
    return sorted(
        path for path in ROOT.rglob("*.md")
        if not any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts)
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true", help="write converted files; otherwise dry-run")
    args = parser.parse_args()

    changed_files = 0
    totals = {
        "inline_open": 0,
        "inline_close": 0,
        "display_open": 0,
        "display_close": 0,
        "emphasis_fixes": 0,
        "inline_spacing_fixes": 0,
        "display_blocks_to_fences": 0,
        "changed_lines": 0,
    }

    for path in markdown_files():
        source = path.read_text(encoding="utf-8-sig")
        converted, stats = convert_text(source)
        if converted == source:
            continue

        changed_files += 1
        for key, value in stats.items():
            totals[key] += value
        print(f"{path.relative_to(ROOT).as_posix()}: {stats['changed_lines']} line(s)")

        if args.write:
            path.write_text(converted, encoding="utf-8", newline="")

    print(
        f"Summary: {changed_files} file(s), {totals['changed_lines']} changed line(s), "
        f"{totals['inline_open'] + totals['inline_close']} inline delimiter(s), "
        f"{totals['display_open'] + totals['display_close']} display delimiter(s), "
        f"{totals['emphasis_fixes']} emphasis boundary fix(es), "
        f"{totals['inline_spacing_fixes']} inline math spacing fix(es)"
    )
    if not args.write:
        print("Dry run only. Re-run with --write to apply the migration.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
