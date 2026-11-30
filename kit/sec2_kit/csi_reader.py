#!/usr/bin/env python3
"""Lector de CSI de nexmon (bcm43455c0) en tiempo real. Uso: sudo python3 csi_reader.py [wlan0]"""
import socket, struct, sys

HDR = struct.Struct("<HbB6sHHHH")   # magic, rssi, fc, mac, seq, core/ss, chanspec, chip  (18 bytes)
ETH_IP_UDP = 14 + 20 + 8            # cabeceras que antepone el firmware


def parse(payload):
    magic, rssi, fc, mac, seq, css, chanspec, chip = HDR.unpack_from(payload)
    if magic != 0x1111:
        return None
    raw = payload[HDR.size:]
    # subportadoras: 64 / 128 / 256. A veces el firmware añade 4 bytes extra al final
    # (salía n=65); nos quedamos con la potencia de 2 que cabe.
    n = 1 << ((len(raw) // 4).bit_length() - 1)
    vals = struct.unpack(f"<{2 * n}h", raw[:4 * n])     # int16 real, int16 imag, ...
    csi = [complex(vals[2 * i], vals[2 * i + 1]) for i in range(n)]
    return {
        "mac": ":".join(f"{b:02x}" for b in mac),
        "rssi": rssi, "fc": fc, "seq": seq >> 4,         # n.º de secuencia 802.11 (12 bits altos)
        "core": css & 0x7, "ss": (css >> 3) & 0x7,
        "chanspec": chanspec, "csi": csi,
    }


def main(iface="wlan0"):
    s = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.ntohs(0x0003))
    s.bind((iface, 0))
    # Modo promiscuo: sin él el firmware/driver no entrega los paquetes CSI al socket
    mreq = struct.pack("iHH8s", socket.if_nametoindex(iface), 1, 0, b"")  # PACKET_MR_PROMISC
    s.setsockopt(263, 1, mreq)                                              # SOL_PACKET, PACKET_ADD_MEMBERSHIP
    while True:
        frame = s.recv(4096)
        if len(frame) < ETH_IP_UDP + HDR.size or frame[23] != 17:      # solo UDP
            continue
        if struct.unpack_from("!H", frame, 36)[0] != 5500:               # puerto destino
            continue
        p = parse(frame[ETH_IP_UDP:])
        if p:
            amp = [abs(c) for c in p["csi"]]
            print(f"{p['mac']} rssi={p['rssi']} fc=0x{p['fc']:02x} seq={p['seq']} "
                  f"n={len(amp)} amp_media={sum(amp) / len(amp):.1f}")


if __name__ == "__main__":
    main(*sys.argv[1:])
