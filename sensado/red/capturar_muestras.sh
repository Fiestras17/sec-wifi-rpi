#!/bin/bash
# Captura N muestras etiquetadas de espectrograma_pluto.py para el dataset del clasificador de
# trafico/interferencia (sensado/clasificador/), con el Pluto sensor en SEC3. Sirve tanto para
# ampliar el dataset de entrenamiento como para generar una tanda de validacion con una etiqueta
# de configuracion propia (p. ej. el ancho/desplazamiento/ganancia del interferente), guardandola
# en un directorio base distinto para que no se mezcle con el entrenamiento.
#
# Barre la ganancia RX del Pluto en varios escalones (por defecto 40,25 dB): con ganancia fija a
# 40 dB un enlace muy cercano satura y da siempre el mismo techo en dBFS.
#
# Uso: bash capturar_muestras.sh <clase> <etiqueta> <n_muestras> <canal> [duracion=0.5] [ganancias="40,25"] [base=dataset_cnn]
#   bash capturar_muestras.sh trafico ctrl 20 11 0.5 "40,25" dataset_cnn
#   bash capturar_muestras.sh interferencia bw5dp7g0 4 11 0.5 "40,25" dataset_val
CLASE=$1; ETIQ=$2; N=$3; CANAL=$4; DUR=${5:-0.5}; GANANCIAS_STR=${6:-"40,25"}; BASE=${7:-dataset_cnn}
IFS=',' read -ra GANANCIAS <<< "$GANANCIAS_STR"
NG=${#GANANCIAS[@]}
D=~/$BASE/$CLASE; mkdir -p "$D"
INICIO=$(ls "$D" 2>/dev/null | grep -oE '[0-9]{4}' | sort -n | tail -1)
INICIO=${INICIO:-0}
for i in $(seq 1 $N); do
  N2=$(printf "%04d" $((10#$INICIO + i)))
  G=${GANANCIAS[$(( (i - 1) % NG ))]}
  echo "=== $(date +%T) $CLASE $ETIQ $N2 ganancia=${G}dB ===" >> "$D/captura.log"
  ~/sensado/venv/bin/python3 ~/sensado/red/espectrograma_pluto.py --canal $CANAL --duracion $DUR --ancho 20e6 \
    --ganancia "$G" --salida "$D/${CLASE}_${ETIQ}_${N2}_g${G}" >> "$D/captura.log" 2>&1
  echo "[$i/$N] $CLASE $ETIQ $N2 ganancia=${G}dB"
done
