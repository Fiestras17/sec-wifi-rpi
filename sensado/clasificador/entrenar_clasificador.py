#!/usr/bin/env python3
"""
Entrena un clasificador de 2 clases (trafico vs interferencia) a partir de los espectrogramas
capturados con espectrograma_pluto.py / capturar_muestras.sh (ver sensado/red/).

Arquitectura deliberadamente pequena para que la inferencia sea rapida (pensada para poder
correr en la propia Raspberry Pi dentro de vigilante_canal.py, no solo en el PC de entrenamiento):
3 bloques Conv2D+MaxPool sobre el espectrograma reducido en frecuencia (2048 bins -> 128,
promediando grupos de 16 bins contiguos; la resolucion fina no aporta nada para distinguir un
suelo de ruido mas alto de uno mas bajo) seguidos de GlobalAveragePooling2D y dos Dense.
Unos pocos miles de parametros en total (ver "Parametros totales" al ejecutar).

Uso:
  python entrenar_clasificador.py --dataset ../../dataset_cnn --salida modelo_trafico_interferencia
"""
import argparse
import glob
import json
import os

import numpy as np
import tensorflow as tf
from tensorflow import keras
from tensorflow.keras import layers

CLASES = ["trafico", "interferencia"]
BINS_FREQ_DESTINO = 128


def cargar_dataset(directorio):
    X, y, ganancias = [], [], []
    for etiqueta, clase in enumerate(CLASES):
        for f in sorted(glob.glob(os.path.join(directorio, clase, f"{clase}_*.npz"))):
            d = np.load(f)
            db = d["dB"]
            n_bins, n_t = db.shape
            grupo = n_bins // BINS_FREQ_DESTINO
            db_r = db[: grupo * BINS_FREQ_DESTINO].reshape(BINS_FREQ_DESTINO, grupo, n_t).mean(axis=1)
            X.append(db_r.astype(np.float32))
            y.append(etiqueta)
            ganancias.append(float(d["ganancia_db"]))
    return np.array(X), np.array(y), np.array(ganancias)


def construir_modelo(forma_entrada):
    entrada = keras.Input(shape=forma_entrada)
    x = layers.Conv2D(8, 3, padding="same", activation="relu")(entrada)
    x = layers.MaxPool2D()(x)
    x = layers.Conv2D(16, 3, padding="same", activation="relu")(x)
    x = layers.MaxPool2D()(x)
    x = layers.Conv2D(16, 3, padding="same", activation="relu")(x)
    x = layers.GlobalAveragePooling2D()(x)
    x = layers.Dense(16, activation="relu")(x)
    salida = layers.Dense(1, activation="sigmoid")(x)
    modelo = keras.Model(entrada, salida)
    modelo.compile(optimizer="adam", loss="binary_crossentropy", metrics=["accuracy"])
    return modelo


def dividir(y, semilla, frac_val=0.15, frac_test=0.15):
    """Reparto estratificado por clase (no por ganancia: ya estan ~balanceadas por construccion)."""
    rng = np.random.default_rng(semilla)
    idx_train, idx_val, idx_test = [], [], []
    for etiqueta in (0, 1):
        idx_clase = np.where(y == etiqueta)[0]
        rng.shuffle(idx_clase)
        n = len(idx_clase)
        n_val = int(round(n * frac_val))
        n_test = int(round(n * frac_test))
        idx_val += list(idx_clase[:n_val])
        idx_test += list(idx_clase[n_val : n_val + n_test])
        idx_train += list(idx_clase[n_val + n_test :])
    return np.array(idx_train), np.array(idx_val), np.array(idx_test)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", default="dataset_cnn")
    ap.add_argument("--salida", default="modelo_trafico_interferencia")
    ap.add_argument("--epocas", type=int, default=60)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--semilla", type=int, default=0)
    a = ap.parse_args()

    tf.random.set_seed(a.semilla)

    X, y, ganancias = cargar_dataset(a.dataset)
    print(f"Dataset: {len(X)} muestras, forma por muestra {X.shape[1:]}, por clase {np.bincount(y)}")

    idx_train, idx_val, idx_test = dividir(y, semilla=a.semilla)
    print(f"Reparto: train={len(idx_train)} val={len(idx_val)} test={len(idx_test)}")

    media = float(X[idx_train].mean())
    desv = float(X[idx_train].std())
    Xn = (X - media) / desv
    Xn = Xn[..., np.newaxis]

    modelo = construir_modelo(Xn.shape[1:])
    modelo.summary()
    print("Parametros totales:", modelo.count_params())

    cb = [keras.callbacks.EarlyStopping(monitor="val_loss", patience=10, restore_best_weights=True)]
    modelo.fit(
        Xn[idx_train], y[idx_train],
        validation_data=(Xn[idx_val], y[idx_val]),
        epochs=a.epocas, batch_size=a.batch, callbacks=cb, verbose=2,
    )

    test_loss, test_acc = modelo.evaluate(Xn[idx_test], y[idx_test], verbose=0)
    print(f"\nTest global: loss={test_loss:.4f} acc={test_acc:.4f} (n={len(idx_test)})")

    for g in sorted(set(ganancias[idx_test])):
        m = ganancias[idx_test] == g
        if m.sum() == 0:
            continue
        _, acc = modelo.evaluate(Xn[idx_test][m], y[idx_test][m], verbose=0)
        print(f"  ganancia {g:.0f} dB (n={int(m.sum())}): acc={acc:.4f}")

    modelo.save(f"{a.salida}.keras")
    with open(f"{a.salida}_normalizacion.json", "w") as f:
        json.dump(
            {"media": media, "desv": desv, "bins_freq_destino": BINS_FREQ_DESTINO, "clases": CLASES},
            f, indent=2,
        )
    print(f"\nGuardado {a.salida}.keras y {a.salida}_normalizacion.json")


if __name__ == "__main__":
    main()
