#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
DIR="$(pwd)"

sudo apt update
sudo apt install -y python3-opencv python3-numpy python3-fastapi python3-uvicorn
sudo apt install -y python3-picamera2 || echo "picamera2 non installé, la caméra USB sera utilisée"
chmod +x run.sh

if [ "$1" = "--service" ]; then
  sudo tee /etc/systemd/system/parking.service > /dev/null <<EOF
[Unit]
Description=Parking Live
After=network-online.target

[Service]
User=$USER
WorkingDirectory=$DIR
ExecStart=$DIR/run.sh
Restart=always

[Install]
WantedBy=multi-user.target
EOF
  sudo systemctl daemon-reload
  sudo systemctl enable --now parking
  echo "Service installé : Parking Live démarre tout seul au démarrage du Pi"
fi

echo ""
echo "Installation terminée. Lance ./run.sh"
