#!/bin/bash
# Cliente de 'tfg-star' en el Tenda (wtenda), fuera de NetworkManager, con DHCP.
# wpa_supplicant ligado SOLO a wtenda; no toca el wpa_supplicant de NM ni wlan0.
# Uso: sudo bash sta_up.sh
set -e
IF=wtenda; D=$(dirname "$(readlink -f "$0")")
[ -f "$D/psk.txt" ] || { echo "Falta $D/psk.txt (contrasena WPA2 de tfg-star)"; exit 1; }
CONF=/run/tfg-star-wpa.conf
umask 077
cat > $CONF <<EOF
ctrl_interface=/run/wpa_supplicant_wtenda
update_config=0
network={
    ssid="tfg-star"
    psk="$(cat "$D/psk.txt")"
    key_mgmt=WPA-PSK
    proto=RSN
    pairwise=CCMP
}
EOF
[ -f /run/tfg-star-wpa.pid ] && kill $(cat /run/tfg-star-wpa.pid) 2>/dev/null || true
dhcpcd -x $IF 2>/dev/null || true
sleep 1
ip link set $IF up
wpa_supplicant -B -D nl80211 -i $IF -c $CONF -P /run/tfg-star-wpa.pid -f /var/log/tfg-star-wpa.log
for i in $(seq 20); do iw dev $IF link | grep -q Connected && break; sleep 1; done
iw dev $IF link
# DHCP solo en wtenda; sin ruta por defecto ni DNS (internet sigue por eth0)
dhcpcd -4 -w -t 20 --nohook resolv.conf --nogateway $IF
ip -br addr show $IF
