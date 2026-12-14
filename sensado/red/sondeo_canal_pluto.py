#!/usr/bin/env python3
"""
Sondeo de potencia del canal 2,4 GHz desde el propio AP (SEC1), con el SEGUNDO ADALM-Pluto, el "de
graficar" (en RX), NUNCA el que interfiere (en TX): hace falta uno dedicado a esto, no el mismo que
emite. Un RTL-SDR normal NO sirve (el R820T/R820T2 sintoniza hasta ~1,7 GHz, no llega a 2,4 GHz).

Dos Pluto, dos sitios: este va enchufado por USB a SEC1 (no al PC). Al ser cada uno un enlace USB
RNDIS propio, los DOS pueden usar la misma IP por defecto (192.168.2.1) sin conflicto, porque nunca
estan en el mismo host: el interferente sigue en el PC, este en SEC1. No hace falta reconfigurar nada.

En SEC1 (Linux), instalar con 'sudo apt install libiio-utils' (o compilar libiio) y
'pip3 install pyadi-iio numpy' — sin el lio de las DLL de Windows que hizo falta en el PC.

Por que hace falta esto y no 'iw survey dump' (ver HANDOFF.md R5 y diag 22c):
  El busy time de los dongles WiFi (mt76x0u, rtw88, Tenda) solo cuenta TRAMAS WiFi detectadas; una
  interferencia que no es WiFi puede no activarlo, o incluso bajarlo (al tapar redes vecinas). Esto
  mide la potencia real de las muestras IQ, sea cual sea su origen: WiFi, el Pluto interferente, o
  cualquier otra cosa. A cambio, sin calibrar da dB RELATIVOS (dBFS), no dBm absolutos.

Uso:
  python3 sondeo_canal_pluto.py --canal 4                       # un canal, en bucle
  python3 sondeo_canal_pluto.py --canales 1,6,11 --duracion 3   # barre candidatos (como elige_canal.sh)
  python3 sondeo_canal_pluto.py --canal 4 --salida csv >> sondeo.csv

Ganancia RX MANUAL fija (no AGC): para que las medidas sean comparables entre canales y en el tiempo.
Con AGC el propio chip cambia de ganancia sin avisar y falsea la comparacion.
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


def dbfs(x, escala=2 ** 14):
    """Potencia media de las muestras IQ en dBFS (0 dB = plena escala del ADC). No es dBm sin calibrar."""
    p = np.mean(np.abs(x.astype(np.complex128)) ** 2)
    return 10 * np.log10(max(p, 1e-12) / escala ** 2)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--canal", type=int, help="un solo canal, en bucle hasta Ctrl+C")
    g.add_argument("--canales", help="candidatos separados por comas, se barren en orden sin parar")
    ap.add_argument("--duracion", type=float, default=2, help="segundos por canal en cada vuelta")
    ap.add_argument("--intervalo", type=float, default=0.2, help="segundos entre medidas dentro de un canal")
    ap.add_argument("--ancho", type=float, default=20e6, help="ancho de banda / tasa de muestreo, Hz")
    ap.add_argument("--ganancia", type=float, default=40, help="ganancia RX manual, 0-73 dB")
    ap.add_argument("--muestras", type=int, default=1 << 15, help="muestras por medida")
    ap.add_argument("--salida", choices=["texto", "csv"], default="texto")
    ap.add_argument("--uri", default="ip:192.168.2.1", help="direccion del Pluto EN RX (el de graficar)")
    a = ap.parse_args()

    import adi  # en Linux no hace falta preparar DLL: basta con pip3 install pyadi-iio
    sdr = adi.Pluto(a.uri)
    sdr.sample_rate = int(a.ancho)
    sdr.rx_rf_bandwidth = int(a.ancho)
    sdr.rx_enabled_channels = [0]
    sdr.gain_control_mode_chan0 = "manual"
    sdr.rx_hardwaregain_chan0 = a.ganancia

    canales = [a.canal] if a.canal else [int(c) for c in a.canales.split(",")]
    if a.salida == "csv":
        print("hora,canal,dBFS")
    else:
        print(f"Sondeo con ganancia manual {a.ganancia} dB, {a.ancho/1e6:.0f} MHz, "
              f"{a.intervalo:g} s/medida, {a.duracion:g} s/canal. Ctrl+C para parar.", file=sys.stderr)
    try:
        while True:
            for c in canales:
                sdr.rx_lo = int(f_centro(c))
                sdr.rx_destroy_buffer()
                fin = time.time() + a.duracion
                while time.time() < fin:
                    t0 = time.time()
                    sdr.rx_buffer_size = a.muestras
                    p = dbfs(sdr.rx())
                    hora = datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]
                    if a.salida == "csv":
                        print(f"{hora},{c},{p:.2f}")
                    else:
                        print(f"{hora}  canal {c:3d}  {p:6.1f} dBFS")
                    sys.stdout.flush()
                    time.sleep(max(0, a.intervalo - (time.time() - t0)))
    except KeyboardInterrupt:
        pass
    finally:
        sdr.rx_destroy_buffer()


if __name__ == "__main__":
    main()
