#!/usr/bin/env python3
"""
Tono continuo (CW) con el ADALM-Pluto sobre un canal WiFi, para ver su efecto en la CSI (R2, #11).

El tono se coloca sobre una subportadora concreta del canal: f_tono = f_centro + k * 312,5 kHz.
Se genera con el DDS del Pluto (no hace falta enviar muestras), con el LO en el centro del canal.

Uso (desde el PC, con el venv que tiene pyadi-iio y libiio):
  python pluto_tono.py --canal 4 --k 10 --ganancia -60                 # tono ya, hasta Enter
  python pluto_tono.py --canal 4 --k 10 --ganancia -60 --inicio 18:30:00 --off 20 --on 20
        # a las 18:30:00 espera 20 s sin tono, emite 20 s y se apaga (cuadra con captura.sh ... 60 18:30:00)
  python pluto_tono.py --info                                          # solo muestra el estado del Pluto

Parametros:
  --canal N      canal WiFi (1-14 a 2,4 GHz; 36-165 a 5 GHz, este necesita el Pluto en modo AD9364)
  --k K          subportadora objetivo (a 20 MHz: -28..27; evitar 0 = DC y los pilotos +-7, +-21)
  --ganancia G   ganancia de TX en dB, de -89 (minimo) a 0 (maximo). Empezar bajo (-60) e ir subiendo
  --inicio       ya | HH:MM[:SS] | epoch (mismo formato que captura.sh)
  --off S / --on S   segundos sin tono antes de encender y segundos con tono (0 = hasta Enter)
  --uri          ip:192.168.2.1 (por defecto, USB) o usb:x.y.z

Al salir (Enter, fin del tiempo, Ctrl+C o error) el DDS se apaga y la ganancia queda al minimo.
Cada encendido y apagado se imprime con su hora (epoch) para localizarlo en el espectrograma.
"""
import argparse, os, sys, time, datetime

DF = 312.5e3  # separacion de subportadoras a 20 MHz (Hz)


def preparar_libiio():
    """En Windows, permite usar libiio.dll sin instalarla en el sistema: se busca en <venv>\\libiio
    (o en la carpeta de la variable LIBIIO_DIR). Ahi van las DLL de Windows.zip de libiio v0.26
    (carpeta Windows-VS-2022-x64), compatible con pylibiio==0.25."""
    if os.name != "nt":
        return
    for d in (os.environ.get("LIBIIO_DIR"), os.path.join(sys.prefix, "libiio")):
        if d and os.path.isfile(os.path.join(d, "libiio.dll")):
            os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
            os.add_dll_directory(d)
            return


def f_centro(canal):
    """Frecuencia central del canal WiFi en Hz."""
    if canal == 14:
        return 2484e6
    if 1 <= canal <= 13:
        return (2407 + 5 * canal) * 1e6
    if 32 <= canal <= 177:
        return (5000 + 5 * canal) * 1e6
    raise SystemExit(f"Canal no valido: {canal}")


def hora_inicio(txt):
    if txt in ("ya", "0"):
        return 0.0
    if ":" in txt:
        h = datetime.datetime.strptime(txt, "%H:%M:%S" if txt.count(":") == 2 else "%H:%M").time()
        t = datetime.datetime.combine(datetime.date.today(), h).timestamp()
        if t < time.time():
            raise SystemExit(f"La hora de inicio {txt} ya ha pasado")
        return t
    return float(txt)


def marca(msg):
    print(f"{time.time():.3f} {datetime.datetime.now():%H:%M:%S.%f}"[:-3] + f"  {msg}", flush=True)


def apagar(sdr):
    try:
        sdr.disable_dds()
    finally:
        sdr.tx_hardwaregain_chan0 = -89


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--canal", type=int, default=4)
    ap.add_argument("--k", type=float, default=10)
    ap.add_argument("--ganancia", type=float, default=-60)
    ap.add_argument("--inicio", default="ya")
    ap.add_argument("--off", type=float, default=0)
    ap.add_argument("--on", type=float, default=0)
    ap.add_argument("--tasa", type=float, default=10e6, help="tasa de muestreo (Hz); el tono debe ser < tasa/2")
    ap.add_argument("--uri", default="ip:192.168.2.1")
    ap.add_argument("--info", action="store_true", help="solo mostrar el estado del Pluto")
    a = ap.parse_args()

    preparar_libiio()
    import adi  # pyadi-iio (necesita libiio: en Windows, sus DLL en <venv>\libiio)

    fc = f_centro(a.canal)
    fbb = a.k * DF                      # desplazamiento del tono respecto al LO
    if not -89 <= a.ganancia <= 0:
        raise SystemExit("--ganancia debe estar entre -89 y 0 dB")
    if abs(fbb) >= a.tasa / 2:
        raise SystemExit(f"Tono a {fbb/1e6:.4f} MHz del LO: sube --tasa por encima de {2*abs(fbb)/1e6:.2f} MHz")

    sdr = adi.Pluto(a.uri)
    if a.info:
        print(f"Pluto {a.uri}: TX LO {sdr.tx_lo/1e6:.3f} MHz, tasa {sdr.sample_rate/1e6:.3f} MS/s, "
              f"ganancia TX {sdr.tx_hardwaregain_chan0} dB")
        return

    t0 = hora_inicio(a.inicio)
    apagar(sdr)                          # partir siempre de silencio
    sdr.sample_rate = int(a.tasa)
    sdr.tx_rf_bandwidth = int(min(a.tasa, 20e6))
    sdr.tx_lo = int(fc)
    print(f"Canal {a.canal}: centro {fc/1e6:.4f} MHz | tono en k={a.k:g} -> {(fc+fbb)/1e6:.4f} MHz "
          f"({fbb/1e6:+.4f} MHz) | ganancia {a.ganancia:g} dB")
    if a.k == 0 or abs(a.k) in (7, 21):
        print("Aviso: k=0 es DC (se descarta) y +-7/+-21 son pilotos", file=sys.stderr)

    try:
        if t0:
            marca(f"esperando hasta {datetime.datetime.fromtimestamp(t0):%H:%M:%S}")
            while time.time() < t0:
                time.sleep(0.01)
        if a.off:
            marca(f"inicio, {a.off:g} s sin tono")
            time.sleep(a.off)
        sdr.tx_hardwaregain_chan0 = a.ganancia
        sdr.dds_single_tone(fbb, 0.9)    # escala 0,9 del DDS (fondo de escala 1)
        marca("TONO ENCENDIDO")
        if a.on:
            time.sleep(a.on)
        else:
            input("Tono emitiendo. Pulsa Enter para apagarlo...")
    except KeyboardInterrupt:
        pass
    finally:
        apagar(sdr)
        marca("tono apagado (DDS desactivado, ganancia -89 dB)")


if __name__ == "__main__":
    main()
