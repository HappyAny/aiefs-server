#!/usr/bin/env python3
"""AI Engineering from Scratch — Local Learning Server.

Usage:
    python serve.py                              # auto-detect, http://localhost:8080
    python serve.py --phases /path/to/phases      # point to course
    python serve.py --port 9090
"""
from __future__ import annotations

import os
import re
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import unquote

SCRIPT_DIR = Path(__file__).resolve().parent

# Auto-detect course root
def _find_phases() -> Path:
    """Find the phases/ directory of an ai-engineering-from-scratch clone."""
    # 1. Check SCRIPT_DIR/phases (server placed inside the course repo)
    candidate = SCRIPT_DIR / "phases"
    if candidate.is_dir():
        return candidate
    # 2. Check ../ai-engineering-from-scratch/phases
    candidate = SCRIPT_DIR.parent / "ai-engineering-from-scratch" / "phases"
    if candidate.is_dir():
        return candidate
    # 3. Check current directory
    candidate = Path.cwd() / "phases"
    if candidate.is_dir():
        return candidate
    return candidate  # return best guess, user will get a clear error

PHASES = _find_phases()
COURSE_ROOT = PHASES.parent  # serve static files from here

# ── Helpers ──────────────────────────────────────────────────────────────

def _escape_html(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _slugify(text: str) -> str:
    s = text.strip().lower()
    s = re.sub(r'[^a-z0-9\s-]', '', s)
    s = re.sub(r'\s+', '-', s)
    return s.strip('-')


# ── Markdown → HTML ──────────────────────────────────────────────────────

_INLINE_TAGS = [
    (r"\*\*(.+?)\*\*", r"<strong>\1</strong>"),
    (r"`([^`]+)`", r"<code>\1</code>"),
    (r"!\[([^\]]*)\]\(([^)]+)\)", r'<img src="\2" alt="\1">'),
    (r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>'),
]


def _inline(s: str) -> str:
    for pat, repl in _INLINE_TAGS:
        s = re.sub(pat, repl, s)
    return s


def _extract_toc(html: str) -> str:
    """Extract h2/h3 headings from rendered HTML and build ToC links."""
    headings = re.findall(r'<h([23]) id="([^"]+)">(.+?)</h\1>', html)
    if not headings:
        return ""
    items: list[str] = []
    for level, hid, text in headings:
        cls = ' class="h3"' if level == "3" else ""
        items.append(f'<a href="#{hid}"{cls}>{text}</a>')
    return '<aside class="toc"><h3>On this page</h3>' + "\n".join(items) + "</aside>"


def md_to_html(text: str) -> str:
    lines = text.split("\n")
    out: list[str] = []
    in_code = False
    in_table = False
    code_lines: list[str] = []
    table_lines: list[str] = []
    list_buf: list[str] = []
    in_list = False

    def flush_list() -> None:
        nonlocal in_list
        if list_buf:
            tag = "ol" if re.match(r"^\d+\.", list_buf[0]) else "ul"
            out.append(f"<{tag}>")
            for item in list_buf:
                item = re.sub(r"^[\-\*\d+\.]+\s*", "", item)
                out.append(f"<li>{_inline(item)}</li>")
            out.append(f"</{tag}>")
            list_buf.clear()
            in_list = False

    def flush_table() -> None:
        nonlocal in_table
        if not table_lines:
            return
        out.append('<table class="tbl">')
        for i, row in enumerate(table_lines):
            cells = [c.strip() for c in row.split("|") if c.strip()]
            tag = "th" if i == 0 else "td"
            out.append("<tr>")
            for c in cells:
                out.append(f"<{tag}>{_inline(c)}</{tag}>")
            out.append("</tr>")
        out.append("</table>")
        table_lines.clear()
        in_table = False

    i = 0
    while i < len(lines):
        line = lines[i]

        # Mermaid diagram — BEFORE generic ```
        if line.startswith("```mermaid"):
            flush_list(); flush_table()
            mermaid_body: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                mermaid_body.append(lines[i])
                i += 1
            i += 1
            out.append('<div class="mermaid">' + "\n".join(mermaid_body) + "</div>")
            continue

        # Code block toggle
        if line.startswith("```"):
            if in_code:
                line0 = code_lines[0].strip() if code_lines else ""
                is_lang = bool(re.match(r"^[a-z+#.-]{1,16}$", line0))
                if is_lang and len(code_lines) > 1:
                    cls = f' class="lang-{line0}"'
                    body = "\n".join(code_lines[1:])
                else:
                    cls = ""
                    body = "\n".join(code_lines)
                if body.strip():
                    out.append(f"<pre{cls}><code>{_escape_html(body)}</code></pre>")
                code_lines.clear()
                in_code = False
            else:
                flush_list(); flush_table()
                in_code = True
            i += 1
            continue

        if in_code:
            code_lines.append(line)
            i += 1
            continue

        # Table
        if "|" in line and i + 1 < len(lines) and re.match(r"^[\|\s\-:]+$", lines[i + 1]):
            flush_list()
            if not in_table:
                in_table = True
                table_lines = []
            table_lines.append(line)
            i += 2
            while i < len(lines) and "|" in lines[i]:
                table_lines.append(lines[i])
                i += 1
            flush_table()
            continue

        # Blank line
        if not line.strip():
            flush_table(); flush_list()
            out.append("")
            i += 1
            continue

        # List item
        if re.match(r"^[\-\*]\s+", line) or re.match(r"^\d+\.\s+", line):
            flush_table()
            in_list = True
            list_buf.append(line)
            i += 1
            continue

        flush_list(); flush_table()

        # Headers with id anchors
        for level, prefix in [(3, "### "), (2, "## "), (1, "# ")]:
            if line.startswith(prefix):
                text = line[len(prefix):]
                hid = _slugify(text)
                out.append(f'<h{level} id="{hid}">{_inline(text)}</h{level}>')
                break
        else:
            out.append(f"<p>{_inline(line)}</p>")
        i += 1

    flush_list(); flush_table()
    return "\n".join(out)


# ── Lesson discovery ────────────────────────────────────────────────────

def scan_lessons() -> list[dict]:
    lessons: list[dict] = []
    if not PHASES.exists():
        return lessons
    for phase_dir in sorted(PHASES.iterdir()):
        if not phase_dir.is_dir():
            continue
        phase_name = phase_dir.name
        phase_readme = phase_dir / "README.md"
        phase_title = phase_name
        if phase_readme.exists():
            first = phase_readme.read_text(encoding="utf-8").strip().split("\n")[0]
            if first.startswith("#"):
                phase_title = first.lstrip("#").strip()

        for lesson_dir in sorted(phase_dir.iterdir()):
            if not lesson_dir.is_dir():
                continue
            doc = lesson_dir / "docs" / "en.md"
            if not doc.exists():
                continue
            title = lesson_dir.name
            first_line = doc.read_text(encoding="utf-8").split("\n")[0]
            if first_line.startswith("#"):
                title = first_line.lstrip("#").strip()

            lessons.append({
                "phase": phase_name,
                "phase_title": phase_title,
                "lesson": lesson_dir.name,
                "title": title,
                "doc": doc.relative_to(COURSE_ROOT).as_posix(),
            })
    return lessons


# ── CSS ──────────────────────────────────────────────────────────────────

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{font:16px/1.6 system-ui,-apple-system,sans-serif;display:flex;min-height:100vh;color:#1a1a2e;background:#fafafa}
nav{width:280px;min-width:280px;background:#1a1a2e;color:#e0e0e0;overflow-y:auto;height:100vh;position:sticky;top:0;padding:16px}
nav h1{font-size:17px;color:#fff;margin-bottom:12px;line-height:1.3}
nav h1 small{font-size:11px;color:#888;display:block;font-weight:normal;margin-top:4px}
nav .phase{margin-bottom:6px}
nav .phase-title{font-size:12px;color:#7eb8da;padding:4px 6px;cursor:pointer;border-radius:4px;font-weight:600}
nav .phase-title:hover{background:#2a2a4e}
nav .phase-title .count{color:#666;font-weight:normal;font-size:10px}
nav .lessons{display:none;padding-left:6px}
nav .phase.open .lessons{display:block}
nav a{display:block;color:#ccc;text-decoration:none;font-size:12px;padding:3px 6px;border-radius:3px;border-left:2px solid transparent}
nav a:hover{background:#2a2a4e;color:#fff}
nav a.active{color:#fff;background:#2a2a5e;border-left-color:#7eb8da;font-weight:600}
main{flex:1;padding:32px 48px;overflow-y:auto;height:100vh}
main h1{font-size:26px;margin-bottom:8px;color:#1a1a2e}
main h2{font-size:20px;margin:24px 0 10px;padding-bottom:5px;border-bottom:1px solid #e0e0e0;scroll-margin-top:20px}
main h3{font-size:17px;margin:18px 0 6px;scroll-margin-top:20px}
main h4{font-size:15px;margin:14px 0 5px;scroll-margin-top:20px}
aside.toc{width:220px;min-width:220px;overflow-y:auto;height:100vh;position:sticky;top:0;padding:20px 14px;background:#fafafa;border-left:1px solid #e8e8e8;font-size:12px}
aside.toc h3{font-size:11px;color:#999;text-transform:uppercase;letter-spacing:.5px;margin-bottom:8px}
aside.toc a{display:block;color:#777;text-decoration:none;padding:2px 0;border-left:2px solid transparent;padding-left:8px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
aside.toc a:hover{color:#1a1a2e;border-left-color:#7eb8da}
aside.toc a.h3{padding-left:18px;font-size:11px}
aside.toc a.active-toc{color:#1a1a2e;border-left-color:#7eb8da;font-weight:600}
main p{margin:8px 0}
main pre{background:#1e1e2e;color:#cdd6f4;padding:14px 18px;border-radius:6px;overflow-x:auto;margin:12px 0;font-size:14px;line-height:1.5;position:relative}
main pre .copy-btn{position:absolute;top:8px;right:8px;background:#3a3a5e;color:#cdd6f4;border:none;border-radius:4px;padding:4px 10px;font-size:12px;cursor:pointer;opacity:0;transition:opacity .2s}
main pre:hover .copy-btn{opacity:1}
main pre .copy-btn:hover{background:#5a5a8e}
main pre .copy-btn.copied{background:#2d6a4f}
main pre.mermaid{background:#f6f8fa}
main code{font-size:13px}
main :not(pre)>code{background:#e8e8e8;padding:1px 5px;border-radius:3px;font-size:13px}
main ul,main ol{margin:8px 0;padding-left:24px}
main li{margin:4px 0}
main .tbl{border-collapse:collapse;width:100%;margin:12px 0}
main .tbl td,main .tbl th{border:1px solid #ddd;padding:6px 10px;text-align:left;font-size:14px}
main .tbl th{background:#eee;font-weight:600}
main strong{color:#c0392b}
main .nav-links{display:flex;justify-content:space-between;margin-top:36px;padding-top:14px;border-top:1px solid #e0e0e0}
main .nav-links a{color:#7eb8da;text-decoration:none;font-weight:600}
.home-msg{color:#888;font-size:18px;margin-top:40px}
.back-home{display:inline-block;margin-top:8px;color:#7eb8da;font-size:13px}
"""

# ── Page builder ─────────────────────────────────────────────────────────

def build_page(content: str, lessons: list[dict], active: str = "", toc: str = "") -> str:
    # Build left nav
    nav_items: list[str] = []
    current_phase = ""
    for le in lessons:
        if le["phase"] != current_phase:
            if current_phase:
                nav_items.append("</div></div>")
            current_phase = le["phase"]
            phase_lessons = [l for l in lessons if l["phase"] == current_phase]
            cnt = len(phase_lessons)
            phase_open = active and any(l["doc"] == active for l in phase_lessons)
            nav_items.append(
                f'<div class="phase{" open" if phase_open else ""}">'
                f'<div class="phase-title">{le["phase_title"]} '
                f'<span class="count">({cnt})</span></div>'
                f'<div class="lessons">'
            )
        cls = ' class="active"' if le["doc"] == active else ""
        nav_items.append(f'<a href="/{le["doc"]}"{cls}>{le["title"]}</a>')
    if current_phase:
        nav_items.append("</div></div>")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI Engineering from Scratch</title>
<style>{CSS}</style>
</head>
<body>
<nav>
  <h1>AI Engineering<br><small>from Scratch</small></h1>
  <a href="/" class="back-home">← Home</a>
  <div style="margin-top:12px">{chr(10).join(nav_items)}</div>
</nav>
<main>{content}</main>
{toc}
<script src="https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"></script>
<script>
mermaid.initialize({{startOnLoad:false,theme:'default'}})
document.addEventListener('DOMContentLoaded',function(){{
  mermaid.run({{querySelector:'.mermaid'}})
}})

// Phase accordion
document.querySelectorAll('.phase-title').forEach(el=>{{
  el.style.cursor='pointer'
  el.onclick=function(e){{
    e.preventDefault();e.stopPropagation()
    this.parentElement.classList.toggle('open')
  }}
}})

// Highlight current lesson + auto-open phase
var active=document.querySelector('nav a.active')
if(active){{
  var p=active.closest('.phase')
  if(p) p.classList.add('open')
}}

// Copy buttons
document.querySelectorAll('main pre').forEach(pre=>{{
  var btn=document.createElement('button')
  btn.className='copy-btn';btn.textContent='Copy'
  btn.onclick=function(){{
    var code=pre.querySelector('code')
    var text=code?code.textContent:pre.textContent.replace(/^Copy/,'')
    navigator.clipboard.writeText(text).then(()=>{{
      btn.textContent='Copied!';btn.classList.add('copied')
      setTimeout(()=>{{btn.textContent='Copy';btn.classList.remove('copied')}},2000)
    }})
  }}
  pre.appendChild(btn)
}})

// Scroll-spy for ToC
var tocLinks=document.querySelectorAll('aside.toc a')
if(tocLinks.length){{
  var headings=[]
  tocLinks.forEach(a=>{{
    var id=a.getAttribute('href').slice(1)
    var el=document.getElementById(id)
    if(el) headings.push({{el:el,link:a}})
  }})
  var observer=new IntersectionObserver(entries=>{{
    entries.forEach(e=>{{
      var link=document.querySelector('aside.toc a[href="#'+e.target.id+'"]')
      if(link) link.classList.toggle('active-toc',e.isIntersecting)
    }})
  }},{{rootMargin:'-10% 0px -70% 0px'}})
  headings.forEach(h=>observer.observe(h.el))
}}
</script>
</body>
</html>"""


HOME_HTML = """<h1>AI Engineering from Scratch</h1>
<p class="home-msg">435 lessons · 20 phases · Python / TypeScript / Rust / Julia</p>
<p>Click a lesson in the sidebar to start learning.</p>
<p style="margin-top:16px;color:#888">
Every lesson: concept → build from scratch → exercises → reusable artifact.<br>
No videos, no copy-paste. Pure understanding.
</p>"""


# ── HTTP server ──────────────────────────────────────────────────────────

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(COURSE_ROOT), **kwargs)

    def do_GET(self):
        path = unquote(self.path).lstrip("/")

        if path == "" or path == "/":
            self._respond(build_page(HOME_HTML, scan_lessons()))
            return

        full = COURSE_ROOT / path
        if full.exists() and full.suffix != ".md":
            return super().do_GET()

        doc = COURSE_ROOT / path
        if doc.suffix == ".md" and doc.exists():
            raw = doc.read_text(encoding="utf-8")
            html = md_to_html(raw)
            toc = _extract_toc(html)
            lessons = scan_lessons()

            # Prev/Next nav
            prev_link = next_link = ""
            doc_paths = [le["doc"] for le in lessons]
            if path in doc_paths:
                idx = doc_paths.index(path)
                if idx > 0:
                    prev = lessons[idx - 1]
                    prev_link = f'<a href="/{prev["doc"]}">← {prev["title"]}</a>'
                if idx < len(lessons) - 1:
                    nxt = lessons[idx + 1]
                    next_link = f'<a href="/{nxt["doc"]}">{nxt["title"]} →</a>'

            nav_line = ""
            if prev_link or next_link:
                nav_line = f'<div class="nav-links">{prev_link}{next_link}</div>'

            self._respond(build_page(nav_line + html + nav_line, lessons, active=path, toc=toc))
            return

        self.send_error(404)

    def _respond(self, html: str):
        data = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        print(f"  {args[0]}")


def main() -> None:
    import argparse
    global PHASES, COURSE_ROOT

    p = argparse.ArgumentParser(description="AI Engineering from Scratch — Local Learning Server")
    p.add_argument("--port", type=int, default=8080)
    p.add_argument("--phases", type=Path, default=None,
                   help="Path to the phases/ directory (auto-detected if omitted)")
    args = p.parse_args()

    if args.phases:
        PHASES = args.phases.resolve()
        COURSE_ROOT = PHASES.parent

    if not PHASES.is_dir():
        print(f"ERROR: phases/ not found at {PHASES}")
        print("Point to it with: python serve.py --phases /path/to/ai-engineering-from-scratch/phases")
        raise SystemExit(1)

    print(f"\n  📚 AI Engineering from Scratch")
    print(f"  Course: {COURSE_ROOT}")
    print(f"  http://localhost:{args.port}\n")
    server = HTTPServer(("127.0.0.1", args.port), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  shutting down.")
        server.shutdown()


if __name__ == "__main__":
    main()
