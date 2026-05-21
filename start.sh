#!/usr/bin/env bash
# AIEFS Server — Quick start for Linux & macOS
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
COURSE_DIR="$SCRIPT_DIR/../ai-engineering-from-scratch"

if [ -d "$COURSE_DIR/phases" ]; then
    echo "📚 Found course at $COURSE_DIR"
else
    echo "⚠️  Course not found at $COURSE_DIR"
    echo "   Clone it: git clone https://github.com/rohitg00/ai-engineering-from-scratch.git"
    echo "   Starting anyway — use --phases to point to the course."
fi

cd "$SCRIPT_DIR"
python3 serve.py "$@"
