#!/usr/bin/env python3
"""Render a brief written in the Markdown subset of DESIGN.md section 8 as
(a) one email-safe HTML document (one <style> block with classes; only what Gmail ignores
    in <style> stays inline; max-width 720px, no tables, no images, no external CSS or fonts),
(b) plain text (title underlined with '=', sections with '-', items as "[B1] Title"
    with fields indented by four spaces) and
(c) a short "glance" version of both (<name>_glance.html / <name>_glance.txt): the title
    block, the opening ("This week" / at a glance) section and one line pointing to the
    attached full brief.

Supported syntax: `# ` title, `## ` sections, `### [ID] title` items, other `###`/`####`
headings, `- **Label:** value` fields, `- `/`* `/`1. ` lists (nested by indentation),
paragraphs, `---` rules, fenced code blocks, `**bold**`, `_italic_`, `<https://...>`,
`[text](https://...)`, bare https URLs and backslash escapes. Everything else is shown
as literal text (HTML in the brief is escaped, never passed through).

The structure is free (DESIGN.md 10.11): sections may be missing, paragraphs may come before
items, items may have only a Source and a Summary, and fields may carry any label. Readability
choices: DOI links show the DOI, other long URLs show host + start of path, the "Run notes"
section is small and muted, a "Checked, nothing new" line is muted, item ids are small, and an
"Also noted (title only)" list is compact.
"""
from __future__ import annotations

import argparse
import html
import os
import re
import sys
import textwrap
import unicodedata
import urllib.parse
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wrb_common as wc  # noqa: E402

DEFAULT_TITLE = "Research Brief"
GMAIL_CLIP_BYTES = 100 * 1024      # Gmail clips messages larger than about 102 KB

# ---------------------------------------------------------------------------
# Styles: one <style> block with classes. Gmail (web, iOS, Android app) honours <style> in
# <head>; the few rules that matter when a client drops it stay inline (body, wrapper,
# muted lines, the subtitle and the notes block).
# ---------------------------------------------------------------------------

FONT = "-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
MONO = "ui-monospace,Menlo,Consolas,monospace"
TEXT, MUTED, RULE, ACCENT, BG = "#1f2328", "#57606a", "#d0d7de", "#0969da", "#fff"

INLINE = {
    "body": f"margin:0;background:{BG}",
    "wrap": (f"max-width:720px;margin:0 auto;padding:24px 16px 32px;background:{BG};color:{TEXT};"
             f"font:16px/1.55 {FONT};overflow-wrap:break-word"),
    "muted": f"color:{MUTED}",
    "notes": f"color:{MUTED};font-size:13px",
}

CSS = f"""h1,h2,h3,h4{{font-family:inherit;color:{TEXT}}}
h1{{margin:0 0 8px;font-size:26px;line-height:1.25}}
h2{{margin:32px 0 14px;padding:0 0 6px;font-size:20px;line-height:1.3;border-bottom:1px solid {RULE}}}
h3{{margin:22px 0 6px;font-size:17px;line-height:1.4}}
h4{{margin:18px 0 6px;font-size:16px}}
p{{margin:0 0 12px}}
ul,ol{{margin:0 0 12px;padding:0 0 0 22px}}
li{{margin:0 0 6px}}
li ul,li ol{{margin:6px 0 0}}
a{{color:{ACCENT}}}
hr{{margin:24px 0;border:0;border-top:1px solid {RULE}}}
pre,.id{{font-family:{MONO};font-size:12px;color:{MUTED}}}
pre{{margin:0 0 12px;padding:10px;border:1px solid {RULE};white-space:pre-wrap}}
.sub{{margin:0 0 24px;font-size:14px}}
.id{{font-weight:400;white-space:nowrap}}
.it{{margin:0 0 8px;padding:0 0 0 12px;border-left:3px solid {RULE}}}
.it p{{margin:0 0 6px}}
.lb{{margin:14px 0 4px;font-size:14px;font-weight:700;color:{MUTED}}}
.c{{font-size:14px}}
.c li{{margin:0 0 3px}}
.m,.n a{{color:{MUTED}}}
.n{{margin-top:32px;border-top:1px solid {RULE};font-size:13px}}
.n h2{{margin:12px 0 8px;padding:0;border:0;font-size:14px}}
.n li{{margin:0 0 3px}}
"""

