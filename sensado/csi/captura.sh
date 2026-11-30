#!/bin/bash
# Captura CSI (UDP 5500 en wlan0) sincronizada entre nodos.
# Uso: sudo bash captura.sh <nombre> <duracion_s> [epoch_inicio] [ping_destino]
#   epoch_inicio: espera hasta ese instante (date +%s) para arrancar a la vez en ambos nodos.
#   ping_destino: si se da, genera trafico con ping -i 0.01 durante la captura.
NOMBRE=${1:?nombre}; DUR=${2:-60}; T0=${3:-0}; DST=$4
D=$(dirname "$(readlink -f "$0")")/../capturas; mkdir -p "$D"
F="$D/${NOMBRE}_$(hostname).pcap"
while [ "$(date +%s)" -lt "$T0" ]; do sleep 0.05; done
echo "inicio $(date +%s.%N) $(hostname) -> $F"
[ -n "$DST" ] && ping -q -i 0.01 -w $((DUR+1)) "$DST" > "${F%.pcap}_ping.txt" 2>&1 &
timeout $DUR tcpdump -i wlan0 -nn -s 0 -w "$F" dst port 5500 2>"${F%.pcap}_tcpdump.txt"
wait
chown "${SUDO_USER:-proyecto}": "$D"/${NOMBRE}_* 2>/dev/null
echo "fin $(date +%s.%N)"; tail -n 2 "${F%.pcap}_ping.txt" 2>/dev/null
python3 "$(dirname "$(readlink -f "$0")")/pcap_resumen.py" "$F" $DUR
