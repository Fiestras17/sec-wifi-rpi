#!/bin/bash
# Elige el canal de 2,4 GHz mas libre a partir del tiempo ocupado (CCA) que da 'iw survey dump' (#6).
# Sustituye al ACS de hostapd, que no funciona con el MT7610U (mt76x0u): su survey no trae ruido de fondo.
# Uso: sudo bash elige_canal.sh [interfaz] [escaneos] [canales]
#   interfaz: wtenda por defecto. Tiene que estar arriba y NO en modo AP (parar antes el AP: ap_down.sh)
#   escaneos: barridos de la banda que se suman (3 por defecto, ~1 s cada uno). 0 = no escanear y usar
#             los datos del ultimo escaneo (sirve sin sudo, para pruebas)
#   canales:  candidatos, p. ej. 1-13 (por defecto), 1-11 o 1,6,11
# Salida: el canal elegido por stdout (solo el numero); la tabla de medidas por stderr.
# Puntuacion de cada candidato c: media ponderada de la ocupacion de los canales c-4..c+4 que existen (1-13):
#   peso del propio canal = PESO_PROPIO (2 por defecto: es el tiempo de aire que el AP compartiria)
#   peso de un vecino a distancia d = (22 - 5*|d|)/22 (0,77; 0,55; 0,32; 0,09), segun cuanto se solapan.
# Se divide por la suma de pesos de los vecinos que existen; asi los extremos (1 y 13) no salen
# favorecidos por tener menos vecinos (diag 22: con la suma sin normalizar eligio el 1 con un 33 %
# frente al 2 con un 7 %). Gana la puntuacion mas baja; a igualdad, la menor ocupacion propia.
# Variable de entorno opcional: PESO_PROPIO=1 para pesar igual el propio canal y un solape total.
IF=${1:-wtenda}; N=${2:-3}; LISTA=${3:-1-13}
IW=$(command -v iw || echo /usr/sbin/iw)
[ -e /sys/class/net/$IF ] || { echo "No existe la interfaz $IF" >&2; exit 1; }
CAND=""; for t in ${LISTA//,/ }; do
  if [[ "$t" == *-* ]]; then CAND="$CAND $(seq ${t%-*} ${t#*-})"; else CAND="$CAND $t"; fi
done
FREQS=$(for c in $(seq 1 13); do echo -n "$((2407 + 5 * c)) "; done)
T=$(mktemp); trap 'rm -f $T' EXIT
leer() { $IW dev $IF survey dump 2>/dev/null | awk '/frequency/{f=$2} /active time/{a=$4} /busy time/{if (f < 2480) print f, $4, a}' >> $T; }
if [ "$N" -gt 0 ]; then
  $IW dev $IF info 2>/dev/null | grep -q "type AP" && { echo "$IF esta en modo AP: para antes el AP (ap_down.sh)" >&2; exit 1; }
  ip link set $IF up 2>/dev/null
  for i in $(seq $N); do
    $IW dev $IF scan freq $FREQS >/dev/null 2>&1 || { sleep 1; $IW dev $IF scan freq $FREQS >/dev/null 2>&1; } \
      || { echo "Fallo el escaneo $i en $IF (¿sin sudo o interfaz ocupada?)" >&2; exit 1; }
    leer
  done
else
  leer
fi
[ -s $T ] || { echo "Sin datos de 'iw survey dump' en $IF: el driver no da tiempo ocupado" >&2; exit 1; }
awk -v cand="$CAND" -v w0="${PESO_PROPIO:-2}" '
  { c = ($1 - 2407) / 5; B[c] += $2; A[c] += $3 }
  END {
    for (c = 1; c <= 13; c++) P[c] = (A[c] > 0) ? 100 * B[c] / A[c] : 0
    n = split(cand, L, " "); mejor = ""
    for (i = 1; i <= n; i++) {
      c = L[i] + 0; if (c < 1 || c > 13 || A[c] == 0) continue
      s = 0; ws = 0
      for (d = -4; d <= 4; d++) {
        v = c + d; if (v < 1 || v > 13) continue
        w = (d == 0) ? w0 : (22 - 5 * (d < 0 ? -d : d)) / 22
        s += P[v] * w; ws += w
      }
      S[c] = s / ws; ok[c] = 1
      if (mejor == "" || S[c] < S[mejor] || (S[c] == S[mejor] && P[c] < P[mejor])) mejor = c
    }
    printf "canal  ocupado  puntuacion (media ponderada: propio x%s, vecinos por solape)\n", w0 > "/dev/stderr"
    for (c = 1; c <= 13; c++)
      printf "%5d  %6.0f %%  %s%s\n", c, P[c], (ok[c] ? sprintf("%8.1f", S[c]) : "       -"), (c == mejor ? "   <- elegido" : "") > "/dev/stderr"
    if (mejor == "") { print "Ningun canal candidato con datos" > "/dev/stderr"; exit 1 }
    print mejor
  }' $T
