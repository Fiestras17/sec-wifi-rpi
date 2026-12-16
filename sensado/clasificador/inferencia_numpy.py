#!/usr/bin/env python3
"""
Inferencia de modelo_trafico_interferencia.keras en NumPy puro, sin TensorFlow ni TFLite.

Por que: en la Raspberry Pi (Debian 13, Python 3.13, aarch64) ni `tflite-runtime` ni su
sucesor `ai-edge-litert` tienen rueda compilada para esa combinacion (ambos discontinuados
para Python > 3.11/3.12 en ARM); instalar el TensorFlow completo (~260 MB) va en contra de
la idea de modelo ligero para el borde. La arquitectura es pequena y conocida (la definimos
nosotros en entrenar_clasificador.py), asi que se reimplementa a mano la pasada hacia
adelante: 3x (Conv2D 3x3 "same" + ReLU + MaxPool2D 2x2, la ultima sin pooling), seguidas de
GlobalAveragePooling2D y 2 Dense (16, ReLU; 1, sigmoid).

Verificado frente al modelo real de Keras (ver HANDOFF.md): diferencia maxima de 6,6e-7 en
10 muestras reales de dataset_cnn/ (trafico e interferencia) - puro redondeo de float32, no
una aproximacion.

Uso:
  python inferencia_numpy.py --pesos pesos_cnn.npz --normalizacion modelo_trafico_interferencia_normalizacion.json --npz dataset_cnn/trafico/trafico_0001.npz
"""
import argparse
import json

import numpy as np

BINS_FREQ_DESTINO = 128


def cargar_pesos(ruta):
    pesos = np.load(ruta)
    return {k: pesos[k] for k in pesos.files}


def conv2d_same(x, kernel, bias):
    """Convolucion 2D, padding 'same', stride 1 (desplazar y acumular: una matmul (H,W,Cin)@(Cin,Cout)
    por cada posicion del kernel, sumadas - valido para kernel cuadrado de lado impar)."""
    kh, kw, cin, cout = kernel.shape
    ph, pw = kh // 2, kw // 2
    xp = np.pad(x, ((ph, ph), (pw, pw), (0, 0)))
    H, W, _ = x.shape
    out = np.zeros((H, W, cout), dtype=np.float32)
    for i in range(kh):
        for j in range(kw):
            out += xp[i:i + H, j:j + W, :] @ kernel[i, j]
    return out + bias


def maxpool2x2(x):
    H, W, C = x.shape
    H2, W2 = H // 2, W // 2
    xr = x[:H2 * 2, :W2 * 2].reshape(H2, 2, W2, 2, C)
    return xr.max(axis=(1, 3))


def forward(x, pesos):
    """x: array (128, 80, 1) ya normalizado ((valor - media) / desv). Devuelve P(interferencia) en [0,1]."""
    x = np.maximum(conv2d_same(x, pesos["conv2d_0"], pesos["conv2d_1"]), 0)
    x = maxpool2x2(x)
    x = np.maximum(conv2d_same(x, pesos["conv2d_1_0"], pesos["conv2d_1_1"]), 0)
    x = maxpool2x2(x)
    x = np.maximum(conv2d_same(x, pesos["conv2d_2_0"], pesos["conv2d_2_1"]), 0)
    x = x.mean(axis=(0, 1))
    x = np.maximum(x @ pesos["dense_0"] + pesos["dense_1"], 0)
    x = x @ pesos["dense_1_0"] + pesos["dense_1_1"]
    return float(1 / (1 + np.exp(-x[0])))


def preparar_espectrograma(db, media, desv, bins_destino=BINS_FREQ_DESTINO):
    """Reduce el espectrograma (n_bins_freq, n_t) a bins_destino bins de frecuencia (promediando
    grupos contiguos, igual que entrenar_clasificador.py) y lo normaliza con media/desv del entrenamiento."""
    n_bins, n_t = db.shape
    grupo = n_bins // bins_destino
    db_r = db[: grupo * bins_destino].reshape(bins_destino, grupo, n_t).mean(axis=1).astype(np.float32)
    return ((db_r - media) / desv)[..., np.newaxis]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pesos", default="pesos_cnn.npz")
    ap.add_argument("--normalizacion", default="modelo_trafico_interferencia_normalizacion.json")
    ap.add_argument("--npz", required=True, help="espectrograma a clasificar (formato de espectrograma_pluto.py)")
    a = ap.parse_args()

    pesos = cargar_pesos(a.pesos)
    with open(a.normalizacion) as f:
        norm = json.load(f)

    d = np.load(a.npz)
    x = preparar_espectrograma(d["dB"], norm["media"], norm["desv"], norm["bins_freq_destino"])
    p = forward(x, pesos)
    print(f"{a.npz}: P(interferencia) = {p:.4f}  ->  {'interferencia' if p > 0.5 else 'trafico'}")


if __name__ == "__main__":
    main()
