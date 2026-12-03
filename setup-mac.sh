#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
python3 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
chmod +x run.sh
echo ""
echo "Prêt. Pour tester avec la photo du parking :"
echo "PARKING_SOURCE=samples/parking.jpg PARKING_CONFIG=samples/config-photo.json ./run.sh"
