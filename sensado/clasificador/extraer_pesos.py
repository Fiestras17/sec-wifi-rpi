#!/usr/bin/env python3
"""
Extrae los pesos entrenados de modelo_trafico_interferencia.keras a un .npz de NumPy puro,
para poder desplegar la inferencia en la Raspberry Pi sin TensorFlow (ver inferencia_numpy.py
y HANDOFF.md: ni tflite-runtime ni ai-edge-litert tienen rueda para Python 3.13/aarch64, la
version de Debian 13 en las Pi).

Uso:
  python extraer_pesos.py --modelo modelo_trafico_interferencia.keras --salida pesos_cnn.npz
"""
import argparse

import numpy as np
import tensorflow as tf


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--modelo", default="modelo_trafico_interferencia.keras")
    ap.add_argument("--salida", default="pesos_cnn.npz")
    a = ap.parse_args()

    modelo = tf.keras.models.load_model(a.modelo)
    pesos = {}
    for capa in modelo.layers:
        w = capa.get_weights()
        if not w:
            continue
        for i, arr in enumerate(w):
            pesos[f"{capa.name}_{i}"] = arr.astype(np.float32)

    np.savez(a.salida, **pesos)
    print(f"Guardado {a.salida}")
    print("Claves:", list(pesos.keys()))


if __name__ == "__main__":
    main()
