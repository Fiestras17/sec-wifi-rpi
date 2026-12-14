#!/usr/bin/env python3
"""
Vigilante del canal del AP (R5, #6): mientras `ap_up.sh` sigue sirviendo trafico en `wtenda`, este
script usa el segundo Pluto (en RX, por USB, en el MISMO nodo que el AP) para medir la potencia del
canal en el que esta el AP ahora mismo. Si se queda por encima de --umbral durante --consecutivas
medidas seguidas, salta a otro canal (de --candidatos, en orden) relanzando ap_up.sh.

Por que con el Pluto y no con 'iw survey dump': ya confirmado (HANDOFF.md R5, diag 22c y la prueba del
15/12 con el debugfs de mt76) que ningun dongle WiFi disponible da una medida de energia real; el
busy time solo cuenta tramas WiFi y puede incluso bajar con una interferencia que no lo es.

IMPORTANTE — umbral, falsos positivos:
  El propio trafico de la red (el que el AP sirve) ya sube la potencia del canal: en una prueba con
  solo un portatil hablando por esa red, se vieron picos entre -65 y -24 dBFS SIN ninguna
  interferencia (ver HANDOFF.md). Un umbral mal puesto salta con trafico normal. Dos salvaguardas:
    - --consecutivas exige que se mantenga alto varias medidas seguidas (ver --intervalo), no un pico
      suelto; una rafaga de datos dura menos que varias medidas separadas por --intervalo.
    - --enfriamiento evita reintentar un salto justo despues de otro, mientras el canal nuevo se
      asienta.
  El umbral en si hay que calibrarlo a ojo con --dry-run antes de dejarlo saltando solo: anota la
  potencia que ves en uso normal en vuestra red y pon el umbral claramente por encima de eso.

Convivencia con el AP: este script no toca wtenda para nada (ni lo apaga, ni escanea con el): solo
lee su canal (`iw dev wtenda info`) y usa el Pluto, que es un dispositivo USB totalmente aparte. El
unico punto de contacto es, al saltar, llamar a ap_up.sh (que si reinicia el AP, como siempre).

Uso:
  sudo python3 vigilante_canal.py --umbral -20 --dry-run                   # solo observar y calibrar
  sudo python3 vigilante_canal.py --umbral -20 --candidatos 1,6,11         # saltando de verdad
"""
import argparse, subprocess, sys, time, datetime, os
import numpy as np

DF = 312.5e3


def f_centro(canal):
    if canal == 14:
        return 2484e6
    if 1 <= canal <= 13:
        return (2407 + 5 * canal) * 1e6
    if 32 <= canal <= 177:
        return (5000 + 5 * canal) * 1e6
    raise SystemExit(f"Canal no valido: {canal}")


def dbfs(x, escala=2 ** 14):
    p = np.mean(np.abs(x.astype(np.complex128)) ** 2)
    return 10 * np.log10(max(p, 1e-12) / escala ** 2)


def canal_actual(interfaz):
    out = subprocess.run(["iw", "dev", interfaz, "info"], capture_output=True, text=True).stdout
    for linea in out.splitlines():
        if "channel" in linea:
            return int(linea.split()[1])
    raise RuntimeError(f"No se pudo leer el canal de {interfaz} (¿esta como AP?)")


def saltar(ap_up_sh, canal):
    marca(f"saltando a canal {canal} ({ap_up_sh} {canal})")
    r = subprocess.run(["sudo", "bash", ap_up_sh, str(canal)], capture_output=True, text=True)
    marca(f"ap_up.sh devolvio {r.returncode}" + ("" if r.returncode == 0 else f": {r.stderr[-300:]}"))
    return r.returncode == 0


def marca(msg):
    print(f"{datetime.datetime.now():%H:%M:%S.%f}"[:-3] + f"  {msg}", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--interfaz", default="wtenda")
    ap.add_argument("--ap-up-sh", default=os.path.join(os.path.dirname(os.path.realpath(__file__)), "ap_up.sh"),
                     help="ruta a ap_up.sh; por defecto, junto a este script (ojo con sudo: '~' se expande a /root)")
    ap.add_argument("--umbral", type=float, required=True, help="dBFS por encima del cual se cuenta como interferencia")
    ap.add_argument("--consecutivas", type=int, default=5, help="medidas seguidas por encima del umbral para saltar")
    ap.add_argument("--intervalo", type=float, default=1.0, help="segundos entre medidas")
    ap.add_argument("--enfriamiento", type=float, default=15, help="segundos sin evaluar tras un salto")
    ap.add_argument("--candidatos", default="1,6,11", help="canales a los que saltar, en orden (round-robin)")
    ap.add_argument("--muestras", type=int, default=1 << 14, help="muestras por medida (mas rapido que el espectrograma)")
    ap.add_argument("--ancho", type=float, default=20e6)
    ap.add_argument("--ganancia", type=float, default=40)
    ap.add_argument("--uri", default="ip:192.168.2.1")
    ap.add_argument("--dry-run", action="store_true", help="no llama a ap_up.sh, solo avisa de que saltaria")
    a = ap.parse_args()

    candidatos = [int(c) for c in a.candidatos.split(",")]

    import adi
    sdr = adi.Pluto(a.uri)
    sdr.sample_rate = int(a.ancho)
    sdr.rx_rf_bandwidth = int(a.ancho)
    sdr.rx_enabled_channels = [0]
    sdr.gain_control_mode_chan0 = "manual"
    sdr.rx_hardwaregain_chan0 = a.ganancia
    sdr.rx_buffer_size = a.muestras

    canal = canal_actual(a.interfaz)
    sdr.rx_lo = int(f_centro(canal))
    marca(f"vigilando {a.interfaz}, canal {canal} ({f_centro(canal)/1e6:.0f} MHz), "
          f"umbral {a.umbral:g} dBFS x {a.consecutivas} medidas seguidas cada {a.intervalo:g} s"
          + (" [DRY-RUN: no va a saltar de verdad]" if a.dry_run else ""))

    seguidas = 0
    hist = []
    idx_candidato = -1
    try:
        while True:
            t0 = time.time()
            p = dbfs(sdr.rx())
            hist.append(p); hist = hist[-60:]
            por_encima = p > a.umbral
            seguidas = seguidas + 1 if por_encima else 0
            marca(f"canal {canal:3d}  {p:6.1f} dBFS  (media ult.60: {np.mean(hist):6.1f})  "
                  f"seguidas={seguidas}/{a.consecutivas}" + ("  <-- ALTO" if por_encima else ""))
            if seguidas >= a.consecutivas:
                marca(f"UMBRAL SUPERADO {a.consecutivas} veces seguidas: posible interferencia en canal {canal}")
                idx_candidato = (idx_candidato + 1) % len(candidatos)
                nuevo = candidatos[idx_candidato]
                if nuevo == canal and len(candidatos) > 1:
                    idx_candidato = (idx_candidato + 1) % len(candidatos); nuevo = candidatos[idx_candidato]
                if a.dry_run:
                    marca(f"[DRY-RUN] saltaria a canal {nuevo} (no se ejecuta ap_up.sh)")
                else:
                    if saltar(a.ap_up_sh, nuevo):
                        canal = nuevo
                        sdr.rx_lo = int(f_centro(canal))
                seguidas = 0
                marca(f"enfriamiento de {a.enfriamiento:g} s antes de volver a evaluar")
                time.sleep(a.enfriamiento)
            else:
                time.sleep(max(0, a.intervalo - (time.time() - t0)))
    except KeyboardInterrupt:
        marca("parado por el usuario")
    finally:
        sdr.rx_destroy_buffer()


if __name__ == "__main__":
    main()
