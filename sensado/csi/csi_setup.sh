#!/bin/bash
# Configura nexmon_csi en wlan0 (BCM43455c0). Hay que lanzarlo tras cada arranque (el filtro se pierde).
# Uso: sudo bash csi_setup.sh <MAC[,MAC...]|todos> [canal/ancho|auto]
#   MAC:   solo tramas de ese emisor (segunda direccion 802.11), p. ej. 02:00:00:00:00:01
#   MAC,MAC: hasta 4 emisores separados por comas (limite de makecsiparams -m, comprobado el 02/12)
#   todos: sin filtro de MAC; CSI de todas las tramas OFDM del canal (cada trama trae su MAC)
#   canal/ancho: 36/20 por defecto; 36/40, 36/80, 6/20...
#   auto:  el canal en el que esta ahora el adaptador de la red (wtenda), a 20 MHz: en SEC1 el del AP
#          (tambien si lo eligio el ACS) y en los clientes el del AP al que estan conectados.
#          Sirve para reconfigurar nexmon tras un salto de canal (#6).
# No toca el adaptador de la red (wtenda) ni su wpa_supplicant/hostapd.
set -e
U="Uso: sudo bash csi_setup.sh <MAC[,MAC...]|todos> [canal/ancho|auto]"
MAC=${1:?"$U"}; CS=${2:-36/20}
if [ "$MAC" != todos ] && [ "$(echo "$MAC" | tr ',' '\n' | wc -l)" -gt 4 ]; then
    echo "makecsiparams -m admite hasta 4 MAC; para mas, usa 'todos' y separa por MAC al procesar"; exit 1; fi
if [ "$CS" = auto ]; then
    CH=$(iw dev wtenda info 2>/dev/null | awk '/channel/{print $2; exit}')
    [ -n "$CH" ] || { echo "auto: wtenda no esta en ningun canal (AP parado o cliente sin conectar). Indica canal/ancho."; exit 1; }
    CS=$CH/20; echo "auto: wtenda esta en el canal $CH -> $CS"
fi
# wlan0 tiene que estar libre: la mesh antigua (batman.service) la deja en la IBSS mesh-net,
# canal 1, y entonces nexmon no ve el canal de la red (#19). Si sigue ahi, la saco.
if [ -e /sys/class/net/wlan0/master ] || iw dev wlan0 info | grep -q "type IBSS"; then
    echo "Aviso: wlan0 estaba en la mesh antigua (IBSS/bat0); la saco."
    echo "       Para que no vuelva al arrancar: sudo bash $(dirname "$(readlink -f "$0")")/../red/mesh_off.sh"
    ip link set wlan0 nomaster 2>/dev/null || true
    iw dev wlan0 ibss leave 2>/dev/null || true
    ip link set wlan0 down
    iw dev wlan0 set type managed 2>/dev/null || true
fi
ip link set wlan0 up
iw dev wlan0 set power_save off 2>/dev/null || true
if [ "$MAC" = todos ]; then P=$(makecsiparams -c $CS -C 1 -N 1); else P=$(makecsiparams -c $CS -C 1 -N 1 -m $MAC); fi
nexutil -Iwlan0 -s500 -b -l34 -v$P
echo "CSI: wlan0 canal $CS, emisor(es) $MAC, params $P"
nexutil -Iwlan0 -k
