#!/bin/bash
# Quick setup script for OpenRouter
# Usage: OPENROUTER_API_KEY=sk-or-... ./setup_openrouter.sh

if [ -f .env ]; then
    echo "⚠️  .env already exists; not overwriting it. Edit it directly instead."
    exit 1
fi

API_KEY="${OPENROUTER_API_KEY:-your_openrouter_api_key_here}"

echo "Setting up .env file for OpenRouter..."

cat > .env << EOF
# AI Provider Configuration
AI_PROVIDER=openrouter

# OpenRouter.io API Key
OPENROUTER_API_KEY=${API_KEY}

# Model to use (OpenRouter format)
# Available models: openai/gpt-4, openai/gpt-3.5-turbo, anthropic/claude-3-opus, etc.
OPENAI_MODEL=openai/gpt-4

# Flask Configuration
FLASK_ENV=development
SECRET_KEY=dev-secret-key-change-in-production
PORT=5000

# Output Directory
OUTPUT_DIR=output
EOF

echo "✅ .env file created with OpenRouter configuration!"
if [ "$API_KEY" = "your_openrouter_api_key_here" ]; then
    echo "⚠️  Edit .env and set OPENROUTER_API_KEY before running."
fi
echo "You can now run: make run"
