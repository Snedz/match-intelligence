#!/usr/bin/env python3
"""Turn a markdown slide deck into a PDF, one slide per page.

Each slide is a 16:9 page; `---` between slides. Images are copied next to the
generated HTML so relative paths resolve. Usage:
    python3 md2pdf.py <deck.md> <out.pdf> [footer]
"""
from __future__ import annotations

import html
import re
import shutil
import subprocess
import sys
from pathlib import Path

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
FOOTER = "why-agent · Mission Winning · Open Agent Hackathon 2026 · Track 02"

CSS = """
@page { size: 13.333in 7.5in; margin: 0; }
* { box-sizing: border-box; }
body { margin: 0; background: #ffffff; color: #14181f;
       font-family: -apple-system, "Helvetica Neue", Helvetica, Arial, sans-serif; }
.slide { width: 13.333in; height: 7.5in; padding: 0.62in 0.72in;
         page-break-after: always; break-after: page; position: relative;
         overflow: hidden; display: flex; flex-direction: column; }
.slide:last-child { page-break-after: auto; break-after: auto; }
.slide::after { content: ""; position: absolute; left: 0; right: 0; bottom: 0;
                height: 0.075in; background: #7ee787; }
h1 { font-size: 30pt; margin: 0 0 0.16in 0; letter-spacing: -0.4pt; }
h2 { font-size: 25pt; margin: 0 0 0.22in 0; letter-spacing: -0.3pt;
     border-bottom: 2px solid #e3e8ef; padding-bottom: 0.11in; }
h3 { font-size: 15pt; margin: 0.17in 0 0.07in 0; color: #3d4a5c;
     text-transform: uppercase; letter-spacing: 0.5pt; }
p { font-size: 13pt; line-height: 1.5; margin: 0 0 0.13in 0; }
ul { margin: 0 0 0.13in 0; padding-left: 0.26in; }
li { font-size: 13pt; line-height: 1.45; margin-bottom: 0.055in; }
strong { font-weight: 650; }
code { font-family: "SF Mono", Menlo, Monaco, monospace; font-size: 0.88em;
       background: #f1f4f8; border: 1px solid #e0e6ee; border-radius: 4px;
       padding: 0.5px 4px; color: #1b2a3f; }
pre { background: #111820; color: #dbe4ee; border-radius: 7px;
      padding: 0.15in 0.19in; margin: 0 0 0.13in 0; overflow: hidden;
      flex-shrink: 0; }
pre code { background: none; border: none; color: inherit; padding: 0;
           font-size: 10.6pt; line-height: 1.42; display: block; }
blockquote { margin: 0 0 0.13in 0; padding: 0.11in 0.19in;
             border-left: 4px solid #7ee787; background: #f6f9f4;
             color: #35414f; font-style: italic; }
blockquote p { margin: 0; }
table { border-collapse: collapse; width: 100%; margin: 0 0 0.13in 0;
        font-size: 11.6pt; }
th, td { border: 1px solid #dbe2ea; padding: 0.055in 0.09in; text-align: left;
         vertical-align: top; }
/* An identifier in a table cell is one thing. Without this the browser
   breaks it at the underscore -- "get_agent_trace" arrives as four lines. */
th code, td code { white-space: nowrap; font-size: 0.82em; }
th { background: #f1f4f8; font-weight: 650; }
tr:nth-child(even) td { background: #fafbfd; }
hr { display: none; }
/* Two things matter here, and both are about the image being a flex item
   inside .slide (a flex column):
     - align-self: flex-start stops the flex layout from stretching the
       image across the column and squashing it into a wide strip;
     - one constraint, not two. With both max-width and max-height the
       browser applies them independently and the ratio is lost.
   max-height alone keeps the ratio: the width follows the height. */
img { display: block; max-height: 2.2in; width: auto; height: auto;
      align-self: flex-start; flex-shrink: 0;
      margin: 0.10in 0 0.06in 0;
      border: 1px solid #dbe2ea; border-radius: 6px; }
.foot { margin-top: auto; font-size: 9.5pt; color: #8b97a6;
       padding-top: 0.1in; }
"""


