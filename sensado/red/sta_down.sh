#!/bin/bash
# Para el cliente tfg-star en wtenda. Uso: sudo bash sta_down.sh
dhcpcd -x wtenda 2>/dev/null
[ -f /run/tfg-star-wpa.pid ] && kill $(cat /run/tfg-star-wpa.pid) 2>/dev/null
sleep 1; ip addr flush dev wtenda; ip link set wtenda down
echo "Cliente parado"
