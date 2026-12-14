#!/usr/bin/env python3
"""
Vigilante del canal del AP (R5, #6): mientras `ap_up.sh` sigue sirviendo trafico en `wtenda`, este
script usa el segundo Pluto (en RX, por USB, en el MISMO nodo que el AP) para medir la potencia del
canal en el que esta el AP ahora mismo. Si la media de las ultimas medidas se queda por encima de
--umbral durante --consecutivas rondas seguidas, cambia de canal (criterio elegible, --estrategia)
relanzando ap_up.sh.

Dos formas de desplegarlo (R5, #6 — probado el 15/12 solo en primer plano; las dos formas de abajo
son el mismo bucle, solo cambia quien lo mantiene vivo):
  - EN SEGUNDO PLANO, continuo (vigila sin parar, igual que csi/seguir_canal.sh):
      sudo nohup python3 vigilante_canal.py --umbral -20 --candidatos 1,6,11 \
        > ~/sensado/vigilante_canal.log 2>&1 &
    Parar con: sudo pkill -f vigilante_canal.py
  - PERIODICO (p. ej. desde cron, cada N minutos), con --una-vez: toma un puñado de medidas seguidas,
    decide, y SALE (no se queda corriendo, no mantiene el Pluto abierto entre llamadas):
      */2 * * * * root python3 /home/proyecto/sensado/red/vigilante_canal.py --una-vez --umbral -20 \
        --candidatos 1,6,11 >> /home/proyecto/sensado/vigilante_canal.log 2>&1
    Con --una-vez, la media se calcula solo con las medidas tomadas en esa llamada (--ventana-promedio
    de ellas); no hay memoria entre llamadas. Reacciona mas tarde que el modo continuo (hasta un
    periodo del cron de retraso), pero no mantiene el Pluto reservado todo el rato.

Por que con el Pluto y no con 'iw survey dump': ya confirmado (HANDOFF.md R5, diag 22c y la prueba del
15/12 con el debugfs de mt76) que ningun dongle WiFi disponible da una medida de energia real; el
busy time solo cuenta tramas WiFi y puede incluso bajar con una interferencia que no lo es.

IMPORTANTE — unidades, NO son dBm: dbfs() da dB relativos a la plena escala del ADC (dBFS), con la
ganancia RX manual fija por --ganancia. No hay ninguna calibracion frente a una referencia conocida,
asi que un umbral de "-10" aqui NO es -10 dBm reales, aunque se parezca a lo que pediriais en dBm.
Si os interesa, --offset-dbm permite sumar una constante de calibracion (medida vosotros una vez con
una fuente de potencia conocida) para que el numero que veais se acerque a dBm; por defecto es 0 y
todo sigue en dBFS puro.

IMPORTANTE — umbral y la MEDIA, falsos positivos:
  El propio trafico de la red (el que el AP sirve) ya sube la potencia del canal: en una prueba con
  solo un portatil hablando por esa red, se vieron picos SUELTOS entre -65 y -16 dBFS SIN ninguna
  interferencia (ver HANDOFF.md, picos de redes vecinas reales). Por eso la decision NO mira la
  medida instantanea, sino la MEDIA de las ultimas --ventana-promedio medidas, y exige que esa media
  se mantenga por encima del umbral --consecutivas rondas seguidas: una rafaga corta mueve poco la
  media de varias medidas, una interferencia sostenida sí. --enfriamiento evita reintentar un salto
  justo despues de otro, mientras el canal nuevo se asienta. Aun asi, el umbral hay que calibrarlo a
  ojo con --dry-run en el sitio real antes de dejarlo saltando solo.

Como elegir el canal nuevo (--estrategia, para estudiar distintos criterios, no solo uno fijo):
  lista    (por defecto) recorre --candidatos en orden, round-robin. El mas simple, no usa el Pluto
           para decidir, solo para detectar.
  barrido  mide con el Pluto cada canal de --candidatos (una medida corta por canal) y se queda con
           el mas silencioso (sin contar el canal actual). Mas lento (una medida mas por candidato,
           del orden de --muestras-barrido/--ancho segundos cada uno) pero no salta a otro canal que
           tambien este mal.
  Pendiente de estudiar (no implementado): combinar con la ocupacion de iw survey (elige_canal.sh,
  PR #26) para tener en cuenta tambien las redes WiFi vecinas, no solo la energia que ve el Pluto.

Convivencia con el AP (probado el 15/12 en SEC3, 24 s en paralelo sin fallos): este script no toca
wtenda para nada salvo leer su canal (`iw dev wtenda info`) y, al saltar, llamar a ap_up.sh (que si
reinicia el AP, como siempre). El Pluto es un dispositivo USB aparte. Si se deja muchas horas seguidas
junto con el AP transmitiendo, usar un hub USB alimentado aparte (ver los reinicios sin explicar de
SEC1 el 14/12, con el AP y un Pluto a la vez).

Uso:
  sudo python3 vigilante_canal.py --umbral -20 --dry-run                     # solo observar y calibrar
  sudo python3 vigilante_canal.py --umbral -20 --candidatos 1,6,11           # saltando de verdad, lista
  sudo python3 vigilante_canal.py --umbral -20 --estrategia barrido --candidatos 1,6,11
  sudo python3 vigilante_canal.py --una-vez --umbral -20 --candidatos 1,6,11 # una ronda y sale (cron)
"""
import argparse, subprocess, sys, time, datetime, os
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


