#!/bin/bash
# Para el AP tfg-star y su DHCP. Uso: sudo bash ap_down.sh
[ -f /run/tfg-star-hostapd.pid ] && kill $(cat /run/tfg-star-hostapd.pid) 2>/dev/null
[ -f /run/tfg-star-dnsmasq.pid ] && kill $(cat /run/tfg-star-dnsmasq.pid) 2>/dev/null
sleep 1; ip addr flush dev wtenda; ip link set wtenda down
echo "AP parado"
