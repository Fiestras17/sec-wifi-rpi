#!/bin/bash
# ACTIVA el mesh en wlan1. Ejecutar solo cuando se autorice tocar wlan1:
#   bash ~/sec2_mesh/activar.sh
set -e
cd "$(dirname "$0")"
sudo mkdir -p /etc/sec2-mesh
sudo install -m 644 mesh.conf /etc/sec2-mesh/mesh.conf
sudo install -m 755 sec2-mesh-up sec2-mesh-down sec2-mesh-channel /usr/local/sbin/
sudo install -m 644 sec2-mesh.service /etc/systemd/system/sec2-mesh.service
# NetworkManager deja de gestionar wlan1 (wlan0 ya está excluida por 99-nexmon-wlan0-unmanaged.conf)
printf '[keyfile]\nunmanaged-devices=interface-name:wlan0;interface-name:wlan1\n' | sudo tee /etc/NetworkManager/conf.d/99-sec2-unmanaged.conf >/dev/null; sudo rm -f /etc/NetworkManager/conf.d/98-sec2-wlan1-unmanaged.conf /etc/NetworkManager/conf.d/99-nexmon-wlan0-unmanaged.conf; sudo nmcli general reload conf
sudo nmcli dev set wlan1 managed no || true
sudo systemctl daemon-reload
sudo systemctl enable --now sec2-mesh.service
sleep 3
/usr/sbin/iw dev wlan1 info | grep -E "type|ssid|channel"
sudo batctl if
ip -br addr show bat0
