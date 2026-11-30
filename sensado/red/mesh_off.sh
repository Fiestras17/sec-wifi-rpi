#!/bin/bash
# Desactiva la mesh antigua (batman-adv + IBSS "mesh-net" en wlan0, canal 1) que levanta
# batman.service en cada arranque. La red actual es la estrella tfg-star (wtenda), y wlan0
# tiene que quedar libre para nexmon_csi: en la IBSS la radio se queda en el canal 1 y la CSI
# del canal de la red sale vacia (#19). Ademas, batman-start.sh hace killall wpa_supplicant,
# que en un cliente (SEC2...) tumba la conexion con el AP.
# Uso: sudo bash mesh_off.sh   (una vez por placa; no toca wtenda, hostapd, wpa_supplicant ni chrony)
# Deshacer: sudo systemctl enable --now batman.service
set -e
[ "$(id -u)" -eq 0 ] || { echo "Ejecutalo con sudo: sudo bash $0"; exit 1; }

if systemctl cat batman.service >/dev/null 2>&1; then
    systemctl disable batman.service
    systemctl stop batman.service || true   # oneshot sin ExecStop: solo lo marca inactivo
    echo "batman.service: $(systemctl is-enabled batman.service 2>/dev/null), $(systemctl is-active batman.service 2>/dev/null)"
else
    echo "batman.service no existe en esta placa"
fi

# Sacar wlan0 de bat0 y de la IBSS y dejarla en modo managed (la sube csi_setup.sh)
[ -e /sys/class/net/wlan0/master ] && ip link set wlan0 nomaster
iw dev wlan0 ibss leave 2>/dev/null || true
ip link set wlan0 down
iw dev wlan0 set type managed 2>/dev/null || true
# bat0 sin interfaces ya no sirve (y su 192.168.199.1/24 choca con el NAT de la VM)
if [ -e /sys/class/net/bat0 ] && ! ls /sys/class/net/bat0/lower_* >/dev/null 2>&1; then
    ip link del bat0 || true
fi

echo "wlan0: $(iw dev wlan0 info | grep -oE 'type [a-zA-Z]+')  (estado $(cat /sys/class/net/wlan0/operstate))"
echo "bat0:  $([ -e /sys/class/net/bat0 ] && echo 'sigue existiendo' || echo 'eliminada')"
echo "Siguiente: sudo bash $(dirname "$(readlink -f "$0")")/../csi/csi_setup.sh <MAC|todos> <canal>/20"