# ---------------------------------------------------------------------------
# Block parsing
# ---------------------------------------------------------------------------

_HEADING = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*$")
_HR = re.compile(r"^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$")
_LIST = re.compile(r"^([ \t]*)([-*+]|\d{1,9}[.)])[ \t]+(.*)$")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_ITEM = re.compile(r"^\[([^\]\s]+)\][ \t]+(.+)$")
_FIELD = re.compile(r"^\*\*(?P<label>[^*\n]{1,80}?)[ \t]*(?P<colon>[:：])\*\*[ \t]*(?P<value>.*)$", re.S)
_FIELD_OUT = re.compile(r"^\*\*(?P<label>[^*\n]{1,80}?)\*\*[ \t]*(?P<colon>[:：])[ \t]*(?P<value>.*)$", re.S)
_SECTION_LETTER = re.compile(r"^([A-Z])\.\s")
_REFERENCE = re.compile(r"\[([A-Z]{1,2}\d{1,3})\]")


def _width(prefix: str) -> int:
    return len(prefix.expandtabs(4))


def _new_list(indent: int, ordered: bool, start: int) -> dict:
    return {"kind": "list", "indent": indent, "ordered": ordered, "start": start, "items": []}


def _add_list_item(blocks: list, stack: list, indent: int, ordered: bool, start: int, content: str) -> None:
    while len(stack) > 1 and indent < stack[-1]["indent"]:
        stack.pop()
    if not stack:
        stack.append(_new_list(indent, ordered, start))
        blocks.append(stack[-1])
    elif indent >= stack[-1]["indent"] + 2 and stack[-1]["items"]:
        nested = _new_list(indent, ordered, start)
        stack[-1]["items"][-1]["children"].append(nested)
        stack.append(nested)
    elif stack[-1]["ordered"] != ordered:          # a different list type at the same level
        stack.pop()
        fresh = _new_list(indent, ordered, start)
        if stack:
            stack[-1]["items"][-1]["children"].append(fresh)
        else:
            blocks.append(fresh)
        stack.append(fresh)
    stack[-1]["items"].append({"lines": [content.strip()], "children": []})


def parse_blocks(text: str) -> list[dict]:
    """Split the brief into heading / hr / para / list / code blocks."""
    blocks: list[dict] = []
    para: dict | None = None
    stack: list[dict] = []
    fence: dict | None = None
    after_blank = False
    for raw in text.splitlines():
        if fence is not None:
            stripped = raw.strip()
            if stripped.startswith(fence["marker"]) and not stripped.strip(fence["marker"][0]):
                fence = None
            else:
                fence["lines"].append(raw)
            continue
        if not raw.strip():
            para = None
            after_blank = True
            continue
        was_blank, after_blank = after_blank, False
        match = _FENCE.match(raw)
        if match:
            para, stack = None, []
            fence = {"kind": "code", "marker": match.group(1), "lines": []}
            blocks.append(fence)
            continue
        match = _HEADING.match(raw)
        if match:
            para, stack = None, []
            blocks.append({"kind": "heading", "level": len(match.group(1)),
                           "text": (match.group(2) or "").strip()})
            continue
        if _HR.match(raw):
            para, stack = None, []
            blocks.append({"kind": "hr"})
            continue
        match = _LIST.match(raw)
        if match:
            para = None
            marker = match.group(2)
            ordered = marker[0].isdigit()
            _add_list_item(blocks, stack, _width(match.group(1)), ordered,
                           int(marker[:-1]) if ordered else 1, match.group(3))
            continue
        indent = _width(raw[: len(raw) - len(raw.lstrip())])
        if stack and (not was_blank or indent >= 2):   # continuation of the last list item
            stack[-1]["items"][-1]["lines"].append(raw.strip())
            continue
        stack = []
        if para is None:
            para = {"kind": "para", "lines": []}
            blocks.append(para)
        para["lines"].append(raw.strip())
    return blocks


# ---------------------------------------------------------------------------
# Inline parsing
# ---------------------------------------------------------------------------

