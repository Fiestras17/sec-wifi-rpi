#!/bin/bash
# Configura nexmon_csi en wlan0 (BCM43455c0) para el enlace tfg-star.
# Uso: sudo bash csi_setup.sh <MAC_emisor> [canal/ancho]   p.ej. 02:00:00:00:00:01 36/20
# No toca el Tenda (wtenda) ni su wpa_supplicant/hostapd.
set -e
MAC=${1:?falta MAC del emisor}; CS=${2:-36/20}
ip link set wlan0 up
iw dev wlan0 set power_save off 2>/dev/null || true
P=$(makecsiparams -c $CS -C 1 -N 1 -m $MAC)
nexutil -Iwlan0 -s500 -b -l34 -v$P
echo "CSI: wlan0 canal $CS, emisor $MAC, params $P"
nexutil -Iwlan0 -k
