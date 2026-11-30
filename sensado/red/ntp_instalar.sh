#!/bin/bash
# Instala chrony SIN internet y lo configura como servidor (AP) o cliente (nodo) de la red tfg-star (#5).
# Uso: sudo bash ntp_instalar.sh ap|nodo [carpeta_con_debs]
#   carpeta_con_debs: por defecto ~/kit/debs (copiar antes desde el repo: scp -r kit/debs secN:~/kit/)
# Al instalar chrony, dpkg retira systemd-timesyncd (son incompatibles).
# Deshacer: sudo cp /etc/chrony/chrony.conf.orig /etc/chrony/chrony.conf && sudo systemctl restart chrony
set -e
ROL=$1; D=$(dirname "$(readlink -f "$0")")
DEBS=${2:-$(getent passwd "${SUDO_USER:-$USER}" | cut -d: -f6)/kit/debs}
case "$ROL" in ap|nodo) ;; *) echo "Uso: sudo bash $0 ap|nodo [carpeta_con_debs]"; exit 1;; esac
[ "$(id -u)" -eq 0 ] || { echo "Ejecutar con sudo"; exit 1; }
[ -f "$D/chrony_$ROL.conf" ] || { echo "Falta $D/chrony_$ROL.conf"; exit 1; }

if ! command -v chronyd >/dev/null; then
    [ -f "$DEBS/SHA256SUMS" ] || { echo "Falta $DEBS/SHA256SUMS (copiar kit/debs del repo)"; exit 1; }
    (cd "$DEBS" && sha256sum -c SHA256SUMS)
    # apt (no dpkg -i) para que retire systemd-timesyncd; el usuario _apt no lee /home: copiar a un temporal
    T=$(mktemp -d); cp "$DEBS"/chrony_*_arm64.deb "$T"/; chmod 755 "$T"; chmod 644 "$T"/*.deb
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "$T"/chrony_*_arm64.deb
    rm -rf "$T"
fi

[ -f /etc/chrony/chrony.conf.orig ] || cp /etc/chrony/chrony.conf /etc/chrony/chrony.conf.orig
install -m 644 "$D/chrony_$ROL.conf" /etc/chrony/chrony.conf
systemctl enable chrony >/dev/null 2>&1
systemctl restart chrony
sleep 2
echo "chrony configurado como '$ROL'"
chronyc -n sources || true
