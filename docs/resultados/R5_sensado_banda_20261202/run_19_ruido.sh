#!/bin/bash
# Diag 19: ¿da el firmware de nexmon (wlan0) el ruido de fondo por canal? (sensado de banda para R5 #6)
# Uso (desde tu terminal, pide la contraseña de sudo una vez): bash ~/diag/run_19_ruido.sh
# Solo toca wlan0 (cambia su canal); no toca el AP (wtenda). Al final deja wlan0 como estaba.
OUT=~/diag/19_ruido_canales.txt
sudo -v || exit 1
NX="sudo timeout 5 nexutil -I wlan0"
ruido() { $NX -g135 -l4 -r 2>/dev/null | od -An -t d4 | tr -d ' '; }   # WLC_GET_PHY_NOISE (135), dBm
{
echo "=== Diag 19 $(date '+%F %T') $(hostname)"
ESTADO=$(ip -br link show wlan0 | awk '{print $2}'); echo "wlan0 antes: $ESTADO"
sudo ip link set wlan0 up; sleep 1
echo "--- revinfo"; $NX -V 2>&1 | head -6
echo "--- chanspec actual: $($NX -k 2>&1)"
echo "--- ruido de fondo (dBm), 5 lecturas por canal, 0,3 s entre lecturas"
for ch in 1 2 3 4 5 6 7 8 9 10 11 12 13; do
  $NX -k$ch/20 >/dev/null 2>&1; sleep 0.5
  L=""; for i in 1 2 3 4 5; do L="$L $(ruido)"; sleep 0.3; done
  printf "canal %2s | chanspec %-28s | ruido:%s\n" "$ch" "$($NX -k 2>&1 | tr '\n' ' ')" "$L"
done
echo "--- iw survey dump wlan0 (arriba)"; sudo /usr/sbin/iw dev wlan0 survey dump 2>&1 | head -30
[ "$ESTADO" = DOWN ] && sudo ip link set wlan0 down
echo "wlan0 despues: $(ip -br link show wlan0 | awk '{print $2}')"
echo "=== fin $(date +%T)"
} 2>&1 | tee "$OUT"
