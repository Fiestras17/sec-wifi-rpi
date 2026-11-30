#!/bin/bash
# Kit SEC2: instala nexmon CSI (bcm43455c0, Raspberry Pi 4) + deja preparado el mesh batman-adv.
# Uso:  sudo bash instalar_nodo.sh <IP_eth0> <IP_bat0>
#   ej: sudo bash instalar_nodo.sh 192.168.137.2 10.0.0.2/24
# No toca wlan1 (el mesh se activa aparte con: bash ~/sec2_mesh/activar.sh)
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "ejecutar con sudo"; exit 1; }
ETH_IP=${1:?falta IP de eth0, ej 192.168.137.2}
BAT_IP=${2:?falta IP de bat0, ej 10.0.0.2/24}
K=$(cd "$(dirname "$0")" && pwd)
U=${SUDO_USER:-proyecto}; H=$(getent passwd "$U" | cut -d: -f6)

grep -q "Raspberry Pi 4" /proc/device-tree/model || { echo "no es una Raspberry Pi 4"; exit 1; }
echo "kernel $(uname -r) (probado con 6.18.50+rpt-rpi-v8)"

# 1. Backup del firmware actual
B=$H/backups_sec2/$(date +%Y%m%d_%H%M%S); mkdir -p "$B"
cp -a /usr/lib/firmware/cypress/cyfmac43455-sdio*.bin /usr/lib/firmware/cypress/cyfmac43455-sdio.clm_blob "$B"/
update-alternatives --display cyfmac43455-sdio.bin > "$B/alternatives.txt" || true
cp -a /etc/netplan "$B/netplan"; chown -R "$U": "$H/backups_sec2"
echo "backup -> $B"

# 2. Firmware CSI + herramientas
( cd "$K" && sha256sum -c SHA256SUMS )
install -D -m 644 "$K/brcmfmac43455-sdio.bin" /usr/lib/firmware/nexmon/brcmfmac43455-sdio.bin
update-alternatives --install /usr/lib/firmware/cypress/cyfmac43455-sdio.bin cyfmac43455-sdio.bin /usr/lib/firmware/nexmon/brcmfmac43455-sdio.bin 30
update-alternatives --set cyfmac43455-sdio.bin /usr/lib/firmware/nexmon/brcmfmac43455-sdio.bin
install -m 755 "$K/nexutil" "$K/makecsiparams" /usr/local/bin/

# 3. wlan0 fuera de NetworkManager (para CSI)
printf '[keyfile]\nunmanaged-devices=interface-name:wlan0;interface-name:wlan1\n' > /etc/NetworkManager/conf.d/99-sec2-unmanaged.conf
nmcli dev set wlan0 managed no || true

# 4. batman-adv al arranque
echo batman-adv > /etc/modules-load.d/batman-adv.conf
modprobe batman-adv

# 5. eth0 con IP fija hacia el portátil (ICS de Windows = 192.168.137.1). Se aplica al reiniciar.
P=$(nmcli -t -f NAME,TYPE con show | awk -F: '$2=="802-3-ethernet"{print $1; exit}')
nmcli con modify "$P" ipv4.method manual ipv4.addresses "$ETH_IP/24" ipv4.gateway 192.168.137.1 \
  ipv4.dns "192.168.137.1 1.1.1.1" ipv4.ignore-auto-dns yes connection.autoconnect yes
echo "perfil '$P' -> $ETH_IP/24 (activo tras reiniciar)"

# 6. Mesh preparado (sin activar)
mkdir -p "$H/sec2_mesh"; cp -a "$K/sec2_mesh/." "$H/sec2_mesh/"
sed -i "s#^BAT_IP=.*#BAT_IP=$BAT_IP        # IP de este nodo en el mesh#" "$H/sec2_mesh/mesh.conf"
chown -R "$U": "$H/sec2_mesh"

# 7. Recargar driver (solo afecta a wlan0) y comprobar
modprobe -r brcmfmac_cyw brcmfmac; sleep 1; modprobe brcmfmac; sleep 4
dmesg | grep brcmf_c_preinit_dcmds | tail -1
echo "OK. Reinicia para aplicar la IP de eth0. Mesh: bash ~/sec2_mesh/activar.sh"