_INLINE = re.compile(
    r"(?P<esc>\\[\\`*_\[\]()<>#|])"
    r"|(?P<auto><(?P<auto_url>(?:https?://|mailto:)[^\s<>]+)>)"
    r"|(?P<link>\[(?P<link_text>(?:[^\[\]]|\[[^\[\]]*\])+)\]"
    r"\((?P<link_url>(?:https?://|mailto:)[^\s()<>]*(?:\([^\s()<>]*\)[^\s()<>]*)*)\))"
    r"|(?P<bare>(?<![\w/@.])https?://[^\s<>]+)"
    r"|(?P<strong>\*\*(?=\S)(?P<strong_text>.+?)(?<=\S)\*\*)"
    r"|(?P<em>(?<![\w\\])_(?=\S)(?P<em_text>.+?)(?<=\S)_(?!\w))"
)


def _trim_url(url: str) -> str:
    while url:
        last = url[-1]
        if last in ".,;:!?'\"*":
            url = url[:-1]
        elif last == ")" and url.count("(") < url.count(")"):
            url = url[:-1]
        else:
            break
    return url


def parse_inline(text: str, links: bool = True) -> list[tuple]:
    """Nodes: ("text", s) | ("strong", nodes) | ("em", nodes) | ("link", href, nodes, is_url_text)."""
    nodes: list[tuple] = []
    buf: list[str] = []

    def flush() -> None:
        joined = "".join(buf)
        buf.clear()
        if joined:
            nodes.append(("text", joined))

    pos = 0
    while pos < len(text):
        m = _INLINE.search(text, pos)
        if not m:
            buf.append(text[pos:])
            break
        buf.append(text[pos:m.start()])
        if m.group("esc"):
            buf.append(m.group("esc")[1])
            pos = m.end()
        elif m.group("strong"):
            flush()
            nodes.append(("strong", parse_inline(m.group("strong_text"), links)))
            pos = m.end()
        elif m.group("em"):
            flush()
            nodes.append(("em", parse_inline(m.group("em_text"), links)))
            pos = m.end()
        elif not links:                       # no links inside link text: keep it literal
            buf.append(text[m.start()])
            pos = m.start() + 1
        elif m.group("auto"):
            flush()
            url = m.group("auto_url")
            nodes.append(("link", url, [("text", url)], True))
            pos = m.end()
        elif m.group("link"):
            flush()
            nodes.append(("link", m.group("link_url"), parse_inline(m.group("link_text"), False), False))
            pos = m.end()
        else:
            url = _trim_url(m.group("bare"))
            if len(url) <= len("https://"):
                buf.append(m.group("bare"))
                pos = m.end()
            else:
                flush()
                nodes.append(("link", url, [("text", url)], True))
                pos = m.start() + len(url)
    flush()
    return nodes


_DOI_HREF = re.compile(r"^https?://(?:dx\.)?doi\.org/(10\.\d{4,9}/\S+)$", re.I)
SHORT_URL = 60


def link_label(href: str) -> str:
    """Link text for a URL shown as its own text: the DOI for doi.org links, host + start of
    path (at most 60 characters) for long URLs, the URL itself when it is already short."""
    m = _DOI_HREF.match(href)
    if m and wc.normalize_doi(href):
        return urllib.parse.unquote(m.group(1))
    if len(href) <= SHORT_URL or not re.match(r"^https?://", href, re.I):
        return href
    parts = urllib.parse.urlsplit(href)
    host = parts.netloc.lower()
    host = host[4:] if host.startswith("www.") else host
    label = host + parts.path.rstrip("/")
    cut = bool(parts.query or parts.fragment)
    if len(label) > SHORT_URL:
        label, cut = label[: SHORT_URL - 1], True
    return label + ("\u2026" if cut else "")


def inline_html(nodes: list[tuple]) -> str:
    out = []
    for node in nodes:
        kind = node[0]
        if kind == "text":
            out.append(html.escape(node[1], quote=False))
        elif kind == "strong":
            out.append(f"<strong>{inline_html(node[1])}</strong>")
        elif kind == "em":
            out.append(f"<em>{inline_html(node[1])}</em>")
        else:
            _, href, children, url_text = node
            label = html.escape(link_label(href), quote=False) if (
                url_text or inline_text(children).strip() == href) else inline_html(children)
            out.append(f'<a href="{html.escape(href, quote=True)}">{label}</a>')
    return "".join(out)


