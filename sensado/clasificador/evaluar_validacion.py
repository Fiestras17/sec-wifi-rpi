#!/usr/bin/env python3
"""
Evalua un modelo ya entrenado (entrenar_clasificador.py) contra una tanda de validacion
capturada con capturar_muestras.sh, pensada para probar condiciones de interferencia
que el modelo NO vio en entrenamiento: distinto ancho de banda, distinta posicion dentro
del canal de 20 MHz y distinta potencia del interferente.

Uso:
  python evaluar_validacion.py --modelo modelo_trafico_interferencia --dataset ../../dataset_val
"""
import argparse
import glob
import json
import os
import re

import numpy as np
from tensorflow import keras

CLASES = ["trafico", "interferencia"]
PATRON = re.compile(r"^(trafico|interferencia)_(.+)_(\d{4})_g(-?\d+)\.npz$")


def cargar(directorio, bins_freq_destino):
    X, y, etiquetas, ganancias = [], [], [], []
    for et, clase in enumerate(CLASES):
        for f in sorted(glob.glob(os.path.join(directorio, clase, f"{clase}_*.npz"))):
            m = PATRON.match(os.path.basename(f))
            etiqueta = m.group(2) if m else "sin_etiqueta"
            d = np.load(f)
            db = d["dB"]
            n_bins, n_t = db.shape
            grupo = n_bins // bins_freq_destino
            db_r = db[: grupo * bins_freq_destino].reshape(bins_freq_destino, grupo, n_t).mean(axis=1)
            X.append(db_r.astype(np.float32))
            y.append(et)
            etiquetas.append(etiqueta)
            ganancias.append(float(d["ganancia_db"]))
    return np.array(X), np.array(y), np.array(etiquetas), np.array(ganancias)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--modelo", default="modelo_trafico_interferencia")
    ap.add_argument("--dataset", default="dataset_val")
    a = ap.parse_args()

    with open(f"{a.modelo}_normalizacion.json") as f:
        norm = json.load(f)
    modelo = keras.models.load_model(f"{a.modelo}.keras")

    X, y, etiquetas, ganancias = cargar(a.dataset, norm["bins_freq_destino"])
    print(f"Validacion: {len(X)} muestras ({np.bincount(y)} por clase)")

    Xn = (X - norm["media"]) / norm["desv"]
    Xn = Xn[..., np.newaxis]

    prob = modelo.predict(Xn, verbose=0).ravel()
    pred = (prob >= 0.5).astype(int)
    acierto = pred == y

    print(f"\nAcierto global: {acierto.mean():.3f} ({acierto.sum()}/{len(y)})")

    print("\nPor clase:")
    for et, clase in enumerate(CLASES):
        m = y == et
        print(f"  {clase:14s} n={m.sum():3d}  acierto={acierto[m].mean():.3f}")

    print("\nPor configuracion (solo interferencia, incluye ganancia del sensor):")
    for etiqueta in sorted(set(etiquetas[y == 1])):
        m = (y == 1) & (etiquetas == etiqueta)
        print(f"  {etiqueta:16s} n={m.sum():3d}  acierto={acierto[m].mean():.3f}  "
              f"prob.media(interferencia)={prob[m].mean():.3f}")

    print("\nPor ganancia del sensor:")
    for g in sorted(set(ganancias)):
        m = ganancias == g
        print(f"  ganancia {g:.0f} dB  n={m.sum():3d}  acierto={acierto[m].mean():.3f}")

    print("\nFallos (etiqueta real, etiqueta predicha, ganancia, config):")
    for i in np.where(~acierto)[0]:
        print(f"  real={CLASES[y[i]]:14s} pred={CLASES[pred[i]]:14s} "
              f"ganancia={ganancias[i]:.0f}dB config={etiquetas[i]} prob={prob[i]:.3f}")


if __name__ == "__main__":
    main()
