#!/usr/bin/env python3
"""
Espectrograma de un canal con el segundo ADALM-Pluto en RX (SEC1/SEC3...), sin pasar por ninguna
tarjeta WiFi: potencia real por frecuencia y tiempo, de cualquier energia (WiFi o no). Complementa a
sondeo_canal_pluto.py (una cifra por canal) con la evolucion en frecuencia y en tiempo.

Como se captura (importante para interpretar el eje de tiempo) — MEDIDO el 01/12 en SEC3 con un Pluto
real, no es la suposicion optimista de la primera version de este script:
  El Pluto NO hace streaming continuo a 20 MS/s desde Python/libiio: se piden bloques de --muestras
  uno detras de otro con sdr.rx(), y cada bloque tarda en llegar bastante mas que su propia duracion
  de RF (un bloque de 1048576 muestras son ~52 ms de radio, pero tardo ~0,4 s reales en llegar por USB,
  tanto con el backend 'ip:' como con el 'usb:' nativo: es un limite de transferencia real, de unos
  20-25 MB/s efectivos, no un detalle de protocolo). Para 20 MHz eso es un "hueco ciego" de en torno al
  85-90 % del tiempo real: lo que se captura son fotos de ~52 ms cada ~0,4-0,5 s, NO un espectrograma
  sin huecos. Sirve para ver patrones que se repiten o que duran mas que ese hueco (una interferencia
  sostenida, una red que transmite a menudo), no para capturar un evento unico y rapido con seguridad.
  Si --duracion pide 5 s, el programa tarda unos 30-40 s reales en terminar (no 5 s).

Uso:
  python3 espectrograma_pluto.py --canal 9 --duracion 5 --ancho 20e6
  python3 espectrograma_pluto.py --canal 9 --duracion 5 --ventana 4096 --salida mi_espectro.png

Salida: <salida>.png (imagen) y <salida>.npz (matriz dB en float32 + ejes freq/tiempo, para reanalizar
luego). Por defecto solo se guardan 8 columnas de tiempo por bloque leido (--filas-por-bloque), no una
por cada ventana de FFT: con todas las ventanas, 5 s a 20 MHz pesarian ~800 MB; asi pesan unos MB.
No guarda las muestras IQ crudas por defecto (--duracion larga a 20 MHz pesaria cientos de MB o mas):
usar --guardar-iq para eso, solo con --duracion corta.
"""
import argparse, sys, time, datetime
import numpy as np


def f_centro(canal):
    if canal == 14:
        return 2484e6
    if 1 <= canal <= 13:
        return (2407 + 5 * canal) * 1e6
    if 32 <= canal <= 177:
        return (5000 + 5 * canal) * 1e6
    raise SystemExit(f"Canal no valido: {canal}")


