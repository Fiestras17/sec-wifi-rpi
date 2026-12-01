#!/usr/bin/env python3
"""
Espectrograma de CSI a partir de un pcap de nexmon_csi (BCM43455c0, Raspberry Pi 4B).

Uso:
  python csi_espectrograma.py captura.pcap                 # MAC mas frecuente, todas las tramas
  python csi_espectrograma.py captura.pcap --mac 02:00:00:00:00:01 --fc 0x88
  python csi_espectrograma.py captura.pcap --modo norm      # normalizado por paquete (como el README)
  python csi_espectrograma.py captura.pcap --modo agc       # compensado con el RSSI (dBm por subportadora)
  python csi_espectrograma.py capturas/prueba_*.pcap --fc 0x88 --modo agc   # varios pcap, mismas opciones

Modos de amplitud:
  db    20*log10|H_k| en la escala interna del chip (cambia con el AGC de cada trama)
  norm  |H_k| / max_k |H_k| de cada trama (0..1)
  agc   |H'_k|^2 = |H_k|^2 * 10^(RSSI/10) / sum_k |H_k|^2  ->  dBm por subportadora
        (Ec. 9 de CRISLoc, la usada por WirelessEye; la suma de las subportadoras vale el RSSI)

Subportadoras validas a 20 MHz (comprobado el 30/11/2026 con prueba60_SEC1/SEC2, 7991 tramas):
  k = -28..+27 sin DC. k = -32..-29, 0 y +28..+31 dan valores fijos o basura (std ~0 dB; k=+31 siempre 0).
  Pilotos (+-7, +-21): mismo nivel y variabilidad que los datos, se consideran validos.
  Tramas legadas 802.11a (balizas 0x80, respuestas de sondeo 0x50): k=+-1 sale ~5 dB por debajo y los
  bordes +-27/+-28 no los transmite el emisor; para medir el canal conviene filtrar --fc 0x88 (datos QoS).
  A 80 MHz (01/12, datos VHT80): k = -122..-2 y 3..122. A 40 MHz la mascara sigue SIN comprobar.

Salidas (junto al pcap, o en --out):
  <nombre>_<mac>[_fcXX][_modo]_espectrograma.png   mapa de calor subportadora x tiempo + perfil medio
  <nombre>_<mac>[_fcXX][_modo].npz                 P[t, k], t, k, t0 (epoch), RSSI, tipo de trama, seq, metadatos
"""
import argparse, struct, collections, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")                       # sin pantalla (Raspberry Pi por SSH)
import matplotlib.pyplot as plt

HDR = 18  # cabecera de nexmon: magic(2) rssi(1) fc(1) mac(6) seq(2) core/ss(2) chanspec(2) chip(2)
NSUB_VALIDOS = (64, 128, 256)
PILOTOS = {64: (-21, -7, 7, 21), 128: (-53, -25, -11, 11, 25, 53), 256: (-103, -75, -39, -11, 11, 39, 75, 103)}
NOMBRE_FC = {0x88: "datos QoS", 0x08: "datos", 0x80: "baliza", 0x50: "resp. sondeo", 0x40: "sondeo", 0xd0: "accion"}


