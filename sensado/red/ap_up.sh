#!/bin/bash
# AP 'tfg-star' en el adaptador WiFi USB (wtenda) de SEC1 + DHCP 10.20.0.0/24.
# Desde el 02/12 el adaptador de SEC1 es el Archer T2U (MT7610U, mt76x0u); antes, el Tenda U11 (#6).
# Uso: sudo bash ap_up.sh [canal|acs] [MAC[,MAC...]|todos]
#   canal: 36 por defecto; 1..13 => 2,4 GHz
#   acs:   2,4 GHz, elige_canal.sh barre los canales 1-13 (iw scan + iw survey: tiempo ocupado) y elige el
#          mas libre teniendo en cuenta los solapes. Requiere un driver con survey (el mt76x0u lo tiene; el
#          Tenda no). Tarda unos 3-5 s. (El ACS de hostapd no sirve con el mt76x0u: pide ruido de fondo, diag 21.)
#          Para un salto de canal: sudo bash ap_down.sh && sudo bash ap_up.sh acs 02:00:00:00:00:02
#   MAC:   opcional. Si se da, al final configura nexmon (wlan0) en el canal en el que ha quedado el AP
#          (csi_setup.sh <MAC> auto), para que el AP y la CSI no queden en canales distintos.
#          Sin ella, nexmon no se toca y hay que lanzar csi_setup.sh a mano.
set -e
IF=wtenda; CH=${1:-36}; CSI_MAC=$2; D=$(dirname "$(readlink -f "$0")")
[ -f "$D/psk.txt" ] || { echo "Falta $D/psk.txt (contrasena WPA2)"; exit 1; }
[ -e /sys/class/net/$IF ] || { echo "No existe la interfaz $IF. Comprueba que el adaptador USB esta conectado y la regla"
  echo "/etc/systemd/network/10-wtenda.link (sudo bash $D/wtenda_link.sh 01); 'ip -br link' muestra el nombre actual."; exit 1; }
ACS=""
if [ "$CH" = acs ]; then
  ACS=1; pkill -f "hostapd.*tfg-star" || true; pkill -f "dnsmasq.*tfg-star" || true; sleep 1
  ip link set $IF down; iw dev $IF set type managed 2>/dev/null || true; ip link set $IF up
  echo "Midiendo la banda de 2,4 GHz en $IF..."
  CH=$(bash "$D/elige_canal.sh" $IF) || { echo "ERROR: elige_canal.sh no ha podido elegir canal"; exit 1; }
fi
if [ "$CH" -le 14 ]; then MODE=g; else MODE=a; fi
CONF=/run/tfg-star-hostapd.conf
cat > $CONF <<EOF
interface=$IF
driver=nl80211
ssid=tfg-star
country_code=ES
ieee80211d=1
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
# Esperar a que el AP este emitiendo
ESTADO=""
for i in $(seq 30); do
  ESTADO=$(hostapd_cli -p /run/hostapd -i $IF status 2>/dev/null | sed -n 's/^state=//p')
  [ "$ESTADO" = ENABLED ] && break; sleep 1
done
[ "$ESTADO" = ENABLED ] || { echo "ERROR: hostapd no ha arrancado (estado: ${ESTADO:-sin respuesta}). Ultimas lineas del log:"
  tail -n 15 /var/log/tfg-star-hostapd.log; exit 1; }
dnsmasq --conf-file=/dev/null --pid-file=/run/tfg-star-dnsmasq.pid --interface=$IF --bind-interfaces \
  --except-interface=lo --port=0 --no-resolv --dhcp-range=10.20.0.10,10.20.0.50,255.255.255.0,12h \
  --dhcp-leasefile=/run/tfg-star-dnsmasq.leases --log-dhcp --log-facility=/var/log/tfg-star-dnsmasq.log \
  --dhcp-option=3 --dhcp-option=6
REAL=$(iw dev $IF info | awk '/channel/{print $2; exit}')
echo "AP arriba en canal $REAL ($MODE)$([ -n "$ACS" ] && echo ', elegido por elige_canal.sh')"; iw dev $IF info
if [ -n "$CSI_MAC" ]; then
  echo "--- nexmon (wlan0) al canal del AP"
  bash "$D/../csi/csi_setup.sh" "$CSI_MAC" auto || echo "Aviso: csi_setup.sh ha fallado; el AP esta arriba pero sin CSI"
else
  echo "nexmon NO se ha tocado. CSI en este canal: sudo bash $D/../csi/csi_setup.sh <MAC|todos> auto"
fi
# Hora: el AP es la referencia de la red (#5; ver chrony_ap.conf)
if systemctl is-active -q chrony; then
    echo "NTP: chrony sirve la hora del AP en 10.20.0.1 ($(date '+%F %T'))"
else
    echo "Aviso: chrony no activo; los nodos no podran sincronizar la hora (sudo bash ntp_instalar.sh ap)"
fi
