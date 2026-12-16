#!/bin/bash
p=; end=$(date -d 18:41:10 +%s)
# Ocupacion (busy %) del canal en uso de wtenda cada segundo, sin parar el AP ni sudo (diag 22c).
# Uso en SEC1: bash mide_ocupacion.sh  (graba hasta la hora de "end"; cambiarla antes de lanzarlo)
while [ $(date +%s) -lt $end ]; do
  l=$(/usr/sbin/iw dev wtenda survey dump | awk '/in use/{u=1} u&&/active time/{a=$4} u&&/busy time/{print a,$4; exit}')
  set -- $l
  [ -n "$p" ] && echo "$(date +%T) $(( 100*($2-pb)/($1-pa) ))"
  pa=$1; pb=$2; p=1; sleep 1
done
