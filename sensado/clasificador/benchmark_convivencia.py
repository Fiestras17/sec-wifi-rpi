#!/usr/bin/env python3
"""
Banco de pruebas (R5, #6): ¿conviven en la misma Raspberry Pi la inferencia de la CNN
(inferencia_numpy.py, sin TensorFlow/TFLite) y el sensado continuo con el Pluto de
vigilante_canal.py? Corre cada tarea en su propio proceso (no hilo: el GIL no serviria
para medir contencion real de CPU) durante --segundos, primero por separado y luego a la
vez, y compara la latencia.

Resultados reales en SEC3 (15/12/2026, ver HANDOFF.md):
  CNN sola:    19,9 ms/inferencia  (50,2 iter/s)
  CNN+Pluto:   22,4 ms/inferencia  (44,7 iter/s)   ->  +12 %
  Pluto solo:   5,7 ms/medida      (174,3 iter/s)
  Pluto+CNN:    6,1 ms/medida      (162,9 iter/s)  ->  +7 %
Degradacion moderada, no un fallo - y es una prueba de estres (las dos tareas a maxima
velocidad sin pausas); en uso real, vigilante_canal.py solo necesita una medida/inferencia
por segundo (--intervalo), muy por debajo de este limite.

Uso:
  python3 benchmark_convivencia.py cnn   --segundos 10
  python3 benchmark_convivencia.py pluto --segundos 10
  python3 benchmark_convivencia.py both  --segundos 10
"""
import argparse
import multiprocessing as mp
import time

import numpy as np

from inferencia_numpy import cargar_pesos, forward

BINS_FREQ_DESTINO = 128


def tarea_cnn(segundos, cola, pesos_path):
    pesos = cargar_pesos(pesos_path)
    rng = np.random.default_rng(0)
    x = (rng.standard_normal((BINS_FREQ_DESTINO, 80, 1)) * 8 - 60).astype(np.float32)  # dB sintetico tipico
    n = 0
    t_fin = time.time() + segundos
    t0 = time.time()
    while time.time() < t_fin:
        forward(x, pesos)
        n += 1
    dt = time.time() - t0
    cola.put(("cnn", n, dt))


def tarea_pluto(segundos, cola, ganancia=40, ancho=20e6, muestras=1 << 14, uri="ip:192.168.2.1"):
    import adi
    sdr = adi.Pluto(uri)
    sdr.sample_rate = int(ancho)
    sdr.rx_rf_bandwidth = int(ancho)
    sdr.rx_enabled_channels = [0]
    sdr.gain_control_mode_chan0 = "manual"
    sdr.rx_hardwaregain_chan0 = ganancia
    sdr.rx_buffer_size = muestras
    sdr.rx_lo = int(2462e6)  # canal 11
    n = 0
    t_fin = time.time() + segundos
    t0 = time.time()
    while time.time() < t_fin:
        x = sdr.rx()
        p = np.mean(np.abs(x.astype(np.complex128)) ** 2)
        10 * np.log10(max(p, 1e-12) / (2 ** 14) ** 2)
        n += 1
    dt = time.time() - t0
    sdr.rx_destroy_buffer()
    cola.put(("pluto", n, dt))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("modo", choices=["cnn", "pluto", "both"])
    ap.add_argument("--segundos", type=float, default=10)
    ap.add_argument("--pesos", default="pesos_cnn.npz")
    a = ap.parse_args()

    cola = mp.Queue()
    procs = []
    if a.modo in ("cnn", "both"):
        procs.append(mp.Process(target=tarea_cnn, args=(a.segundos, cola, a.pesos)))
    if a.modo in ("pluto", "both"):
        procs.append(mp.Process(target=tarea_pluto, args=(a.segundos, cola)))

    t0 = time.time()
    for pr in procs:
        pr.start()
    for pr in procs:
        pr.join()
    pared = time.time() - t0

    resultados = {}
    while not cola.empty():
        nombre, n, dt = cola.get()
        resultados[nombre] = (n, dt)

    print(f"Modo: {a.modo}  (duracion real del banco: {pared:.1f} s)")
    for nombre, (n, dt) in resultados.items():
        ms = dt / n * 1000 if n else float("nan")
        print(f"  {nombre:6s}: {n:5d} iteraciones en {dt:.2f} s  ->  {ms:.2f} ms/iteracion  "
              f"({n / dt:.2f} iter/s)")


if __name__ == "__main__":
    main()
