#!/bin/bash
# En cada nodo cliente (SEC2, SEC3, SEC4): cuando wtenda se reasocia a tfg-star en otro canal (salto del AP, R5 #6),
# reconfigura nexmon (wlan0) a ese canal para seguir sacando CSI. Se deja corriendo en segundo plano.
# Uso: sudo bash seguir_canal.sh <MAC[,MAC...]|todos> [ancho=20]
#   p. ej.: sudo nohup bash ~/sensado/csi/seguir_canal.sh 02:00:00:00:00:01 > ~/sensado/seguir_canal.log 2>&1 &
MAC=${1:?"Uso: sudo bash seguir_canal.sh <MAC[,MAC...]|todos> [ancho]"}; BW=${2:-20}
D=$(dirname "$(readlink -f "$0")"); export PATH=$PATH:/usr/sbin:/sbin
canal(){ iw dev wtenda info | awk '/channel/{print $2; exit}'; }
ULT=""
aplicar(){ C=$(canal); [ -n "$C" ] && [ "$C" != "$ULT" ] || return 0
  echo "$(date +%T.%N | cut -c1-12) wtenda en el canal $C -> nexmon $C/$BW"
  bash "$D/csi_setup.sh" "$MAC" "$C/$BW" | tail -n 1; ULT=$C; }
aplicar
iw event -t | while read -r l; do case "$l" in *wtenda*connected\ to*|*wtenda*ch_switch*) aplicar ;; esac; done
