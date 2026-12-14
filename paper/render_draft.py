"""Render paper/draft_paper_ai.md (the editable source) to paper/draft_paper_ai.html.

Standard library only (no pandoc / markdown package needed). It supports the small Markdown subset that the draft
uses:
  - # / ## / ### headings; blank-line separated paragraphs;
  - "- " and "1. " lists; pipe tables (header row, separator row, body rows);
  - **bold**, *italic*, `code`, and inline HTML <sup>, <span class="expl">, <i>, <b>, <br>;
  - ":::notice", ":::abstract", ":::refs" ... ":::" fenced blocks (styled boxes);
  - a line "![caption](path)" becomes a figure. If the image file does not exist yet, a dashed placeholder box
    naming the path is drawn instead, so figures appear automatically once they have been generated.
Paragraphs whose text starts with "**Table" or "**Figure" get the caption style.

Usage:  python3 paper/render_draft.py
PDF (optional, needs Google Chrome):
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless --no-pdf-header-footer \
      --print-to-pdf=paper/draft_paper_ai.pdf paper/draft_paper_ai.html
"""
from __future__ import annotations

import html
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "draft_paper_ai.md"
OUT = HERE / "draft_paper_ai.html"

CSS = """
  @page { size: A4; margin: 20mm 18mm 20mm 18mm; }
  body { font-family: "Times New Roman", Times, serif; font-size: 11pt; line-height: 1.42; color: #111; max-width: 175mm; margin: 0 auto; }
  h1 { font-size: 17pt; line-height: 1.25; margin: 0 0 6pt; }
  h2 { font-size: 12.5pt; margin: 16pt 0 4pt; }
  h3 { font-size: 11pt; margin: 10pt 0 2pt; font-style: italic; }
  p { margin: 0 0 6pt; text-align: justify; }
  ul, ol { margin: 0 0 6pt; }
  .authors { margin: 4pt 0 10pt; }
  .notice { border: 1.5px solid #b45309; background: #fff7ed; padding: 7pt 9pt; margin: 8pt 0 12pt; font-size: 9.5pt; }
  .notice p { margin: 0 0 4pt; }
  .abstract { background: #f5f5f5; padding: 8pt 10pt; margin-bottom: 10pt; }
  table { border-collapse: collapse; margin: 6pt auto 4pt; font-size: 9.2pt; page-break-inside: avoid; }
  th, td { border-bottom: 1px solid #bbb; padding: 2.5pt 6pt; text-align: center; vertical-align: top; }
  th { border-bottom: 1.5px solid #333; }
  td:first-child, th:first-child { text-align: left; }
  .cap { font-size: 9.2pt; margin: 2pt 0 10pt; text-align: justify; }
  figure { margin: 8pt 0; page-break-inside: avoid; }
  figure img { width: 100%; }
  .placeholder { border: 1.5px dashed #888; background: #fafafa; padding: 18pt 10pt; text-align: center; font-size: 9.5pt; color: #444; }
  .refs p { font-size: 9.5pt; padding-left: 14pt; text-indent: -14pt; text-align: left; }
  .expl { color: #7c2d12; font-weight: bold; }
  code { font-size: 9pt; }
"""

ALLOWED_TAG = re.compile(r"</?(sup|sub|span|i|b|br)(\s[^<>]*)?/?>")


def inline(text: str) -> str:
    """Inline Markdown -> HTML. Code spans are protected; allowed raw HTML tags are kept; the rest is escaped."""
    keep: list[str] = []

    def stash(s: str) -> str:
        keep.append(s)
        return f"\x00{len(keep) - 1}\x00"

    text = re.sub(r"`([^`]+)`", lambda m: stash(f"<code>{html.escape(m.group(1))}</code>"), text)
    text = ALLOWED_TAG.sub(lambda m: stash(m.group(0)), text)
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", text)
    # line breaks before enumerations like "(1)" or "(iv)" inside one paragraph
    text = re.sub(r"\n(?=\((?:\d+|[ivx]+)\))", "<br>\n", text)
    return re.sub(r"\x00(\d+)\x00", lambda m: keep[int(m.group(1))], text)


def figure(line: str) -> str:
    m = re.match(r"!\[(.*)\]\(([^()\s]+)\)\s*$", line)
    cap, src = m.group(1), m.group(2)
    if (HERE / src).exists():
        body = f'<img src="{html.escape(src)}">'
    else:
        body = (f'<div class="placeholder">Figure placeholder: <code>{html.escape(src)}</code> '
                f'does not exist yet. Re-run <code>paper/render_draft.py</code> once it has been generated.</div>')
    return f'<figure>{body}\n<div class="cap">{inline(cap)}</div></figure>'


def table(rows: list[str]) -> str:
    def cells(r: str) -> list[str]:
        return [c.strip() for c in r.strip().strip("|").split("|")]

    head, body = cells(rows[0]), [cells(r) for r in rows[2:]]
    out = ["<table>", "<tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr>"]
    out += ["<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in body]
    return "\n".join(out + ["</table>"])


def blocks(lines: list[str]) -> str:
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.startswith(":::") and line.strip() != ":::":
            cls = line.strip()[3:].strip()
            j = i + 1
            while lines[j].strip() != ":::":
                j += 1
            out.append(f'<div class="{cls}">\n{blocks(lines[i + 1:j])}\n</div>')
            i = j + 1
            continue
        m = re.match(r"(#{1,3}) (.*)", line)
        if m:
            n = len(m.group(1))
            out.append(f"<h{n}>{inline(m.group(2))}</h{n}>")
            i += 1
            continue
        if line.startswith("!["):
            out.append(figure(line))
            i += 1
            continue
        if line.startswith("|"):
            j = i
            while j < len(lines) and lines[j].startswith("|"):
                j += 1
            out.append(table(lines[i:j]))
            i = j
            continue
        if re.match(r"(- |\d+\. )", line):
            ordered = not line.startswith("- ")
            items, j = [], i
            while j < len(lines) and re.match(r"(- |\d+\. )", lines[j]):
                items.append(re.sub(r"^(- |\d+\. )", "", lines[j]))
                j += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{inline(t)}</li>" for t in items) + f"</{tag}>")
            i = j
            continue
        j = i
        while (j < len(lines) and lines[j].strip() and not lines[j].startswith(("|", "![", "#", ":::"))
               and not (j > i and re.match(r"(- |\d+\. )", lines[j]))):
            j += 1
        para = "\n".join(lines[i:j])
        cls = ' class="cap"' if para.startswith(("**Table", "**Figure")) else ""
        if i == 2 and para.startswith("["):  # author line right under the title
            cls = ' class="authors"'
        out.append(f"<p{cls}>{inline(para)}</p>")
        i = j
    return "\n".join(out)


def main() -> None:
    lines = SRC.read_text(encoding="utf-8").splitlines()
    title = re.sub(r"[*_`]", "", lines[0].lstrip("# ").strip())
    doc = (f'<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
           f"<title>{html.escape(title)} (AI-drafted)</title>\n<style>{CSS}</style>\n</head>\n<body>\n"
           f"<!-- Generated from draft_paper_ai.md by render_draft.py. Edit the .md file, not this one. -->\n"
           f"{blocks(lines)}\n</body>\n</html>\n")
    OUT.write_text(doc, encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
