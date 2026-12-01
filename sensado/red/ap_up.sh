#!/bin/bash
# AP 'tfg-star' en el Tenda (wtenda) de SEC1 + DHCP 10.20.0.0/24.
# Uso: sudo bash ap_up.sh [canal]   (36 por defecto; 1..13 => 2,4 GHz)
set -e
IF=wtenda; CH=${1:-36}; D=$(dirname "$(readlink -f "$0")")
[ -f "$D/psk.txt" ] || { echo "Falta $D/psk.txt (contrasena WPA2)"; exit 1; }
if [ "$CH" -le 14 ]; then MODE=g; else MODE=a; fi
CONF=/run/tfg-star-hostapd.conf
cat > $CONF <<EOF
interface=$IF
driver=nl80211
ssid=tfg-star
hw_mode=$MODE
channel=$CH
ieee80211n=1
wmm_enabled=1
auth_algs=1
wpa=2
wpa_key_mgmt=WPA-PSK
rsn_pairwise=CCMP
wpa_passphrase=$(cat "$D/psk.txt")
ctrl_interface=/run/hostapd
logger_stdout=-1
logger_stdout_level=2
EOF
[ "$MODE" = a ] && echo "ieee80211ac=1" >> $CONF && echo "vht_oper_chwidth=0" >> $CONF
chmod 600 $CONF
pkill -f "hostapd.*tfg-star" || true; pkill -f "dnsmasq.*tfg-star" || true; sleep 1
ip link set $IF down; iw dev $IF set type __ap 2>/dev/null || true
ip addr flush dev $IF; ip addr add 10.20.0.1/24 dev $IF
hostapd -B -P /run/tfg-star-hostapd.pid -f /var/log/tfg-star-hostapd.log $CONF
sleep 3
dnsmasq --conf-file=/dev/null --pid-file=/run/tfg-star-dnsmasq.pid --interface=$IF --bind-interfaces \
  --except-interface=lo --port=0 --no-resolv --dhcp-range=10.20.0.10,10.20.0.50,255.255.255.0,12h \
  --dhcp-leasefile=/run/tfg-star-dnsmasq.leases --log-dhcp --log-facility=/var/log/tfg-star-dnsmasq.log \
  --dhcp-option=3 --dhcp-option=6
echo "AP arriba en canal $CH ($MODE)"; iw dev $IF info
# Hora: el AP es la referencia de la red (#5; ver chrony_ap.conf)
if systemctl is-active -q chrony; then
    echo "NTP: chrony sirve la hora del AP en 10.20.0.1 ($(date '+%F %T'))"
else
    echo "Aviso: chrony no activo; los nodos no podran sincronizar la hora (sudo bash ntp_instalar.sh ap)"
fi
