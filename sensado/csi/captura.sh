#!/bin/bash
# Captura CSI (UDP 5500 en wlan0), opcionalmente sincronizada entre nodos y con trafico propio.
# Uso: sudo bash captura.sh <nombre> <duracion_s> [inicio] [ping_destino]
#   inicio: cuando empezar. "ya" o 0 = ahora (por defecto); "HH:MM[:SS]" = a esa hora de hoy
#           (mismo valor en todos los nodos para capturar a la vez; requiere hora sincronizada, #5);
#           o un epoch (date +%s).
#   ping_destino: si se da, genera trafico con ping -i 0.01 durante la captura (p. ej. 10.20.0.1).
#           Sin el, solo se captura lo que ya haya en el canal (p. ej. las balizas del AP, ~10/s).
# Antes: csi_setup.sh <MAC|todos> <canal>/<ancho> (tras cada arranque; wlan0 debe estar arriba).
NOMBRE=${1:?"Uso: sudo bash captura.sh <nombre> <duracion_s> [ya|HH:MM[:SS]|epoch] [ping_destino]"}
DUR=${2:-60}; INI=${3:-ya}; DST=$4
case "$INI" in
  ya|0) T0=0 ;;
  *:*)  T0=$(date -d "$INI" +%s) || { echo "Hora no valida: $INI (formato HH:MM[:SS])"; exit 1; } ;;
  *[!0-9]*|'') echo "Inicio no valido: '$INI'. Usa ya, HH:MM[:SS] o un epoch (date +%s)"; exit 1 ;;
  *)    T0=$INI ;;
esac
[ "$T0" -ne 0 ] && [ "$T0" -lt "$(date +%s)" ] && { echo "La hora de inicio ($INI) ya ha pasado"; exit 1; }
ip link show wlan0 2>/dev/null | grep -q "state UP\|,UP" || {
  echo "wlan0 no esta activa: ejecuta antes sudo bash $(dirname "$(readlink -f "$0")")/csi_setup.sh <MAC|todos> <canal>/20"; exit 1; }
IW=$(command -v iw || echo /usr/sbin/iw)
$IW dev wlan0 info 2>/dev/null | grep -q "type IBSS" && {
  echo "wlan0 esta en la mesh antigua (IBSS, canal 1) y no veria el canal de la red (#19)."
  echo "Ejecuta antes csi_setup.sh (la saca) y, una vez por placa, sudo bash $(dirname "$(readlink -f "$0")")/../red/mesh_off.sh"; exit 1; }
D=$(readlink -f "$(dirname "$(readlink -f "$0")")/../capturas"); mkdir -p "$D"
chown "${SUDO_USER:-proyecto}": "$D" 2>/dev/null   # con sudo, la carpeta no debe quedar de root
F="$D/${NOMBRE}_$(hostname).pcap"
[ "$T0" -ne 0 ] && echo "esperando hasta $(date -d "@$T0" +%T) ..."
while [ "$(date +%s)" -lt "$T0" ]; do sleep 0.05; done
echo "inicio $(date +%s.%N) $(hostname) -> $F"
[ -n "$DST" ] && ping -q -i 0.01 -w $((DUR+1)) "$DST" > "${F%.pcap}_ping.txt" 2>&1 &
timeout $DUR tcpdump -i wlan0 -nn -s 0 -w "$F" dst port 5500 2>"${F%.pcap}_tcpdump.txt"
wait
chown "${SUDO_USER:-proyecto}": "$D"/${NOMBRE}_* 2>/dev/null
echo "fin $(date +%s.%N)"; [ -n "$DST" ] && tail -n 2 "${F%.pcap}_ping.txt"
if [ ! -s "$F" ]; then echo "ERROR: no se ha creado la captura. tcpdump dice:"; cat "${F%.pcap}_tcpdump.txt"; exit 1; fi
# Un pcap sin tramas ocupa 24 bytes (solo la cabecera): no basta con -s
if grep -q "^0 packets captured" "${F%.pcap}_tcpdump.txt"; then
  echo "ERROR: 0 tramas CSI en $F. Revisa: csi_setup.sh tras el arranque, canal igual al del AP"
  echo "       (iw dev wtenda info), MAC del emisor correcta y que haya trafico (ping_destino)."; exit 1; fi
PY=python3; [ -x "$D/../venv/bin/python" ] && PY="$D/../venv/bin/python"
$PY "$(dirname "$(readlink -f "$0")")/pcap_resumen.py" "$F" $DUR