def leer_pcap(path, puerto=5500):
    """Devuelve una lista de (tiempo_s, carga_util_nexmon) de un pcap de tcpdump (Ethernet, IPv4/UDP)."""
    d = open(path, "rb").read()
    if len(d) < 24:
        raise SystemExit(f"{path}: fichero vacio o truncado")
    magia = d[:4]
    formatos = {b"\xd4\xc3\xb2\xa1": ("<", 1e-6), b"\xa1\xb2\xc3\xd4": (">", 1e-6),
                b"\x4d\x3c\xb2\xa1": ("<", 1e-9), b"\xa1\xb2\x3c\x4d": (">", 1e-9)}
    if magia not in formatos:
        raise SystemExit(f"{path}: no es un pcap clasico (pcapng no soportado; convertir con editcap -F pcap)")
    end, escala = formatos[magia]
    if struct.unpack(end + "I", d[20:24])[0] != 1:
        raise SystemExit(f"{path}: el enlace no es Ethernet (linktype != 1); capturar con tcpdump -i wlan0")
    o, salida = 24, []                      # 24 B: cabecera global del pcap
    while o + 16 <= len(d):
        ts, tu, cl, _ = struct.unpack(end + "IIII", d[o:o + 16])   # cabecera de cada registro
        pkt = d[o + 16:o + 16 + cl]
        o += 16 + cl
        if len(pkt) < 42 or pkt[12:14] != b"\x08\x00" or pkt[23] != 17:   # IPv4 + UDP
            continue
        ihl = (pkt[14] & 0x0F) * 4
        if struct.unpack(">H", pkt[14 + ihl + 2:14 + ihl + 4])[0] != puerto:
            continue
        u = pkt[14 + ihl + 8:]
        if len(u) > HDR and u[:2] == b"\x11\x11":
            salida.append((ts + tu * escala, u))
    return salida


