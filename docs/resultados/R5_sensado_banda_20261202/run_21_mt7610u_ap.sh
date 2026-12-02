#!/bin/bash
# Diag 21: el Archer T2U (MT7610U, mt76x0u) pasa a ser el adaptador del AP en SEC1.
#  1) copia de seguridad de /etc/systemd/network/10-wtenda.link
#  2) regla .link valida para cualquier WiFi USB (Type=wlan + ID_BUS=usb, como en SEC3/SEC4):
#     nombre wtenda y MAC 02:00:00:00:00:01
#  3) para el hostapd que quedo colgado del Tenda, aplica la regla y comprueba nombre y MAC
#  4) ocupacion por canal (iw survey dump) y AP en el canal 1 (2,4 GHz) con ap_up.sh
# Uso (desde una terminal en SEC1): bash ~/diag/run_21_mt7610u_ap.sh
OUT=~/diag/21_mt7610u_ap.txt
LINK=/etc/systemd/network/10-wtenda.link
sudo -v || exit 1
{
echo "=== Diag 21 $(date '+%F %T') $(hostname)"
B=~/backups_sec1/link_$(date +%Y%m%d_%H%M%S); mkdir -p "$B"; cp -a "$LINK" "$B/" && echo "Backup: $B/10-wtenda.link"
echo "--- regla anterior:"; cat "$LINK"
printf '[Match]\nType=wlan\nProperty=ID_BUS=usb\n\n[Link]\nName=wtenda\nMACAddress=02:00:00:00:00:01\n' | sudo tee "$LINK" >/dev/null
echo "--- regla nueva:"; cat "$LINK"

echo "--- parar el AP antiguo (hostapd/dnsmasq del Tenda)"
for p in /run/tfg-star-hostapd.pid /run/tfg-star-dnsmasq.pid; do [ -f $p ] && sudo kill "$(cat $p)" 2>/dev/null; done
sleep 1; pgrep -a hostapd || echo "hostapd parado"

echo "--- aplicar la regla"
sudo udevadm control --reload
IF=$(for i in /sys/class/net/*; do [ "$(basename "$(readlink -f $i/device/driver)")" = mt76x0u ] && basename $i; done | head -1)
echo "interfaz del MT7610U ahora: ${IF:-no encontrada}"
if [ -n "$IF" ] && [ "$IF" != wtenda ]; then
  sudo ip link set "$IF" down
  sudo udevadm trigger --action=add --subsystem-match=net --sysname-match="$IF"; sudo udevadm settle; sleep 2
fi
if [ ! -e /sys/class/net/wtenda ]; then
  echo ">>> No se ha renombrado sola. DESCONECTA y VUELVE A CONECTAR el adaptador ahora (espero 60 s)..."
  for i in $(seq 60); do [ -e /sys/class/net/wtenda ] && break; sleep 1; done
fi
[ -e /sys/class/net/wtenda ] || { echo "ERROR: no aparece wtenda; revisa 'ip -br link' y 'journalctl -k | tail'"; exit 1; }
echo "OK: $(ip -br link show wtenda)"; /usr/sbin/iw dev wtenda info | grep -E "addr|type"

echo "--- ocupacion por canal (2,4 GHz)"
sudo ip link set wtenda up; sudo /usr/sbin/iw dev wtenda scan >/dev/null 2>&1
/usr/sbin/iw dev wtenda survey dump | awk '/frequency/{f=$2} /active time/{a=$4} /busy time/{b=$4; if(f<2500) printf "canal %2d: %3d %% ocupado (%d/%d ms)\n",(f-2407)/5,(a?100*b/a:0),b,a}'

echo "--- AP en el canal 1"
sudo bash ~/sensado/red/ap_up.sh 1
sleep 2; pgrep -a hostapd; tail -n 5 /var/log/tfg-star-hostapd.log
echo "=== fin $(date +%T)"
} 2>&1 | tee "$OUT"