def inline_text(nodes: list[tuple]) -> str:
    out = []
    for node in nodes:
        kind = node[0]
        if kind == "text":
            out.append(node[1])
        elif kind in ("strong", "em"):
            out.append(inline_text(node[1]))
        else:
            _, href, children, url_text = node
            label = inline_text(children)
            out.append(href if url_text or label.strip() == href else f"{label} ({href})")
    return "".join(out)


def _html(text: str, links: bool = True) -> str:
    return inline_html(parse_inline(text, links))


def _plain(text: str) -> str:
    return inline_text(parse_inline(text))


def _field(text: str):
    return _FIELD.match(text) or _FIELD_OUT.match(text)


def _is_table(lines: list[str]) -> bool:
    return any(line.startswith("|") for line in lines)


# ---------------------------------------------------------------------------
# HTML
# ---------------------------------------------------------------------------

_TITLE_ONLY = re.compile(r"also noted.{0,12}title[- ]only", re.I)
_NOTHING_NEW = re.compile(r"^\W*checked,?\s+nothing\s+new", re.I)
_RUN_NOTES = re.compile(r"^(?:[A-Z]\.\s*)?run\s+notes\b", re.I)
_GLANCE = re.compile(r"at[- ]a[- ]glance|this\s+week", re.I)
GLANCE_LINE = "The full brief is attached ({name})."


def _list_html(lst: dict, nested: bool = False, compact: bool = False) -> str:
    tag = "ol" if lst["ordered"] else "ul"
    start = f' start="{lst["start"]}"' if lst["ordered"] and lst["start"] != 1 else ""
    cls = ' class="c"' if compact and not nested else ""
    items = []
    for item in lst["items"]:
        text = " ".join(item["lines"])
        children = "".join(_list_html(child, True) for child in item["children"])
        muted = f' class="m" style="{INLINE["muted"]}"' if _NOTHING_NEW.match(_plain(text)) else ""
        items.append(f"<li{muted}>{_html(text)}{children}</li>")
    return f"<{tag}{start}{cls}>" + "".join(items) + f"</{tag}>"


def _fields_html(lst: dict) -> str:
    rows = []
    for item in lst["items"]:
        m = _field(" ".join(item["lines"]))
        value = m.group("value")
        label = f"<strong>{_html(m.group('label'))}{html.escape(m.group('colon'))}</strong>"
        children = "".join(_list_html(child, True) for child in item["children"])
        rows.append(f'<p>{label}{" " + _html(value) if value else ""}</p>{children}')
    return "\n".join(rows)


def _is_field_list(block: dict) -> bool:
    return all(_field(" ".join(i["lines"])) for i in block["items"])


