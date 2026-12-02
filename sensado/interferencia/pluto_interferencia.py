#!/usr/bin/env python3
"""
Interferencias con el ADALM-Pluto sobre un canal WiFi (R2 #11, R5 #6, R6 #15): tono, barrido (chirp) o
ruido de banda ancha, con el mismo horario que captura.sh. Se ejecuta en el PC.

Tipos (--tipo):
  tono      tono continuo en la subportadora k (f = centro + k*312,5 kHz). Usa el DDS (sin buffer).
  multitono varios tonos simultaneos en las subportadoras --ks (por defecto, los 4 pilotos de 20 MHz:
            -21,-7,7,21). Probado el 02/12 (ver HANDOFF §8, R5): con fases aleatorias para no disparar
            el pico, cada tono queda a -8,4 dB de un tono unico (4 tonos) por la normalizacion de pico;
            esa dilucion de potencia resulto INSUFICIENTE para cortar un enlace WiFi real (0 % de
            perdidas en la prueba). Se deja por si sirve de referencia, pero para cortar de verdad usar
            un --tipo tono unico a ganancia alta sobre un piloto, no este modo.
  barrido   chirp lineal que recorre [f0, f1] (MHz respecto al centro) en --periodo ms y se repite.
  ruido     ruido gaussiano complejo filtrado a una banda de --ancho MHz centrada en --desplaz MHz. Para
            cortar un enlace hace falta que la banda alcance algun piloto (k=+-7, +-21): un --ancho
            estrecho centrado en DC no corta nada aunque la ganancia sea maxima (ver HANDOFF §8).
  (multitono, barrido y ruido se generan como buffer ciclico a --tasa muestras/s)

Hallazgo del 02/12 (detalle en HANDOFF.md §8, R5 #6): un --tipo tono a ganancia 0 (maxima) sobre
cualquier piloto (k=+-7 o +-21) corta un enlace WiFi real por completo mientras dura, pero SOLO si el
enlace tiene poco margen (RSSI bajo, en torno a -54 dBm o menos en las pruebas); con el enlace muy
fuerte (-33 dBm) ninguna interferencia de este script llego a cortar el ping, solo a degradar la CSI.

Uso:
  python pluto_interferencia.py --tipo tono      --canal 4 --k 10 --ganancia -20 --inicio 10:30:00 --off 20 --on 20
  python pluto_interferencia.py --tipo multitono --canal 4 --ks -21,-7,7,21 --ganancia 0 --inicio ya --on 20
  python pluto_interferencia.py --tipo barrido   --canal 4 --f0 -8 --f1 8 --periodo 10 --ganancia -20 --inicio ya --on 20
  python pluto_interferencia.py --tipo ruido     --canal 4 --ancho 4 --desplaz 3 --ganancia -20 --inicio ya --on 20

Siempre apaga la emision al salir (DDS desactivado, buffer destruido, ganancia -89 dB).
Imprime con hora (epoch) cada encendido y apagado para localizarlo en el espectrograma.
"""
import argparse, os, sys, time, datetime
import numpy as np

DF = 312.5e3


def preparar_libiio():
    """En Windows usa las DLL de libiio en <venv>\\libiio (o en LIBIIO_DIR) sin instalarlas en el sistema."""
    if os.name != "nt":
        return
    for d in (os.environ.get("LIBIIO_DIR"), os.path.join(sys.prefix, "libiio")):
        if d and os.path.isfile(os.path.join(d, "libiio.dll")):
            os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
            os.add_dll_directory(d)
            return


def f_centro(canal):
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


def senal(a):
    """Buffer complejo (escala +-2^14). Barrido: envolvente constante 0,9 (como el tono del DDS).
    Multitono: suma de --ks tonos iguales, normalizada para no recortar (ver mas abajo).
    Ruido: valor eficaz 0,3 del fondo de escala (pico <= 0,95, sin recorte); ~10 dB menos de potencia total."""
    fs = a.tasa
    if a.tipo == "barrido":
        n = int(round(fs * a.periodo * 1e-3))
        t = np.arange(n) / fs
        f0, f1 = a.f0 * 1e6, a.f1 * 1e6
        fase = 2 * np.pi * (f0 * t + 0.5 * (f1 - f0) / (n / fs) * t ** 2)
        x = 0.9 * np.exp(1j * fase)
    elif a.tipo == "multitono":
        # Buffer de un numero entero de periodos de la rejilla de 312,5 kHz (como un simbolo OFDM:
        # 64 muestras a 20 MS/s), para que cada tono quede exactamente en su subportadora sin fuga.
        spc = fs / DF  # muestras por ciclo de la rejilla (64 a 20 MS/s)
        n = int(round(spc)) * 40; t = np.arange(n) / fs
        ks = [float(k) for k in a.ks.split(",")]
        # Fases aleatorias fijas (semilla 1, como en "ruido"): con todas a fase 0 el pico seria N
        # veces el de un tono solo y la normalizacion por pico penalizaria cada tono en N; con fases
        # repartidas el pico no crece tanto y cada subportadora se queda cerca de su propia potencia.
        rng = np.random.default_rng(1)
        fases = rng.uniform(0, 2 * np.pi, len(ks))
        x = sum(np.exp(1j * (2 * np.pi * k * DF * t + f)) for k, f in zip(ks, fases))
        x *= 0.95 / np.max(np.abs(x))
    else:  # ruido: blanco complejo, filtrado en frecuencia (FFT) a [desplaz +- ancho/2]
        n = 2 ** 16
        rng = np.random.default_rng(1)
        X = (rng.standard_normal(n) + 1j * rng.standard_normal(n))
        f = np.fft.fftfreq(n, 1 / fs)
        X = np.fft.fft(X) * (np.abs(f - a.desplaz * 1e6) <= a.ancho * 1e6 / 2)
        x = np.fft.ifft(X)
        x *= 0.3 / np.sqrt(np.mean(np.abs(x) ** 2))      # valor eficaz 0,3
        x /= max(1.0, np.max(np.abs(x)) / 0.95)           # sin recortar picos
    return (x * 2 ** 14).astype(np.complex64)


