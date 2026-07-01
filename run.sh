#!/bin/bash
cd "$(dirname "$0")"

echo "================================"
echo " Mockup Pipeline - Running"
echo "================================"

if [ ! -f "wallbuddy_venv/bin/python" ]; then
    echo "ERROR: venv not found. Run install_packages.sh first."
    exit 1
fi

./wallbuddy_venv/bin/python main.py

echo ""
echo "Done! Check the Output folder for results."