def espectro_bloque(x, n_ventana, filas, escala=2 ** 14):
    """Divide el bloque x en ventanas de n_ventana muestras (sin solape) con Hann, calcula su
    potencia LINEAL y la agrupa en 'filas' columnas (promediando varias ventanas seguidas), para no
    guardar una fila por cada ventana de FFT (a 20 MHz/2048 puntos serian ~10 us/fila: un bloque de
    50 ms daria 512 filas, y un espectrograma de varios segundos pesaria cientos de MB). Devuelve
    potencia lineal, no dB (se pasa a dB una sola vez al final, sobre la matriz ya promediada)."""
    n = (len(x) // n_ventana) * n_ventana
    if n == 0:
        return np.zeros((n_ventana, 0))
    x = x[:n].reshape(-1, n_ventana)
    w = np.hanning(n_ventana)
    X = np.fft.fftshift(np.fft.fft(x * w, axis=1), axes=1)
    p = (np.abs(X) ** 2) / (escala ** 2 * np.sum(w ** 2))  # (num_ventanas, n_ventana), potencia lineal
    num = p.shape[0]
    filas = max(1, min(filas, num))
    grupo = num // filas
    p = p[:grupo * filas].reshape(filas, grupo, n_ventana).mean(axis=1)
    return p.T  # (n_ventana, filas)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--canal", type=int, required=True)
    ap.add_argument("--duracion", type=float, default=5, help="segundos totales a capturar")
    ap.add_argument("--ancho", type=float, default=20e6, help="ancho de banda / tasa de muestreo, Hz")
    ap.add_argument("--muestras", type=int, default=1 << 20, help="muestras por bloque leido del Pluto")
    ap.add_argument("--ventana", type=int, default=2048, help="tamano de la FFT (resolucion en frecuencia)")
    ap.add_argument("--filas-por-bloque", type=int, default=8, dest="filas_por_bloque",
                     help="columnas de tiempo que se guardan por cada bloque leido (se promedian las "
                          "ventanas de FFT que sobren); por defecto 8. Subirlo da mas detalle temporal "
                          "pero un fichero mas grande (lineal con este valor)")
    ap.add_argument("--ganancia", type=float, default=40, help="ganancia RX manual, 0-73 dB")
    ap.add_argument("--salida", default=None, help="nombre base (sin extension); por defecto, con fecha/hora")
    ap.add_argument("--guardar-iq", action="store_true", help="tambien guarda las muestras IQ crudas (.npy)")
    ap.add_argument("--uri", default="ip:192.168.2.1")
    a = ap.parse_args()

    base = a.salida or f"espectro_c{a.canal}_{datetime.datetime.now():%Y%m%d_%H%M%S}"

    import adi
    sdr = adi.Pluto(a.uri)
    sdr.sample_rate = int(a.ancho)
    sdr.rx_rf_bandwidth = int(a.ancho)
    sdr.rx_lo = int(f_centro(a.canal))
    sdr.rx_enabled_channels = [0]
    sdr.gain_control_mode_chan0 = "manual"
    sdr.rx_hardwaregain_chan0 = a.ganancia
    sdr.rx_buffer_size = a.muestras

    n_bloques = max(1, round(a.duracion * a.ancho / a.muestras))
    print(f"Canal {a.canal} ({f_centro(a.canal)/1e6:.0f} MHz), {a.ancho/1e6:.0f} MHz, "
          f"ganancia {a.ganancia:g} dB, ventana {a.ventana} muestras ({a.ventana/a.ancho*1e6:.1f} us/fila), "
          f"{n_bloques} bloques de {a.muestras} muestras (~{a.muestras/a.ancho*1e3:.1f} ms cada uno)",
          file=sys.stderr)

    cols = []
    iq_chunks = [] if a.guardar_iq else None
    t0 = time.time()
    for i in range(n_bloques):
        x = sdr.rx()
        cols.append(espectro_bloque(x, a.ventana, a.filas_por_bloque))
        if iq_chunks is not None:
            iq_chunks.append(x)
        print(f"  bloque {i+1}/{n_bloques}  t={time.time()-t0:5.2f} s", file=sys.stderr, end="\r")
    print(file=sys.stderr)
    sdr.rx_destroy_buffer()

    P = np.concatenate([c for c in cols if c.shape[1] > 0], axis=1)  # potencia lineal
    M = (10 * np.log10(np.maximum(P, 1e-12))).astype(np.float32)    # a dB una sola vez, ya pequeña
    freqs_mhz = (np.fft.fftshift(np.fft.fftfreq(a.ventana, 1 / a.ancho)) + f_centro(a.canal)) / 1e6
    dt_fila = (a.muestras / a.ancho) / a.filas_por_bloque
    tiempos = np.arange(M.shape[1]) * dt_fila
    np.savez_compressed(f"{base}.npz", dB=M, freqs_mhz=freqs_mhz.astype(np.float32), tiempos_s=tiempos,
                         canal=a.canal, ancho_hz=a.ancho, ganancia_db=a.ganancia)
    print(f"Guardado {base}.npz ({M.shape[0]} bins x {M.shape[1]} columnas, {M.nbytes/1e6:.1f} MB sin comprimir, "
          f"{tiempos[-1]:.2f} s cubiertos de {a.duracion:g} s pedidos; "
          f"tiempo real empleado: {time.time()-t0:.1f} s, por el ancho de banda del enlace del Pluto)",
          file=sys.stderr)

    if iq_chunks is not None:
        iq = np.concatenate(iq_chunks)
        np.save(f"{base}_iq.npy", iq)
        print(f"Guardado {base}_iq.npy ({iq.nbytes/1e6:.0f} MB)", file=sys.stderr)

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(10, 6))
        im = ax.pcolormesh(tiempos, freqs_mhz, M, shading="nearest", cmap="viridis")
        ax.set_xlabel("tiempo (s)"); ax.set_ylabel("frecuencia (MHz)")
        ax.set_title(f"Canal {a.canal} ({f_centro(a.canal)/1e6:.1f} MHz centro, {a.ancho/1e6:.0f} MHz de ancho), "
                     f"ganancia {a.ganancia:g} dB")
        fig.colorbar(im, ax=ax, label="dB (relativo, no calibrado)")
        fig.tight_layout(); fig.savefig(f"{base}.png", dpi=130)
        print(f"Guardado {base}.png", file=sys.stderr)
    except ImportError:
        print("matplotlib no disponible: solo se ha guardado el .npz (sin PNG)", file=sys.stderr)


if __name__ == "__main__":
    main()