def render_html(blocks: list[dict], lang: str | None = None) -> str:
    parts: list[str] = []
    title: str | None = None
    in_item = False          # inside an item's box
    has_fields = False       # the item already had its field list: later blocks are not part of it
    in_notes = False
    compact_next = False
    prev: dict | None = None

    def close_item() -> None:
        nonlocal in_item, has_fields
        if in_item:
            parts.append("</div>")
        in_item = has_fields = False

    def close_notes() -> None:
        nonlocal in_notes
        if in_notes:
            parts.append("</div>")
        in_notes = False

    for block in blocks:
        kind = block["kind"]
        if kind in ("heading", "hr"):
            close_item()
        elif in_item and has_fields and (kind != "list" or not _is_field_list(block)):
            close_item()
        if kind != "para" and kind != "heading":
            compact_next = compact_next and kind == "list"
        if kind == "heading":
            level, text = block["level"], block["text"]
            item = _ITEM.match(text) if level == 3 else None
            compact_next = False
            if level <= 2:
                close_notes()
            if level == 1:
                title = title or _plain(text)
                parts.append(f"<h1>{_html(text, links=False)}</h1>")
            elif level == 2:
                if _RUN_NOTES.match(_plain(text)):
                    parts.append(f'<div class="n" style="{INLINE["notes"]}">')
                    in_notes = True
                parts.append(f"<h2>{_html(text, links=False)}</h2>")
            elif item:
                parts.append(f'<h3><span class="id">[{html.escape(item.group(1))}]</span> '
                             f'{_html(item.group(2), links=False)}</h3>')
                parts.append('<div class="it">')
                in_item = True
            else:
                tag = "h3" if level == 3 else "h4"
                parts.append(f"<{tag}>{_html(text, links=False)}</{tag}>")
                compact_next = bool(_TITLE_ONLY.search(_plain(text)))
        elif kind == "hr":
            parts.append("<hr>")
        elif kind == "para":
            lines = block["lines"]
            body = "<br>\n".join(_html(line) for line in lines) if _is_table(lines) else _html(" ".join(lines))
            nodes = parse_inline(" ".join(lines))
            plain = _plain(" ".join(lines))
            attrs = ""
            if (prev is not None and prev["kind"] == "heading" and prev["level"] == 1
                    and len(nodes) == 1 and nodes[0][0] == "em"):
                attrs = f' class="sub" style="{INLINE["muted"]}"'
            elif _TITLE_ONLY.search(plain) and not in_item:
                attrs, compact_next = ' class="lb"', True
            elif _NOTHING_NEW.match(plain):
                attrs = f' class="m" style="{INLINE["muted"]}"'
            if attrs != ' class="lb"':
                compact_next = False
            parts.append(f"<p{attrs}>{body}</p>")
        elif kind == "list":
            if in_item and _is_field_list(block):
                parts.append(_fields_html(block))
                has_fields = True
            else:
                parts.append(_list_html(block, compact=compact_next))
            compact_next = False
        elif kind == "code":
            parts.append("<pre>" + html.escape("\n".join(block["lines"]), quote=False) + "</pre>")
        prev = block
    close_item()
    close_notes()
    lang_attr = f' lang="{html.escape(lang, quote=True)}"' if lang else ""
    head = (
        "<!DOCTYPE html>\n"
        f"<html{lang_attr}>\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        f"<title>{html.escape(title or DEFAULT_TITLE, quote=False)}</title>\n"
        f"<style>\n{CSS}\n</style>\n</head>\n"
        f'<body style="{INLINE["body"]}">\n<div style="{INLINE["wrap"]}">\n'
    )
    return head + "\n".join(parts) + "\n</div>\n</body>\n</html>\n"


def glance_blocks(blocks: list[dict], attached_name: str) -> list[dict]:
    """Title block, the opening section and one line about the attached full brief."""
    first_h2 = next((i for i, b in enumerate(blocks) if b["kind"] == "heading" and b["level"] == 2), len(blocks))
    chosen = list(blocks[:first_h2])
    sections = [i for i, b in enumerate(blocks) if b["kind"] == "heading" and b["level"] == 2]
    start = next((i for i in sections if _GLANCE.search(_plain(blocks[i]["text"]))),
                 sections[0] if sections else None)
    if start is not None:
        end = next((i for i in sections if i > start), len(blocks))
        chosen += [b for b in blocks[start:end] if b["kind"] != "hr"]
    chosen.append({"kind": "para", "lines": [GLANCE_LINE.format(name=attached_name)]})
    return chosen


# ---------------------------------------------------------------------------
# Plain text
# ---------------------------------------------------------------------------

def display_width(text: str) -> int:
    width = 0
    for ch in text:
        if unicodedata.combining(ch):
            continue
        width += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return width


def _wrap(text: str, width: int, first: str = "", rest: str = "") -> list[str]:
    wrapper = textwrap.TextWrapper(width=width, initial_indent=first, subsequent_indent=rest,
                                   break_long_words=False, break_on_hyphens=False)
    return wrapper.wrap(text) or [first.rstrip()]


def _list_text(lst: dict, indent: int, fields: bool, width: int) -> list[str]:
    lines: list[str] = []
    for number, item in enumerate(lst["items"], lst["start"]):
        text = " ".join(item["lines"])
        m = _field(text) if fields else None
        if m:
            value = _plain(m.group("value"))
            head = f"{_plain(m.group('label'))}{m.group('colon')}"
            lines += _wrap(f"{head} {value}" if value else head, width, " " * indent, " " * (indent + 2))
            child_indent = indent + 2
        else:
            marker = f"{number}. " if lst["ordered"] else "- "
            lines += _wrap(_plain(text), width, " " * indent + marker, " " * (indent + len(marker)))
            child_indent = indent + len(marker)
        for child in item["children"]:
            lines += _list_text(child, child_indent, False, width)
    return lines


