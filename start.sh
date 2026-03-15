#!/usr/bin/env bash
# ============================================================
# Lingua PDF Translator — Startup Script
# ============================================================

echo ""
echo "  📖  Lingua PDF Book Translator"
echo "  ================================"
echo ""

# Check Python
if ! command -v python3 &>/dev/null; then
  echo "  ✗  Python 3 is required. Please install it first."
  exit 1
fi

# Install dependencies if needed
echo "  → Installing dependencies..."
pip3 install -r requirements.txt -q --break-system-packages 2>/dev/null || \
  pip3 install -r requirements.txt -q

echo "  ✓  Dependencies ready"
echo ""
echo "  🌐  Starting server at http://localhost:5000"
echo ""
echo "  ℹ️   Enter your Anthropic API key in the web UI"
echo "       (or set ANTHROPIC_API_KEY environment variable)"
echo ""
echo "  Press Ctrl+C to stop"
echo ""

python3 app.py
