#!/bin/bash
# Diag 22: salto de canal del AP con elige_canal.sh (ap_up.sh acs) y nexmon al canal nuevo (#6).
# Uso (desde una terminal en SEC1): bash ~/diag/run_22_salto_acs.sh
OUT=~/diag/22_salto_acs.txt
R=~/sensado/red; C=~/sensado/csi
sudo -v || exit 1
{
echo "=== Diag 22 $(date '+%F %T') $(hostname)"
echo "--- antes: canal $(/usr/sbin/iw dev wtenda info | awk '/channel/{print $2; exit}')"
T0=$(date +%s.%N)
sudo bash $R/ap_down.sh
sudo bash $R/ap_up.sh acs || { echo "ERROR en ap_up.sh acs"; exit 1; }
T1=$(date +%s.%N)
sudo bash $C/csi_setup.sh 02:00:00:00:00:02 auto
echo "--- tiempo de salto (ap_down + medida + ap_up): $(echo "$T1 - $T0" | bc) s"
echo "=== fin $(date +%T)"
} 2>&1 | tee "$OUT"