def render_text(blocks: list[dict], width: int = 78) -> str:
    out: list[str] = []
    in_item = False
    has_fields = False       # the item already had its field list: later blocks are not part of it
    prev: dict | None = None

    def blank() -> None:
        if out and out[-1] != "":
            out.append("")

    for block in blocks:
        kind = block["kind"]
        if in_item and has_fields and kind in ("para", "code", "list") and not (
                kind == "list" and _is_field_list(block)):
            in_item = has_fields = False
        after_item_heading = (prev is not None and prev["kind"] == "heading" and prev["level"] == 3
                              and in_item)
        if kind == "heading":
            in_item = has_fields = False
            level, text = block["level"], block["text"]
            item = _ITEM.match(text) if level == 3 else None
            blank()
            if level in (1, 2):
                plain = _plain(text)
                out += [plain, ("=" if level == 1 else "-") * max(3, display_width(plain))]
            elif item:
                prefix = f"[{item.group(1)}] "
                out += _wrap(_plain(item.group(2)), width, prefix, " " * len(prefix))
                in_item = True
            else:
                out += _wrap(_plain(text), width)
        elif kind == "hr":
            in_item = has_fields = False
            blank()
            out.append("* * *")
        elif kind == "para":
            if not after_item_heading:
                blank()
            pad = " " * 4 if in_item else ""
            if _is_table(block["lines"]):
                out += [pad + _plain(line) for line in block["lines"]]
            else:
                out += _wrap(_plain(" ".join(block["lines"])), width, pad, pad)
        elif kind == "list":
            if not after_item_heading:
                blank()
            as_fields = in_item and _is_field_list(block)
            out += _list_text(block, 4 if in_item else 0, as_fields, width)
            has_fields = has_fields or as_fields
        elif kind == "code":
            blank()
            pad = " " * (8 if in_item else 4)
            out += [pad + line if line.strip() else "" for line in block["lines"]]
        prev = block
    while out and out[-1] == "":
        out.pop()
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------

def _all_inline_text(blocks: list[dict]) -> list[str]:
    texts: list[str] = []

    def walk(lst: dict) -> None:
        for item in lst["items"]:
            texts.append(" ".join(item["lines"]))
            for child in item["children"]:
                walk(child)

    for block in blocks:
        if block["kind"] == "para":
            texts.append(" ".join(block["lines"]))
        elif block["kind"] == "list":
            walk(block)
    return texts


def check_brief(blocks: list[dict]) -> dict:
    """Structure summary plus warnings about things a reader would notice."""
    warnings: list[str] = []
    titles = [b for b in blocks if b["kind"] == "heading" and b["level"] == 1]
    sections = [b for b in blocks if b["kind"] == "heading" and b["level"] == 2]
    if not titles:
        warnings.append("no `# ` title line")
    elif len(titles) > 1:
        warnings.append(f"{len(titles)} `# ` title lines; a brief has exactly one")
    ids: list[str] = []
    letter: str | None = None
    for block in blocks:
        if block["kind"] != "heading":
            continue
        if block["level"] == 2:
            m = _SECTION_LETTER.match(block["text"])
            letter = m.group(1) if m else None
        elif block["level"] == 3:
            item = _ITEM.match(block["text"])
            if item:
                ids.append(item.group(1))
                prefix = re.match(r"^([A-Za-z]+)", item.group(1))
                if letter and prefix and prefix.group(1) != letter:
                    warnings.append(f"item [{item.group(1)}] is in section {letter}")
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        warnings.append("item ids used more than once: " + ", ".join(f"[{i}]" for i in duplicates))
    known = set(ids)
    dangling = []
    for text in _all_inline_text(blocks):
        for ref in _REFERENCE.findall(text):
            if ref not in known and ref not in dangling:
                dangling.append(ref)
    if dangling:
        warnings.append("references to items that do not exist: " + ", ".join(f"[{r}]" for r in dangling))
    return {"title": _plain(titles[0]["text"]) if titles else None, "sections": len(sections),
            "items": len(ids), "warnings": warnings}


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def resolve_input(value: str, workspace: Path) -> Path:
    path = Path(value).expanduser()
    if path.exists():
        return path.resolve()
    if not path.is_absolute() and (workspace / path).exists():
        return (workspace / path).resolve()
    where = f" (also looked in {workspace / path})" if not path.is_absolute() else ""
    raise wc.ConfigError(f"Brief not found: {path}{where}")


