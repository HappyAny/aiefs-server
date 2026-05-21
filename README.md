# AIEFS Server

Local learning server for [AI Engineering from Scratch](https://github.com/rohitg00/ai-engineering-from-scratch) — a beautiful web interface for the 435-lesson curriculum.

```
Left nav (phases/lessons)  |  Content (rendered markdown)  |  Right outline (quick jump)
```

## Features

- 🗂️ **20 phases, 435 lessons** in a collapsible sidebar
- 📝 **Markdown rendered** — headers, code blocks, tables, mermaid diagrams
- 📋 **Copy button** on every code block
- 🧭 **Page outline** (right sidebar) with scroll-spy highlighting
- ⬅️➡️ **Prev/Next lesson** navigation
- 🎨 **Dark code blocks**, clean reading layout
- 🪶 **Zero dependencies** — Python stdlib only (mermaid.js loaded from CDN)

## Quick Start

### 1. Clone both repos

```bash
git clone https://github.com/rohitg00/ai-engineering-from-scratch.git
git clone https://github.com/YOUR_USER/aiefs-server.git
```

### 2. Launch

**macOS** — double-click `start.command` in Finder, or:
```bash
./start.sh
```

**Linux**:
```bash
./start.sh
```

**Windows** — double-click `start.bat`, or:
```powershell
python serve.py
```

### 3. Open

[http://localhost:8080](http://localhost:8080)

## Manual Usage

```bash
# Auto-detect course location (looks in ../ai-engineering-from-scratch/)
python serve.py

# Point to a specific course clone
python serve.py --phases /path/to/ai-engineering-from-scratch/phases

# Custom port
python serve.py --port 9090
```

## How It Works

`serve.py` reads the `phases/` directory tree, renders each `docs/en.md` file as HTML, and serves it with navigation. No build step, no npm install, no framework — just a single Python file.

The server auto-detects the course location:
1. `phases/` next to `serve.py` (if placed inside the course repo)
2. `../ai-engineering-from-scratch/phases/` (sibling directory)
3. `./phases/` (current working directory)

Or set it explicitly with `--phases`.

## Requirements

- Python 3.10+
- An internet connection (for mermaid.js CDN — diagrams won't render offline)

## License

MIT
