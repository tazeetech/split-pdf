#!/bin/bash
set -e

# Upgrade pip to latest version
pip install --upgrade pip

# Install system dependencies if needed (for PyMuPDF)
# These are usually available on Render, but we ensure compatibility
apt-get update && apt-get install -y build-essential || true

# Install Python dependencies
pip install --only-binary :all: -r requirements.txt || pip install -r requirements.txt

