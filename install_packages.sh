#!/bin/bash
cd "$(dirname "$0")"

echo "================================"
echo " Step 2 - Install Packages"
echo "================================"

PYTHON311=$(command -v python3.11)

if [ -z "$PYTHON311" ]; then
    echo "ERROR: Python 3.11 not found. Run install_python.sh first."
    exit 1
fi

if [ ! -f "wallbuddy_venv/bin/python" ]; then
    echo "Creating virtual environment..."
    "$PYTHON311" -m venv wallbuddy_venv
else
    echo "venv already exists, skipping."
fi

echo "Upgrading pip..."
./wallbuddy_venv/bin/pip install --quiet --upgrade pip

echo "Installing dependencies..."
./wallbuddy_venv/bin/pip install pillow numpy opencv-python psd-tools python-dotenv openai openpyxl boto3 scipy aggdraw

echo ""
echo "================================"
echo " All packages installed!"
echo " Run run.sh to process orders."
echo "================================"