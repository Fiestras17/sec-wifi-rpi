#!/bin/bash
# Regla de nombre para el adaptador WiFi USB de la red: lo llama 'wtenda' y le pone la MAC 02:00:00:00:00:<NN>,
# sea cual sea el driver (Tenda/aic8800, MT7610U/mt76x0u, rtw88_8822bu...). Es la regla de SEC3/SEC4 (#12).
# La regla antigua de SEC1/SEC2 ('Driver=usb') solo reconoce el Tenda (#6).
# Uso: sudo bash wtenda_link.sh <NN>     NN: 01 = SEC1 (AP), 02 = SEC2, 03 = SEC3, 04 = SEC4
# Hace copia de la regla anterior en ~/backups_<placa>/link_<fecha>/. Si el adaptador no se renombra solo,
# hay que desconectarlo y volver a conectarlo. Solo debe haber UN adaptador WiFi USB conectado.
set -e
NN=${1:?"Uso: sudo bash wtenda_link.sh <NN>   (01 = SEC1/AP, 02 = SEC2, 03 = SEC3, 04 = SEC4)"}
[[ "$NN" =~ ^[0-9]{2}$ ]] || { echo "NN debe tener dos cifras (01, 02...)"; exit 1; }
LINK=/etc/systemd/network/10-wtenda.link
U=${SUDO_USER:-proyecto}; H=$(getent passwd "$U" | cut -d: -f6)
B="$H/backups_$(hostname | tr 'A-Z' 'a-z')/link_$(date +%Y%m%d_%H%M%S)"
if [ -f "$LINK" ]; then mkdir -p "$B"; cp -a "$LINK" "$B/"; chown -R "$U": "$(dirname "$B")"; echo "Copia: $B/10-wtenda.link"; fi
printf '[Match]\nType=wlan\nProperty=ID_BUS=usb\n\n[Link]\nName=wtenda\nMACAddress=02:00:00:00:00:%s\n' "$NN" > "$LINK"
echo "Regla nueva ($LINK):"; cat "$LINK"
grep -rqs "interface-name:wtenda" /etc/NetworkManager/conf.d/ || \
  echo "Aviso: NetworkManager no tiene wtenda como no gestionada (unmanaged-devices en /etc/NetworkManager/conf.d/)"
udevadm control --reload
# Interfaz WiFi USB actual (puede llamarse wlan1, wlx..., o ya wtenda)
IF=""; for i in /sys/class/net/*; do
  [ -d "$i/wireless" ] || [ -d "$i/phy80211" ] || continue
  udevadm info "$i" 2>/dev/null | grep -q "ID_BUS=usb" && IF=$(basename "$i")
done
echo "Adaptador WiFi USB: ${IF:-no encontrado}"
[ -n "$IF" ] || { echo "Conecta el adaptador: al enchufarlo ya saldra como wtenda."; exit 0; }
if [ "$IF" != wtenda ] || [ "$(cat /sys/class/net/$IF/address)" != "02:00:00:00:00:$NN" ]; then
  ip link set "$IF" down
  udevadm trigger --action=add --subsystem-match=net --sysname-match="$IF"; udevadm settle; sleep 2
fi
if [ -e /sys/class/net/wtenda ] && [ "$(cat /sys/class/net/wtenda/address)" = "02:00:00:00:00:$NN" ]; then
  echo "OK: $(ip -br link show wtenda)"
else
  echo "No se ha aplicado en caliente: desconecta y vuelve a conectar el adaptador y comprueba con 'ip -br link'."
fi
