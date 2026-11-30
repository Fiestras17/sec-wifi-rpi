#!/usr/bin/env python3
"""Resumen rapido de un pcap de nexmon_csi (UDP 5500): tramas por MAC, por segundo, FC, RSSI.
Uso: python3 pcap_resumen.py captura.pcap [duracion_s]"""
import struct, sys, collections

def leer(path):
    d = open(path, 'rb').read(); o = 24
    while o + 16 <= len(d):
        ts, tu, cl, _ = struct.unpack('<IIII', d[o:o+16]); p = d[o+16:o+16+cl]; o += 16 + cl
        u = p[42:]  # Ethernet 14 + IPv4 20 + UDP 8
        if len(u) < 18 or u[:2] != b'\x11\x11':
            continue
        yield ts + tu * 1e-6, u

def main():
    path = sys.argv[1]
    fr = list(leer(path))
    if not fr:
        print('tramas CSI 0'); return
    t0, t1 = fr[0][0], fr[-1][0]
    dur = float(sys.argv[2]) if len(sys.argv) > 2 else max(t1 - t0, 1e-9)
    macs = collections.Counter(); fcs = collections.Counter(); nsub = collections.Counter(); rssi = collections.defaultdict(list)
    for _, u in fr:
        m = ':'.join('%02x' % b for b in u[4:10]); macs[m] += 1
        fcs[hex(u[3])] += 1; nsub[(len(u) - 18) // 4] += 1
        rssi[m].append(struct.unpack('b', u[2:3])[0])
    print('tramas CSI %d en %.1f s (%.1f/s)' % (len(fr), dur, len(fr) / dur))
    for m, c in macs.most_common():
        r = sorted(rssi[m])
        print('  %s: %d (%.1f/s) RSSI min/med/max %d/%d/%d' % (m, c, c / dur, r[0], r[len(r)//2], r[-1]))
    print('FC', dict(fcs), ' nsub', dict(nsub))
    # tasa por segundo (por MAC): min / media / max, y huecos > 100 ms
    for m in macs:
        ts = [t for t, u in fr if ':'.join('%02x' % b for b in u[4:10]) == m]
        per = collections.Counter(int(t - t0) for t in ts)
        secs = [per.get(s, 0) for s in range(int(dur))]
        gaps = [b - a for a, b in zip(ts, ts[1:])]
        print('  %s por segundo: min %d / media %.1f / max %d; huecos >100 ms: %d (max %.0f ms)' % (
            m, min(secs), sum(secs) / len(secs), max(secs), sum(g > 0.1 for g in gaps), 1e3 * max(gaps or [0])))

if __name__ == '__main__':
    main()
