#!/usr/bin/env python3
"""Validate local Markdown links in the CJ-PROJECT source tree, without network access.

Usage:
    python3 scripts/check-docs-links.py

Validates relative file/folder destinations and root-relative paths. Skips
external links, fragment-only links, links inside fenced code and anchor
fragments (Markdown heading-slug validation is deliberately out of scope).
No Docker, credentials, external packages, Git or network needed.
"""
from __future__ import annotations

import html
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
MARKDOWN_LINK = re.compile(r"!?(?:\[[^\]\n]+\])\(([^)\n]+)\)")
HTML_LINK = re.compile(r"""\b(?:href|src)\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
INLINE_CODE = re.compile(r"(?<!`)`[^`]*`(?!`)")


def resolve_link(markdown: Path, raw: str) -> tuple[Path | None, str | None]:
    target = html.unescape(raw.strip())
    if not target:
        return None, None
    # Markdown optional link title: [text](file.md "title"). The repository
    # uses no unescaped spaces inside local file paths.
    if target.startswith("<") and ">" in target:
        target = target[1 : target.index(">")]
    else:
        target = target.split()[0]

    if target.startswith("#"):
        return None, None

    parsed = urlsplit(target)
    if parsed.scheme or parsed.netloc or target.startswith("//"):
        return None, None

    path = unquote(parsed.path)
    if not path:
        return None, None

    if path.startswith("/"):
        absolute = (ROOT / path.lstrip("/")).resolve()
    else:
        absolute = (markdown.parent / path).resolve()

    if not absolute.is_relative_to(ROOT):
        return absolute, "link sai do repositório"
    if not absolute.exists():
        return absolute, "arquivo/diretório não encontrado"
    return absolute, None


def inspect(markdown: Path) -> tuple[int, list[str]]:
    links = 0
    errors: list[str] = []
    active_fence: tuple[str, int] | None = None

    for number, line in enumerate(markdown.read_text(encoding="utf-8").splitlines(), 1):
        match = FENCE.match(line)
        if match:
            marker = match.group(1)
            if active_fence is None:
                active_fence = (marker[0], len(marker))
            elif marker[0] == active_fence[0] and len(marker) >= active_fence[1]:
                active_fence = None
            continue
        if active_fence is not None:
            continue

        # Links in inline code are snippets, not navigation.
        line = INLINE_CODE.sub("", line)
        urls = [m.group(1) for m in MARKDOWN_LINK.finditer(line)]
        urls.extend(m.group(1) for m in HTML_LINK.finditer(line))
        for url in urls:
            links += 1
            target, error = resolve_link(markdown, url)
            if error:
                rel = markdown.relative_to(ROOT)
                errors.append(f"{rel}:{number}: {error}: {url} -> {target}")

    return links, errors


def main() -> int:
    markdowns = sorted(ROOT.rglob("*.md"))
    # Ignore irrelevant generated or package-manager directories if present.
    markdowns = [
        path
        for path in markdowns
        if not set(path.relative_to(ROOT).parts).intersection(
            {".git", "node_modules", ".venv", "venv", "dist", "build", ".pytest_cache"}
        )
    ]
    total_links = 0
    failures: list[str] = []

    for markdown in markdowns:
        count, issues = inspect(markdown)
        total_links += count
        failures.extend(issues)

    for issue in failures:
        print("FAIL:", issue)
    print(
        f"Docs links: {len(markdowns)} Markdown files, {total_links} local/external "
        f"references examined, {len(failures)} broken local destinations."
    )
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