def render_file(brief: Path, out_dir: Path, width: int = 78, lang: str | None = None) -> dict:
    try:
        source = brief.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise wc.ConfigError(f"Cannot read {brief}: {exc}") from exc
    blocks = parse_blocks(source)
    html_doc = render_html(blocks, lang)
    text_doc = render_text(blocks, width)
    out_dir.mkdir(parents=True, exist_ok=True)
    html_path, text_path = out_dir / f"{brief.stem}.html", out_dir / f"{brief.stem}.txt"
    glance = glance_blocks(blocks, html_path.name)
    glance_html, glance_text = render_html(glance, lang), render_text(glance, width)
    glance_html_path = out_dir / f"{brief.stem}_glance.html"
    glance_text_path = out_dir / f"{brief.stem}_glance.txt"
    for path, content in ((html_path, html_doc), (text_path, text_doc),
                          (glance_html_path, glance_html), (glance_text_path, glance_text)):
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)
    info = check_brief(blocks)
    info.update(html=str(html_path), text=str(text_path),
                html_bytes=len(html_doc.encode("utf-8")), text_bytes=len(text_doc.encode("utf-8")),
                glance_html=str(glance_html_path), glance_text=str(glance_text_path),
                glance_html_bytes=len(glance_html.encode("utf-8")),
                glance_text_bytes=len(glance_text.encode("utf-8")))
    if info["html_bytes"] > GMAIL_CLIP_BYTES:
        info["warnings"].append(f"HTML is {info['html_bytes'] // 1024} KB; Gmail clips messages above "
                                "about 102 KB (shorten the brief or send the text version)")
    return info


def main(argv: list[str] | None = None) -> int:
    wc.configure_stdout()
    parser = argparse.ArgumentParser(
        prog="render_brief.py",
        description="Render brief.md as email-safe HTML and plain text "
                    "(writes <name>.html, <name>.txt and the short <name>_glance.html / "
                    "<name>_glance.txt next to it, or in --out-dir).")
    parser.add_argument("--brief", required=True,
                        help="Brief Markdown file (absolute, relative, or relative to the workspace)")
    parser.add_argument("--out-dir", help="Output folder (default: the brief's folder)")
    parser.add_argument("--workspace", help="Workspace used to resolve a relative --brief "
                                            "(default: $WRB_HOME or ~/.research-brief)")
    parser.add_argument("--width", type=int, default=78, help="Wrap width of the text version (default 78)")
    parser.add_argument("--lang", help="Language tag for the HTML document, e.g. en or zh-CN (optional)")
    args = parser.parse_args(argv)
    try:
        if args.width < 40:
            raise wc.ConfigError("--width must be at least 40")
        brief = resolve_input(args.brief, wc.workspace_dir(args.workspace))
        out_dir = Path(args.out_dir).expanduser().resolve() if args.out_dir else brief.parent
        info = render_file(brief, out_dir, args.width, args.lang)
    except wc.ConfigError as exc:
        wc.eprint(f"Error: {exc}")
        return wc.EXIT_CONFIG
    print(f"Rendered {brief}")
    print(f"  title: {info['title'] or '(none)'}")
    print(f"  sections: {info['sections']} · items: {info['items']}")
    print(f"  HTML: {info['html']} ({info['html_bytes']:,} bytes)")
    print(f"  text: {info['text']} ({info['text_bytes']:,} bytes)")
    print(f"  glance: {info['glance_html']} ({info['glance_html_bytes']:,} bytes), "
          f"{info['glance_text']} ({info['glance_text_bytes']:,} bytes)")
    for warning in info["warnings"]:
        print(f"  Warning: {warning}")
    return wc.EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