def inline(text: str) -> str:
    text = html.escape(text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)
    return text


def md_to_html(md: str) -> str:
    out: list[str] = []
    lines = md.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("```"):
            i += 1
            block = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                block.append(lines[i])
                i += 1
            i += 1
            out.append("<pre><code>" + html.escape("\n".join(block)) + "</code></pre>")
            continue

        if not stripped:
            i += 1
            continue

        if stripped.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(lines[i].strip())
                i += 1
            cells = [[c.strip() for c in r.strip("|").split("|")] for r in rows]
            cells = [c for c in cells if not all(re.fullmatch(r":?-{2,}:?", x) for x in c)]
            head, body = cells[0], cells[1:]
            out.append("<table><thead><tr>"
                       + "".join(f"<th>{inline(c)}</th>" for c in head)
                       + "</tr></thead><tbody>")
            for row in body:
                out.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in row) + "</tr>")
            out.append("</tbody></table>")
            continue

        if stripped.startswith("### "):
            out.append(f"<h3>{inline(stripped[4:])}</h3>")
            i += 1
            continue

        if stripped.startswith("## "):
            out.append(f"<h2>{inline(stripped[3:])}</h2>")
            i += 1
            continue

        if stripped.startswith("# "):
            out.append(f"<h1>{inline(stripped[2:])}</h1>")
            i += 1
            continue

        if stripped.startswith("> "):
            quote = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote.append(lines[i].strip().lstrip(">").strip())
                i += 1
            out.append("<blockquote><p>" + inline(" ".join(quote)) + "</p></blockquote>")
            continue

        if stripped.startswith("- "):
            items = []
            while i < len(lines) and lines[i].strip().startswith("- "):
                item = lines[i].strip()[2:]
                i += 1
                while i < len(lines) and lines[i].strip() \
                        and not lines[i].strip().startswith(("- ", "|", ">", "#", "```")) \
                        and lines[i][:1].isspace():
                    item += " " + lines[i].strip()
                    i += 1
                items.append(inline(item))
            out.append("<ul>" + "".join(f"<li>{it}</li>" for it in items) + "</ul>")
            continue

        m = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", stripped)
        if m:
            alt, src = m.group(1), m.group(2)
            style = ""
            if "|" in alt:
                # "!alt|2.9in" sizes this image: a slide with room can take a
                # taller image than the default cap, and one without room
                # still fits.
                alt, size = alt.rsplit("|", 1)
                size = size.strip()
                if size.endswith("in"):
                    style = ' style="height:%s; width:auto; max-height:none"' % size
            out.append(f'<img src="{src}" alt="{alt}"{style}>')
            i += 1
            continue

        para = [stripped]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(
                r"^(#{1,3} |[-|>]|!\[|```)", lines[i].strip()):
            para.append(lines[i].strip())
            i += 1
        out.append("<p>" + inline(" ".join(para)) + "</p>")
    return "\n".join(out)


