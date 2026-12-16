#!/bin/bash
# Diag 20: otras formas de medir la ocupacion de un canal con wlan0 (nexmon), tras el diag 19 (ruido = 0).
#   A) ruido (135) con wlan0 en monitor/promiscuo
#   B) iovar chanim_stats (bgnoise y estadisticas CCA por canal), volcado en hex
#   C) contadores del chip (nexutil -w) antes y despues de 2 s en el canal (glitches, PLCP malos...)
# Uso (desde una terminal en SEC1): bash ~/diag/run_20_ruido2.sh
# Solo toca wlan0; al final la deja como estaba (monitor/promisc a 0 y DOWN si lo estaba).
OUT=~/diag/20_ruido_canales2.txt
sudo -v || exit 1
NX="sudo timeout 5 nexutil -I wlan0"
ruido() { $NX -g135 -l4 -r 2>/dev/null | od -An -t d4 | tr -d ' '; }
{
echo "=== Diag 20 $(date '+%F %T') $(hostname)"
ESTADO=$(ip -br link show wlan0 | awk '{print $2}'); echo "wlan0 antes: $ESTADO"
sudo ip link set wlan0 up; sleep 1
echo "monitor antes: $($NX -m 2>&1) | promisc antes: $($NX -p 2>&1)"
for ch in 1 6 11; do
  echo; echo "################ canal $ch"
  $NX -k$ch/20 >/dev/null 2>&1; sleep 0.5; echo "chanspec: $($NX -k 2>&1)"
  echo "A0) ruido normal:     $(ruido) $(ruido) $(ruido)"
  $NX -m1 >/dev/null 2>&1; sleep 0.5
  echo "A1) ruido monitor=1:  $(ruido) $(ruido) $(ruido)"
  $NX -m0 >/dev/null 2>&1; $NX -p1 >/dev/null 2>&1; sleep 0.5
  echo "A2) ruido promisc=1:  $(ruido) $(ruido) $(ruido)"
  $NX -p0 >/dev/null 2>&1
  echo "B) chanim_stats (hex):"; $NX -g262 -l 256 -v chanim_stats 2>&1 | head -12
  echo "C1) contadores t=0:"; $NX -w > /tmp/cnt0 2>&1
  sleep 2
  echo "C2) contadores t=2s, solo los que cambian:"; $NX -w > /tmp/cnt1 2>&1
  diff /tmp/cnt0 /tmp/cnt1 | head -40
  [ "$ch" = 1 ] && { echo "C0) formato completo de -w (solo canal 1):"; head -60 /tmp/cnt1; }
done
$NX -m0 >/dev/null 2>&1; $NX -p0 >/dev/null 2>&1
[ "$ESTADO" = DOWN ] && sudo ip link set wlan0 down
echo; echo "wlan0 despues: $(ip -br link show wlan0 | awk '{print $2}')"
echo "=== fin $(date +%T)"
} 2>&1 | tee "$OUT"
