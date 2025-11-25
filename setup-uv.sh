#!/bin/bash
# Setup script for AI Agent Management System using uv

set -e  # Exit on error

echo "🚀 Setting up AI Agent Management System with uv..."

# Check if uv is installed
if ! command -v uv &> /dev/null; then
    echo "❌ uv is not installed. Please install it first:"
    echo "   curl -LsSf https://astral.sh/uv/install.sh | sh"
    exit 1
fi

echo "✅ uv is installed: $(uv --version)"

# Remove old venv if it exists
if [ -d ".venv" ]; then
    echo "🗑️  Removing old .venv directory..."
    rm -rf .venv
fi

# Create new venv with uv
echo "📦 Creating virtual environment with uv..."
uv venv

# Activate venv
echo "🔧 Activating virtual environment..."
source .venv/bin/activate

# Install dependencies using uv
echo "📥 Installing dependencies with uv..."
uv pip install -r requirements.txt

# Install dev dependencies
echo "📥 Installing dev dependencies..."
uv pip install -e ".[dev]" || echo "⚠️  Dev dependencies failed (this is okay if pyproject.toml doesn't have editable install)"

# Alternative: install dev dependencies directly
uv pip install pytest pytest-asyncio pytest-cov hypothesis black flake8 mypy isort

echo ""
echo "✅ Setup complete!"
echo ""
echo "To activate the virtual environment, run:"
echo "   source .venv/bin/activate"
echo ""
echo "To run tests:"
echo "   pytest"
echo ""
echo "To format code:"
echo "   black src/ tests/"
echo ""