def write_manifest(deck_path: Path, pdf_path: Path, slides: int) -> None:
    """Record what the PDF was built from, so a stale PDF is detectable.

    The PDF is a binary; nothing in it says which markdown it came from. A
    judge who edits DECK.md would silently ship the old PDF. The manifest
    holds the hash of the deck that produced it, and the test compares it
    against the deck in the tree.
    """
    import hashlib
    import json

    digest = hashlib.sha256(deck_path.read_bytes()).hexdigest()
    manifest = {
        "deck": deck_path.name,
        "deck_sha256": digest,
        "slides": slides,
        "pdf": pdf_path.name,
        "generator": "tools/md2pdf.py",
    }
    manifest_path = pdf_path.with_name(pdf_path.stem + ".manifest.json")
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> int:
    global FOOTER
    if len(sys.argv) > 3:
        FOOTER = sys.argv[3]
    deck = Path(sys.argv[1]).read_text()
    parts = re.split(r"^\s*---\s*$", deck, flags=re.M)
    slides = [md_to_html(p) for p in parts if p.strip()]

    body = "\n".join(
        f'<section class="slide">{s}'
        f'<div class="foot">{FOOTER}</div>'
        f"</section>"
        for s in slides
    )
    doc = (f"<!DOCTYPE html><html><head><meta charset='utf-8'>"
           f"<style>{CSS}</style></head><body>{body}</body></html>")

    html_path = Path(sys.argv[2]).with_suffix(".html")
    html_path.write_text(doc, encoding="utf-8")

    # Copy referenced images next to the HTML so the relative src resolves.
    # A src that does not exist renders as a broken-image icon in the PDF and
    # the render still exits 0, so it is refused here instead.
    base = Path(sys.argv[1]).parent
    missing = []
    for src in sorted(set(re.findall(r'<img src="([^"]+)"', doc))):
        src_path = base / src
        if not src_path.exists():
            missing.append(src)
            continue
        dest = html_path.parent / src
        if src_path.resolve() == dest.resolve():
            # The HTML is already next to the image: copying it onto
            # itself raises SameFileError and the render never happens.
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_path, dest)
    if missing:
        print("!! these images do not exist, so the PDF would carry broken "
              "image icons:", file=sys.stderr)
        for src in missing:
            print("   %s" % src, file=sys.stderr)
        return 1

    # Measure the slides in the browser before printing them. A slide whose
    # content is taller than the slide pushes its footer off the page, and the
    # PDF then simply has no footer on it -- a silent defect in a document
    # that judges read. Chrome reports the overflow; the render is refused.
    probe = html_path.with_name(html_path.name + ".probe.html")
    script = (
        "<script>window.addEventListener('load', function () {"
        "var bad = [];"
        "document.querySelectorAll('.slide').forEach(function (s, i) {"
        "  var f = s.querySelector('.foot');"
        "  if (!f) { bad.push('slide' + (i + 1) + ':nofooter'); return; }"
        "  var sb = s.getBoundingClientRect(), fb = f.getBoundingClientRect();"
        "  var over = Math.round(fb.bottom - sb.bottom);"
        "  if (over > 0) bad.push('slide' + (i + 1) + ':foot+' + over);"
        "});"
        "document.documentElement.setAttribute('data-deck-overflow',"
        "  bad.join('|') || 'none');"
        "});</script>"
    )
    try:
        probe.write_text(
            doc.replace("</body>", script + "</body>", 1), encoding="utf-8")
        dom = subprocess.run(
            [CHROME, "--headless", "--disable-gpu", "--no-sandbox",
             "--virtual-time-budget=5000", "--dump-dom", probe.as_uri()],
            capture_output=True, text=True, timeout=120).stdout
    finally:
        probe.unlink(missing_ok=True)
    measured = re.search(r'data-deck-overflow="([^"]*)"', dom)
    if not measured:
        print("!! could not measure the slides; refusing to render a deck that "
              "cannot be checked", file=sys.stderr)
        return 1
    if measured.group(1) != "none":
        print("!! these slides overflow, so their footer would be cut off the "
              "page: %s" % measured.group(1), file=sys.stderr)
        print("   Shorten the slide, or size its image down.", file=sys.stderr)
        return 1

    cmd = [CHROME, "--headless", "--disable-gpu", "--no-sandbox",
           "--no-pdf-header-footer", "--print-to-pdf=" + sys.argv[2],
           html_path.as_uri()]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
    if not Path(sys.argv[2]).exists():
        print(proc.stdout, proc.stderr)
        return 1
    write_manifest(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), len(slides))
    print(f"slides: {len(slides)}  ->  {sys.argv[2]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