def elegir_lista(candidatos, idx_actual, canal, **_):
    idx = (idx_actual + 1) % len(candidatos)
    nuevo = candidatos[idx]
    if nuevo == canal and len(candidatos) > 1:
        idx = (idx + 1) % len(candidatos); nuevo = candidatos[idx]
    return nuevo, idx


def elegir_barrido(candidatos, idx_actual, canal, sdr, muestras_barrido, asentamiento, offset):
    medidas = {}
    for c in candidatos:
        sdr.rx_lo = int(f_centro(c))
        time.sleep(asentamiento)
        sdr.rx_destroy_buffer(); sdr.rx_buffer_size = muestras_barrido
        medidas[c] = dbfs(sdr.rx()) + offset
    marca("barrido de candidatos: " + ", ".join(f"{c}:{v:.1f}" for c, v in medidas.items()))
    cands = {c: v for c, v in medidas.items() if c != canal} or medidas
    return min(cands, key=cands.get), idx_actual  # idx no se usa en esta estrategia


ESTRATEGIAS = {"lista": elegir_lista, "barrido": elegir_barrido}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--interfaz", default="wtenda")
    ap.add_argument("--ap-up-sh", default=os.path.join(os.path.dirname(os.path.realpath(__file__)), "ap_up.sh"),
                     help="ruta a ap_up.sh; por defecto, junto a este script (ojo con sudo: '~' se expande a /root)")
    ap.add_argument("--umbral", type=float, required=True,
                     help="dBFS (ver cabecera: NO dBm sin calibrar) por encima del cual se cuenta como interferencia")
    ap.add_argument("--ventana-promedio", type=int, default=5, dest="ventana_promedio",
                     help="num. de medidas que se promedian para decidir (suaviza picos sueltos)")
    ap.add_argument("--consecutivas", type=int, default=3, help="rondas seguidas con la media por encima del umbral para saltar")
    ap.add_argument("--intervalo", type=float, default=1.0, help="segundos entre medidas")
    ap.add_argument("--enfriamiento", type=float, default=15, help="segundos sin evaluar tras un salto")
    ap.add_argument("--candidatos", default="1,6,11", help="canales candidatos (ver --estrategia)")
    ap.add_argument("--estrategia", choices=ESTRATEGIAS, default="lista", help="como elegir el canal nuevo, ver cabecera")
    ap.add_argument("--muestras", type=int, default=1 << 14, help="muestras por medida normal")
    ap.add_argument("--muestras-barrido", type=int, default=1 << 13, dest="muestras_barrido",
                     help="muestras por candidato con --estrategia barrido (mas corta: solo para comparar)")
    ap.add_argument("--asentamiento", type=float, default=0.05, help="pausa tras retunear el LO, antes de medir (s)")
    ap.add_argument("--offset-dbm", type=float, default=0, dest="offset_dbm",
                     help="constante sumada a cada lectura (calibracion manual frente a dBFS; 0 = dBFS puro, ver cabecera)")
    ap.add_argument("--ancho", type=float, default=20e6)
    ap.add_argument("--ganancia", type=float, default=40)
    ap.add_argument("--uri", default="ip:192.168.2.1")
    ap.add_argument("--dry-run", action="store_true", help="no llama a ap_up.sh, solo avisa de que saltaria")
    ap.add_argument("--una-vez", action="store_true", dest="una_vez",
                     help="toma --ventana-promedio medidas, decide, y sale (para cron/systemd timer); no se queda en bucle")
    a = ap.parse_args()

    candidatos = [int(c) for c in a.candidatos.split(",")]
    elegir = ESTRATEGIAS[a.estrategia]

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
    marca(f"vigilando {a.interfaz}, canal {canal} ({f_centro(canal)/1e6:.0f} MHz), estrategia '{a.estrategia}', "
          f"umbral {a.umbral:g} (+{a.offset_dbm:g} offset) x {a.consecutivas} rondas "
          f"(media de {a.ventana_promedio} medidas) cada {a.intervalo:g} s"
          + (" [UNA VEZ]" if a.una_vez else "") + (" [DRY-RUN: no va a saltar de verdad]" if a.dry_run else ""))

    def medir():
        sdr.rx_buffer_size = a.muestras
        return dbfs(sdr.rx()) + a.offset_dbm

    seguidas = 0
    hist = []
    idx_candidato = -1
    salio_con_interferencia = False
    try:
        # una_vez: tope de rondas = las que hacen falta para llenar la ventana + las consecutivas
        # que se piden despues (si no, con --una-vez nunca le daria tiempo a acumular 'consecutivas'
        # decisiones una vez llena la ventana, y nunca saltaria aunque la interferencia sea real).
        rondas = a.ventana_promedio + a.consecutivas if a.una_vez else None
        ronda = 0
        while rondas is None or ronda < rondas:
            ronda += 1
            t0 = time.time()
            p = medir()
            hist.append(p); hist = hist[-max(60, a.ventana_promedio):]
            if len(hist) < a.ventana_promedio:
                marca(f"canal {canal:3d}  {p:6.1f}  (calentando, {len(hist)}/{a.ventana_promedio} medidas)")
                time.sleep(max(0, a.intervalo - (time.time() - t0))); continue
            media = float(np.mean(hist[-a.ventana_promedio:]))
            por_encima = media > a.umbral
            seguidas = seguidas + 1 if por_encima else 0
            marca(f"canal {canal:3d}  {p:6.1f}  media_ult{a.ventana_promedio}={media:6.1f}  "
                  f"seguidas={seguidas}/{a.consecutivas}" + ("  <-- ALTO" if por_encima else ""))
            if seguidas >= a.consecutivas:
                marca(f"UMBRAL SUPERADO {a.consecutivas} rondas seguidas (media {media:.1f}): "
                      f"posible interferencia en canal {canal}")
                nuevo, idx_candidato = elegir(candidatos, idx_candidato, canal, sdr=sdr,
                                               muestras_barrido=a.muestras_barrido,
                                               asentamiento=a.asentamiento, offset=a.offset_dbm)
                if a.dry_run:
                    marca(f"[DRY-RUN] saltaria a canal {nuevo} (no se ejecuta ap_up.sh)")
                else:
                    if saltar(a.ap_up_sh, nuevo):
                        canal = nuevo
                salio_con_interferencia = True
                sdr.rx_lo = int(f_centro(canal)); sdr.rx_buffer_size = a.muestras
                seguidas = 0; hist = []
                if a.una_vez:
                    break
                marca(f"enfriamiento de {a.enfriamiento:g} s antes de volver a evaluar")
                time.sleep(a.enfriamiento)
            else:
                time.sleep(max(0, a.intervalo - (time.time() - t0)))
    except KeyboardInterrupt:
        marca("parado por el usuario")
    finally:
        sdr.rx_destroy_buffer()
    if a.una_vez:
        sys.exit(1 if salio_con_interferencia else 0)


if __name__ == "__main__":
    main()
