#!/bin/bash
# Diag 21: el Archer T2U (MT7610U, mt76x0u) pasa a ser el adaptador del AP en SEC1 (#6).
#  1) para el AP antiguo (hostapd/dnsmasq colgados del Tenda)
#  2) regla .link generica con red/wtenda_link.sh 01 -> wtenda, 02:00:00:00:00:01 (con backup)
#  3) ocupacion por canal (iw survey dump)
#  4) AP con ACS (ap_up.sh acs): hostapd elige el canal mas libre de 1-13. Si falla, AP en el canal 1.
#  5) nexmon en el canal del AP (csi_setup.sh ... auto)
# Uso (desde una terminal en SEC1): bash ~/diag/run_21_mt7610u_ap.sh
OUT=~/diag/21_mt7610u_ap.txt
R=~/sensado/red; C=~/sensado/csi
sudo -v || exit 1
{
echo "=== Diag 21 $(date '+%F %T') $(hostname)"
echo "--- 1) parar el AP antiguo"; sudo bash $R/ap_down.sh 2>&1 | tail -1; pgrep -a hostapd || echo "hostapd parado"
echo "--- 2) regla .link"; sudo bash $R/wtenda_link.sh 01
if [ ! -e /sys/class/net/wtenda ]; then
  echo ">>> DESCONECTA y VUELVE A CONECTAR el adaptador ahora (espero 60 s)..."
  for i in $(seq 60); do [ -e /sys/class/net/wtenda ] && break; sleep 1; done
fi
[ -e /sys/class/net/wtenda ] || { echo "ERROR: no aparece wtenda; revisa 'ip -br link' y 'journalctl -k | tail'"; exit 1; }
echo "OK: $(ip -br link show wtenda) driver $(udevadm info /sys/class/net/wtenda | sed -n 's/.*ID_NET_DRIVER=//p')"
echo "--- 3) ocupacion por canal (2,4 GHz)"
sudo ip link set wtenda up; sudo /usr/sbin/iw dev wtenda scan >/dev/null 2>&1 || true
/usr/sbin/iw dev wtenda survey dump | awk '/frequency/{f=$2} /active time/{a=$4} /busy time/{b=$4; if(f<2500) printf "canal %2d: %3d %% ocupado (%d/%d ms)\n",(f-2407)/5,(a?100*b/a:0),b,a}'
echo "--- 4) AP con ACS"
if ! sudo bash $R/ap_up.sh acs; then
  echo ">>> ACS ha fallado; AP en el canal 1"; sudo bash $R/ap_up.sh 1
fi
echo "--- log de hostapd"; sudo tail -n 12 /var/log/tfg-star-hostapd.log
echo "--- 5) nexmon en el canal del AP"; sudo bash $C/csi_setup.sh 02:00:00:00:00:02 auto
echo "=== fin $(date +%T)"
} 2>&1 | tee "$OUT"