def decodificar(tramas):
    """Separa metadatos y CSI. La CSI se devuelve como complejos, ordenada de k=-N/2 a N/2-1.
    Algunas tramas traen 4 bytes extra tras la CSI (n=65): se recorta a 64/128/256 subportadoras."""
    if not tramas:
        raise SystemExit("No hay tramas de nexmon_csi (UDP 5500, magic 0x1111) en el pcap")
    n_bruto = [(len(u) - HDR) // 4 for _, u in tramas]
    nsub = collections.Counter(n for n in (max(v for v in NSUB_VALIDOS if v <= m) if m >= 64 else 0
                                           for m in n_bruto)).most_common(1)[0][0]
    if nsub == 0:
        raise SystemExit("Tramas con menos de 64 subportadoras: formato desconocido")
    ok = [i for i, m in enumerate(n_bruto) if m >= nsub]
    if len(ok) < len(tramas):
        print(f"Aviso: {len(tramas) - len(ok)} tramas descartadas (menos de {nsub} subportadoras)", file=sys.stderr)
    tramas = [tramas[i] for i in ok]
    t = np.array([x for x, _ in tramas])
    rssi = np.array([struct.unpack("b", u[2:3])[0] for _, u in tramas])
    fc = np.array([u[3] for _, u in tramas])
    mac = np.array([u[4:10].hex(":") for _, u in tramas])
    seq = np.array([struct.unpack("<H", u[10:12])[0] >> 4 for _, u in tramas])   # 12 bits de secuencia
    chanspec = np.array([struct.unpack("<H", u[14:16])[0] for _, u in tramas])
    iq = np.array([np.frombuffer(u[HDR:HDR + 4 * nsub], dtype="<i2").reshape(-1, 2) for _, u in tramas])
    csi = np.fft.fftshift(iq[..., 0] + 1j * iq[..., 1], axes=1)
    return dict(t=t, rssi=rssi, fc=fc, mac=mac, seq=seq, chanspec=chanspec, csi=csi)


def mascara_validas(nsub):
    """Subportadoras con CSI fiable (tramas de datos; las balizas solo ocupan su subcanal de 20 MHz).
    20 MHz (comprobado, 7991 tramas): k = -28..-1 y 1..27.
    80 MHz (comprobado con datos VHT80 del router de casa, 01/12, ~2000 tramas): k = -122..-2 y 3..122
           (k = +2 queda fijo/oscuro, como el +28 a 20 MHz).
    40 MHz: regla extrapolada -58..-2 y 2..57, SIN comprobar (pocas tramas de datos)."""
    k = np.arange(-nsub // 2, nsub // 2)
    if nsub == 64:
        return k, (k >= -28) & (k <= 27) & (k != 0)
    if nsub == 256:
        return k, ((k >= -122) & (k <= -2)) | ((k >= 3) & (k <= 122))
    lim = {128: 58}.get(nsub, nsub // 2 - 4)
    return k, (k >= -lim) & (k < lim) & (np.abs(k) > 1)


def amplitud(csi, rssi, modo):
    """Matriz P[t, k] segun el modo (ver docstring del modulo) y su etiqueta."""
    amp = np.abs(csi)
    if modo == "norm":
        return amp / np.maximum(amp.max(axis=1, keepdims=True), 1e-9), "amplitud normalizada"
    if modo == "agc":
        pot = amp ** 2
        escala = 10 ** (rssi[:, None] / 10) / np.maximum(pot.sum(axis=1, keepdims=True), 1e-12)
        return 10 * np.log10(pot * escala + 1e-15), "potencia (dBm por subportadora, AGC compensado)"
    return 20 * np.log10(amp + 1e-9), "amplitud (dB, escala del chip)"


def saltos_secuencia(seq, fc, ventana=512):
    """Tramas sin CSI segun el numero de secuencia (12 bits). Las de gestion (balizas, sondeos...)
    comparten un contador y las de datos QoS llevan uno por TID, que nexmon no informa. Por eso se
    sigue el flujo principal: una trama cuyo numero no avanza entre 1 y `ventana` respecto a la ultima
    aceptada es de otro contador (p. ej. ARP/DHCP en otro TID) o un duplicado, y se cuenta aparte.
    Devuelve {grupo: (huecos, tramas_que_faltan, tramas_de_otro_contador)}."""
    grupos = {"gestion": (fc & 0x0C) == 0x00, "datos": (fc & 0x0C) == 0x08}
    res = {}
    for nombre, m in grupos.items():
        s = seq[m]
        if len(s) < 2:
            continue
        ref, huecos, faltan, otras = int(s[0]), 0, 0, 0
        for x in s[1:]:
            dif = (int(x) - ref) % 4096
            if 1 <= dif <= ventana:
                if dif > 1:
                    huecos += 1; faltan += dif - 1
                ref = int(x)
            else:
                otras += 1
        res[nombre] = (huecos, faltan, otras)
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pcap", nargs="+", help="uno o varios pcap (admite comodines: capturas/*.pcap)")
    ap.add_argument("--mac", help="MAC emisora (por defecto, la mas frecuente)")
    ap.add_argument("--fc", help="tipo de trama, p.ej. 0x88 (datos QoS) o 0x80 (balizas)")
    ap.add_argument("--modo", choices=["db", "norm", "agc"], default="db",
                    help="db: dB del chip | norm: amplitud/maximo por paquete | agc: dBm compensando con el RSSI")
    ap.add_argument("--crudo", action="store_true",
                    help="no enmascarar: muestra todas las subportadoras, incluidas DC y guardas")
    ap.add_argument("--puerto", type=int, default=5500, help="puerto UDP de nexmon (por defecto 5500)")
    ap.add_argument("--out", help="carpeta de salida")
    a = ap.parse_args()
    errores = 0
    for pcap in a.pcap:
        if len(a.pcap) > 1:
            print(f"\n===== {pcap}")
        try:
            procesar(pcap, a)
        except (SystemExit, OSError) as e:   # un pcap vacio, inexistente o sin el emisor no detiene los demas
            print(f"Error en {pcap}: {e}", file=sys.stderr); errores += 1
    if errores:
        sys.exit(f"{errores} de {len(a.pcap)} pcap con error")


def procesar(pcap, a):
    """Genera el espectrograma (PNG) y la matriz (.npz) de un pcap con las opciones de la linea de comandos."""

    d = decodificar(leer_pcap(pcap, a.puerto))
    nsub = d["csi"].shape[1]
    print(f"{len(d['t'])} tramas CSI, {nsub} subportadoras, chanspec {sorted({hex(c) for c in d['chanspec']})}")
    print("MAC:", {str(m): n for m, n in collections.Counter(d["mac"]).most_common()})
    print("Tipos de trama:", {f"{hex(k)} ({NOMBRE_FC.get(k, '?')})": v for k, v in collections.Counter(d["fc"]).items()})

    mac = (a.mac.lower() if a.mac else str(collections.Counter(d["mac"]).most_common(1)[0][0]))
    sel = d["mac"] == mac
    if a.fc:
        sel &= d["fc"] == int(a.fc, 16)
    if not sel.any():
        raise SystemExit("No hay tramas con ese filtro")
    tipos = sorted(set(d["fc"][sel]))
    if len(tipos) > 1:
        print(f"Aviso: mezcla de tipos de trama {[hex(x) for x in tipos]}; las legadas (balizas) tienen otro "
              f"nivel en k=+-1 y bordes. Para medir el canal usar --fc 0x88.", file=sys.stderr)

    t0 = float(d["t"][sel][0])
    t = d["t"][sel] - t0
    k, valid = mascara_validas(nsub)
    if a.crudo:
        valid = np.ones_like(valid)
    P, etiqueta = amplitud(d["csi"][sel][:, valid], d["rssi"][sel], a.modo)
    kv = k[valid]

    dur = max(t[-1], 1e-9)
    perd = ", ".join(f"{g}: {n} huecos, {m} sin CSI, {o} de otro contador"
                     for g, (n, m, o) in saltos_secuencia(d["seq"][sel], d["fc"][sel]).items())
    print(f"Seleccion: {mac}, {sel.sum()} tramas en {t[-1]:.1f} s ({sel.sum() / dur:.1f}/s), "
          f"RSSI medio {d['rssi'][sel].mean():.1f} dBm, perdidas por secuencia [{perd}]")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 4.5), gridspec_kw={"width_ratios": [4, 1]}, sharey=True)
    vmin, vmax = np.percentile(P, [2, 99])   # escala de color sin que manden los valores atipicos
    im = ax1.pcolormesh(t, kv, P.T, shading="nearest", cmap="jet", vmin=vmin, vmax=vmax)
    ax1.set_xlabel("tiempo (s)"); ax1.set_ylabel("subportadora k")
    filtro = f", fc={a.fc}" if a.fc else ""
    ax1.set_title(f"{os.path.basename(pcap)} | emisor {mac}{filtro} | modo {a.modo}")
    fig.colorbar(im, ax=ax2, label=etiqueta)
    ax2.plot(P.mean(axis=0), kv, "k"); ax2.fill_betweenx(kv, P.mean(0) - P.std(0), P.mean(0) + P.std(0), alpha=.3)
    for kp in PILOTOS.get(nsub, ()):
        ax2.axhline(kp, color="r", lw=.6, ls="--")
    ax2.set_xlabel("media ± desv."); ax2.set_title("perfil (pilotos en rojo)")
    fig.tight_layout()

    base = os.path.join(a.out or os.path.dirname(os.path.abspath(pcap)),
                        os.path.splitext(os.path.basename(pcap))[0] + "_" + mac.replace(":", "")
                        + (f"_fc{int(a.fc, 16):02x}" if a.fc else "")
                        + ("" if a.modo == "db" else "_" + a.modo) + ("_crudo" if a.crudo else ""))
    os.makedirs(os.path.dirname(base), exist_ok=True)
    fig.savefig(base + "_espectrograma.png", dpi=120)
    np.savez(base + ".npz", P=P, t=t, t0=t0, k=kv, rssi=d["rssi"][sel], fc=d["fc"][sel], seq=d["seq"][sel],
             mac=mac, modo=a.modo, nsub=nsub, chanspec=d["chanspec"][sel])
    print("Guardado:", base + "_espectrograma.png", "y", base + ".npz")
    plt.close(fig)


if __name__ == "__main__":
    main()