def apagar(sdr):
    for paso in (lambda: sdr.disable_dds(), lambda: sdr.tx_destroy_buffer()):
        try:
            paso()
        except Exception:
            pass
    sdr.tx_hardwaregain_chan0 = -89


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tipo", choices=["tono", "multitono", "barrido", "ruido"], default="tono")
    ap.add_argument("--canal", type=int, default=4)
    ap.add_argument("--k", type=float, default=10, help="tono: subportadora")
    ap.add_argument("--ks", default="-21,-7,7,21", help="multitono: subportadoras, separadas por comas")
    ap.add_argument("--f0", type=float, default=-8, help="barrido: frecuencia inicial (MHz desde el centro)")
    ap.add_argument("--f1", type=float, default=8, help="barrido: frecuencia final (MHz desde el centro)")
    ap.add_argument("--periodo", type=float, default=10, help="barrido: duracion de un barrido (ms)")
    ap.add_argument("--ancho", type=float, default=4, help="ruido: ancho de banda (MHz)")
    ap.add_argument("--desplaz", type=float, default=0, help="ruido: centro de la banda respecto al del canal (MHz)")
    ap.add_argument("--ganancia", type=float, default=-30, help="ganancia de TX, -89..0 dB")
    ap.add_argument("--tasa", type=float, default=20e6, help="muestras/s (barrido y ruido)")
    ap.add_argument("--inicio", default="ya")
    ap.add_argument("--off", type=float, default=0)
    ap.add_argument("--on", type=float, default=0)
    ap.add_argument("--uri", default="ip:192.168.2.1")
    a = ap.parse_args()
    if not -89 <= a.ganancia <= 0:
        raise SystemExit("--ganancia debe estar entre -89 y 0 dB")

    preparar_libiio()
    import adi
    fc = f_centro(a.canal)
    t0 = hora_inicio(a.inicio)
    sdr = adi.Pluto(a.uri)
    apagar(sdr)
    sdr.sample_rate = int(a.tasa)   # 20 MS/s: el DDS admite tonos hasta casi +-10 MHz (k hasta +-28)
    sdr.tx_rf_bandwidth = int(min(sdr.sample_rate, 20e6))
    sdr.tx_lo = int(fc)
    if a.tipo == "tono":
        desc = f"tono en k={a.k:g} ({(fc + a.k * DF) / 1e6:.4f} MHz)"
        x = None
    elif a.tipo == "multitono":
        desc = f"multitono en k={a.ks}"
        x = senal(a)
    elif a.tipo == "barrido":
        desc = f"barrido {a.f0:+g}..{a.f1:+g} MHz (k {a.f0*1e6/DF:+.0f}..{a.f1*1e6/DF:+.0f}) cada {a.periodo:g} ms"
        x = senal(a)
    else:
        desc = (f"ruido de {a.ancho:g} MHz centrado en {a.desplaz:+g} MHz "
                f"(k {(a.desplaz-a.ancho/2)*1e6/DF:+.0f}..{(a.desplaz+a.ancho/2)*1e6/DF:+.0f})")
        x = senal(a)
    print(f"Canal {a.canal} ({fc/1e6:.0f} MHz): {desc} | ganancia {a.ganancia:g} dB")
    try:
        if t0:
            marca(f"esperando hasta {datetime.datetime.fromtimestamp(t0):%H:%M:%S}")
            while time.time() < t0:
                time.sleep(0.01)
        if a.off:
            marca(f"inicio, {a.off:g} s sin interferencia")
            time.sleep(a.off)
        sdr.tx_hardwaregain_chan0 = a.ganancia
        if x is None:
            sdr.dds_single_tone(a.k * DF, 0.9)
        else:
            sdr.tx_cyclic_buffer = True
            sdr.tx(x)
        marca(f"INTERFERENCIA ENCENDIDA ({a.tipo})")
        if a.on:
            time.sleep(a.on)
        else:
            input("Emitiendo. Enter para parar...")
    except KeyboardInterrupt:
        pass
    finally:
        apagar(sdr)
        marca("interferencia apagada (ganancia -89 dB)")


if __name__ == "__main__":
    main()
