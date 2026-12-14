# Proyecto SEC — red WiFi de Raspberry Pi con sensado CSI

> **Nota de reorganización (30/11/2026, repo git):** las rutas de este documento son las de la carpeta original. Ahora `INFORME_estrella_CSI.md` y `SEC2_documentacion.md` están en `docs/`; el PDF, en `docs/obsoleto/`; `diag_SEC1/` y `diag_SEC2/`, en `diag/SEC1/` y `diag/SEC2/`; `sec2_kit.tar.gz` está extraído en `kit/sec2_kit/`; y `csi_reader.py` está en `kit/sec2_kit/csi_reader.py`. Las rutas `~/...` se refieren a las placas y no cambian.

## Coordinación entre agentes (repo compartido)

Este repositorio (`Fiestras17/sec-wifi-rpi`) lo usan dos personas, cada una con su propio Claude Code. Para no pisarse:

- **Antes de empezar:** `git pull` en `main` y revisar las issues abiertas y los PR pendientes.
- **Reservar el trabajo:** quien empiece una issue se la asigna (`gh issue edit <n> --add-assignee @me`) o deja un comentario. No trabajar en una issue asignada a la otra persona.
- **Una rama por issue**, nombrada `<n>-descripcion-corta` (p. ej. `1-csi-matrix`), y **PR hacia `main`** que cite la issue (`Closes #1`). **Nunca hacer push directo a `main`.** Fusiona el PR la otra persona, o la misma con el visto bueno de la otra.
- **Commits** en español, en imperativo y citando la issue: `Añade decodificador de csi_matrix.py (#1)`. Hacer commit y push solo con el visto bueno de la persona a la que asiste el agente.
- **Placas:** solo una persona y su agente trabajan en cada placa a la vez. Avisar en la issue antes de tocar SEC1 o SEC2 (reinicios, firmware, AP o cliente). Los resultados van a `diag/SECx/` con la numeración de las placas (el siguiente libre: 16 en SEC1, 18 en SEC2, 06 en SEC3 y 06 en SEC4).
- **Código de las placas:** la fuente es `sensado/` en el repo. Al cambiar un script, copiarlo a `~/sensado/` de la placa (y viceversa si se edita allí) en el mismo PR.
- **Finales de línea:** `.gitattributes` fuerza LF en `.sh` y `.py`; en Windows no hace falta `sed -i 's/\r$//'` con los ficheros del repo.
- **Secretos:** nunca en el repo (ver `.gitignore`). `psk.txt`, contraseñas y claves SSH se quedan en las placas o en cada PC.
- **Documentación:** al cerrar una tarea, actualizar `HANDOFF.md` §5 y §8 (estado y próximos pasos) y, si cambia el estado de las placas, este fichero.

## Objetivo

Red WiFi de **4 Raspberry Pi 4B**. Cada nodo mide el canal con **CSI** (nexmon_csi en el chip interno BCM43455c0, `wlan0`) para **cambiar de canal de forma adaptativa** la red entre nodos, que va por un dongle USB con batman-adv encima (idea inicial: 802.11s en 5 GHz).

Nodo de referencia ya montado: **SEC2**. El resto de nodos se replican a partir de él.

## Documentación existente (leer antes de repetir trabajo)

- `SEC2_documentacion.md` (esta carpeta): documento principal. Incluye configuración, uso diario, guía de nexmon y batman, réplica en otros nodos, eduroam, historial y evaluación del Tenda. **Actualizar siempre este fichero**, no la copia online (https://claude.ai/artifact/5L6FPxusaneZP6K8Xmk3mC), que es una instantánea del 10/11.
- `SEC2_documentacion.pdf`: exportación del 10/11, **desactualizada**.
- `sec2_kit.tar.gz`: kit de réplica (firmware CSI, nexutil, makecsiparams, csi_reader.py, scripts del mesh IBSS antiguo, `instalar_nodo.sh`). Es anterior al cambio de dongle: su parte de mesh es para IBSS en `wlan1`.
- `csi_reader.py`: lector de CSI en tiempo real (modo promiscuo; corrige paquetes con `n=65`).
- En SEC2: `~/diag/INFORME.md` (informe de compatibilidad del Tenda U11, 18/11) y diagnósticos numerados `~/diag/01_…` a `11_…`.

## Red en estrella + CSI (desde el 19/11) — LEER PRIMERO

- Estado, datos de las pruebas y guía de despliegue manual en **`INFORME_estrella_CSI.md`** (esta carpeta). Copias: código en `sensado/`, pcaps en `sensado/capturas/` y diagnósticos en `diag_SEC1/` y `diag_SEC2/`.
- ⚠️ **Desde el 15/12: SEC3 = punto de acceso `tfg-star`** (con el Archer T2U, `mt76x0u`; único dongle WiFi de SEC3 ahora) **y SEC1 = cliente** (sin confirmar todavía: SEC1 lleva toda la sesión inalcanzable por Ethernet). El resto de esta línea describe el reparto anterior (histórico, ya no vigente): SEC1 = punto de acceso `tfg-star` (Tenda `wtenda` 02:00:00:00:00:01, 10.20.0.1, canal 36/20, driver kilam994 MCU0). **SEC2** = cliente (`wtenda` 02:00:00:00:00:02, 10.20.0.20 por DHCP, driver legacy-mcu1). nexmon_csi en el `wlan0` de los dos. **SEC3 y SEC4** (desde el 01/12) están preparadas como clientes igual que SEC2 (`wtenda` :03 y :04), pero aún sin probar contra el AP: ver «SEC3 y SEC4» más abajo.
- Scripts en `~/sensado/{red,csi}` de cada nodo. **Nada es persistente:** tras arrancar hay que lanzar `ap_up.sh`, `sta_up.sh` y `csi_setup.sh`. Si una placa tiene la mesh antigua (`batman.service`, IBSS `mesh-net` en `wlan0`, canal 1), la CSI sale vacía: `sudo bash ~/sensado/red/mesh_off.sh` una vez por placa (#19).
- Desde el 01/12 el PC del usuario tiene **dos adaptadores USB-Ethernet**: `Ethernet` (conexión compartida de Windows, 192.168.137.1, con internet) y `Ethernet 3` (IP fija 192.168.138.1, sin internet). Windows solo comparte internet hacia un adaptador. Con SEC2 en el cable se llega a SEC1 por `ssh sec1w` (ProxyJump por la WiFi; SEC1 no tiene internet por esa vía).
- El reloj de SEC1 se desvía sin NTP: sincronizarlo con SEC2 antes de las capturas conjuntas.
- SEC1: `ssh proyecto@SEC1.local` (clave `id_ed25519_sec1`), copias de seguridad en `~/backups_sec1/`, siguiente diagnóstico `~/diag/16_…`.

## Acceso a SEC2

- `ssh proyecto@SEC2.local` (resuelve a 192.168.137.2, IP fija de `eth0`). Entra sin contraseña gracias a `C:\Users\enriq\.ssh\config`, que usa la clave `~/.ssh/id_ed25519_sec2`.
- Internet: por `eth0`, a través de la conexión compartida (ICS) de Windows de `Wi-Fi` hacia `Ethernet 3` (portátil = 192.168.137.1). **Se cae a veces** (por ejemplo, al reiniciar el portátil). Síntoma: ping a 1.1.1.1 con 100 % de pérdida. Arreglo: el usuario ejecuta como administrador el script de ICS de `SEC2_documentacion.md` («Replicar…», paso 1). Claude no lo ejecuta.
- **sudo pide contraseña**, y Claude no la escribe nunca. Opciones:
  1. El usuario ejecuta `ssh -t proyecto@SEC2.local sudo -v`; durante unos minutos `sudo -n` funciona desde Claude.
  2. Claude deja un script en `~/diag/run_<algo>.sh` que empieza con `sudo -v` y guarda su salida en `~/diag/NN_….txt`; el usuario lo lanza con `ssh -t proyecto@SEC2.local bash ~/diag/run_<algo>.sh` y Claude lee la salida.
- Desde PowerShell, las comillas en `ssh "..."` se rompen con `$`, `%` y `"`: escribir un `.sh` en el scratchpad, subirlo con `scp`, pasarlo por `sed -i 's/\r$//'` y ejecutar `bash`.

## Estado actual de SEC2 (19/11/2026)

**Sistema:** Raspberry Pi 4B, Debian 13 (Trixie) aarch64, **kernel 6.18.50+rpt-rpi-v8**.

- El instalador de `legacy-mcu1` instaló el kernel 6.18.60 y lo puso como kernel de arranque. Se restauró el 6.18.50 en `/boot/firmware/kernel8.img` e `initramfs8` (backup del 6.18.60 en `~/backups_sec2/boot_20261118_192237`). El reinicio de comprobación se hizo el 18/11 a las 19:28 y arranca 6.18.50 (ver `~/diag/11_reinicio_final.txt`).
- **apt-mark hold:** `linux-image-rpi-v8`, `linux-headers-rpi-v8`, `linux-image-rpi-2712`, `linux-headers-rpi-2712`, `linux-image-6.18.60+rpt-rpi-v8`, `linux-image-6.18.60+rpt-rpi-2712`.
- **Pendiente:** decidir si se desinstalan los paquetes del 6.18.60 (siguen instalados; `raspi-firmware` podría volver a ponerlo como kernel de arranque). Requiere confirmación.

**wlan0 — nexmon CSI (no tocar):**
- Firmware `7.45.189 (nexmon.org/csi)` en `/usr/lib/firmware/nexmon/brcmfmac43455-sdio.bin`, activo con `update-alternatives` (`cyfmac43455-sdio.bin`, modo manual). Driver brcmfmac de serie.
- Firmware original en `~/backups_sec2/20261110_175914/`.
- `nexutil` y `makecsiparams` en `/usr/local/bin`; código y toolchain en `~/nexmon`.
- Uso: `ip link set wlan0 up`, `iw dev wlan0 set power_save off`, `nexutil -Iwlan0 -s500 -b -l34 -v$(makecsiparams -c <canal>/20 -C 1 -N 1 [-m MAC])`, y luego `sudo python3 ~/csi_reader.py wlan0` o `tcpdump dst port 5500`. El filtro se pierde al reiniciar.
- Sin modo monitor (el firmware CSI no lo trae). `nexutil -k6/20` va sin espacio; `nexutil -w` se cuelga.

**Dongle USB — Tenda U11 (AIC8800D80, revisión MCU1: `chip_id=7, chip_mcu_id=1`):**
- Driver **shenmintao/aic8800d80, rama `legacy-mcu1` (630f4eb)** por DKMS: `aic8800/1.0.0`, módulos `aic8800_fdrv`, `aic_load_fw` y `aic_zlp_quirk` en `/updates/dkms`. Código en `~/src/aic8800d80-legacy-mcu1`; también clonados `~/src/aic8800d80-linux-driver` (kilam994) y `~/src/aic8800d80-shenmintao` (main).
- Firmware MCU1 «zh Dec 29 2023» en `/lib/firmware/aic8800*`. El MCU0 de kilam994 (Dec 2025) está en `/var/backups/aic8800-firmware-install-20261118-190007`.
- Reglas udev: `/etc/udev/rules.d/aic.rules` (legacy) y `/usr/lib/udev/rules.d/aic.rules` (kilam). Expulsan el disco virtual `a69c:5723`; el `eject` da errores, pero el cambio de modo se produce. Si se queda como «Aic MSC», reenchufar. También `/etc/usb_modeswitch.d/1111:1111`.
- **Desde el 19/11: Tenda nuevo (MCU1, USB `a69c:8d81`, MAC del chip `e8:65:d4:d6:04:28`) y regla `10-wtenda.link` → `wtenda`, MAC 02:00:00:00:00:02.** El antiguo Tenda (`…04:18`) está en SEC1. Lo que sigue es histórico: `/etc/systemd/network/10-wmesh.link` (retirada a `~/backups_sec2/wtenda_*`): `[Match] Driver=usb` + `Type=wlan`, `[Link] Name=wmesh`, `MACAddress=02:00:00:00:00:01`. `Driver=aic8800_fdrv` NO coincide, porque la interfaz cuelga del dispositivo USB, cuyo driver es el genérico `usb`. MAC real del chip: `e8:65:d4:d6:04:18` (estable).
- MTU máxima 1500 (batman tendría que fragmentar o poner `bat0` a 1468).

**NetworkManager:** `/etc/NetworkManager/conf.d/99-sec2-unmanaged.conf` con `unmanaged-devices=interface-name:wlan0;interface-name:wlan1;interface-name:wmesh;interface-name:wtenda` (con `wtenda` desde el 19/11). **Un único fichero:** dos ficheros con la misma clave se pisan (pasó el 10/11). `eth0` = perfil `netplan-eth0`, manual, 192.168.137.2/24, puerta de enlace y DNS 192.168.137.1.

**Mesh:**
- `sec2-mesh.service` (IBSS `sec-mesh` en el canal 6 sobre `wlan1` del TP-Link, `bat0` 10.0.0.1/24) **deshabilitado** el 18/11. Ficheros conservados: `/etc/sec2-mesh/mesh.conf`, `/usr/local/sbin/sec2-mesh-{up,down,channel}`, `~/sec2_mesh/`.
- `batman-adv` se carga al arrancar (`/etc/modules-load.d/batman-adv.conf`). Ahora mismo no hay `bat0` configurado.

**Alimentación:** con la fuente antigua había subtensión (16 avisos). Con la nueva, `throttled=0x0`. Revisar `vcgencmd get_throttled` si el dongle falla.

## SEC3 y SEC4 (01/12/2026)

Imagen nueva (Debian 13, **kernel 6.18.60**, más nuevo que el 6.18.50 de SEC1/SEC2), configuradas como SEC2 salvo la conexión a `tfg-star` (falta `psk.txt` y probar `sta_up.sh` contra SEC1). Estado en la issue #12.

| | SEC3 | SEC4 |
| --- | --- | --- |
| Acceso | `ssh SEC3` → **192.168.137.3** (adaptador `Ethernet`, con internet) | `ssh SEC4` → **192.168.138.4** (adaptador `Ethernet 3`, sin internet). También tiene 192.168.137.4 si se conecta al adaptador `Ethernet` |
| `eth0` | Perfil NM `eth0-sec`, IP fija, puerta de enlace 192.168.137.1 (métrica 700) | Perfil NM `eth0-sec` con las dos IP |
| Dongle | TP-Link `2357:0138`, `rtw88_8822bu` (kernel) | TP-Link Archer T2U, MT7610U `148f:761a`, `mt76x0u` (kernel); anuncia también `mesh point` y `channel_switch` |
| `wtenda` | MAC 02:00:00:00:00:03 | MAC 02:00:00:00:00:04 |
| nexmon | 7.45.189 en `wlan0` (original 7.45.286 en `~/backups_sec3/firmware_*`) | Ídem (`~/backups_sec4/firmware_*`) |
| Alimentación | `throttled=0x0` | ⚠️ **`throttled=0x50000`** (ha habido falta de tensión): cambiar la fuente |

- La regla `/etc/systemd/network/10-wtenda.link` de SEC3/SEC4 es `Type=wlan` + `Property=ID_BUS=usb`, válida para cualquier WiFi USB. En SEC1/SEC2 es `Driver=usb`, que solo encaja con el Tenda (con `rtw88`/`mt76` el driver de la interfaz no es `usb`).
- `wlan0` y `wtenda` fuera de NetworkManager (`/etc/NetworkManager/conf.d/99-sec-unmanaged.conf`). Kernel retenido con `apt-mark hold`. chrony como nodo; en casa se añadió `time.cloudflare.com` en caliente (no persiste); SEC4 sin internet no tiene fuente de hora.
- Instalados `iperf3`, `tcpdump`, `~/sensado/venv` (scipy, matplotlib, CSIKit, nexcsi) y `~/sensado/{csi,red}` del repo (con el `captura.sh` y `csi_espectrograma.py` del #23). Sin `hostapd`/`dnsmasq` (son clientes).
- Pruebas de CSI contra el router de casa (canal 4/20, `6c:4f:89:67:91:71`): por separado, SEC3 731 y SEC4 1351 tramas en 15 s; **simultánea** (30 s, ping solo desde SEC3), 2966 y 2924 tramas, de ellas **2878 la misma trama en las dos** (97–98 %). El reloj de SEC4 (sin fuente de hora) iba 77 ms por detrás. Ver `docs/resultados/R3_sec3_sec4_20261201/`.
- Copias de seguridad en `~/backups_sec3/` y `~/backups_sec4/`; diagnósticos en `~/diag/` (siguiente libre: 06 en ambas).

## Hardware disponible

| Equipo | Cant. | Estado |
| --- | --- | --- |
| Raspberry Pi 4B | 4 | SEC1 y SEC2 configuradas (estrella + CSI); SEC3 y SEC4 preparadas como clientes (01/12) |
| Tenda U11 (AIC8800D80) | 2 | Uno en cada nodo. **Como AP (SEC1): estable** (5 min sin errores; 48–67 Mbit/s). Como cliente (managed): OK, escanea 2,4/5 GHz. **Mesh point: el firmware se cuelga** en `mesh join` con los firmwares MCU0 y MCU1, en 5 y 2,4 GHz. **Sin IBSS.** AP y monitor anunciados, **sin probar** |
| TP-Link USB `2357:0138` (driver rtw88_8822bu) | 1 | En SEC3 como `wtenda`. IBSS funcionó con batman en SEC2; no soporta 802.11s |
| TP-Link Archer T2U (MT7610U, mt76x0u) | 1 | En SEC4 como `wtenda`. Anuncia mesh point y channel_switch (sin probar) |

Para 802.11s: buscar un dongle con driver mac80211 probado en mesh (por ejemplo mt7612u / mt7921au / ath9k_htc) y **probar de verdad `iw … mesh join`**: que `iw phy` anuncie `mesh point` no basta.

## Reglas fijas

- **No tocar `eth0`** (es la vía SSH), **ni `/boot`, ni el kernel**, ni el driver, firmware o configuración de `wlan0` (nexmon).
- **Pedir confirmación antes de:** reiniciar, cambiar firmwares, instalar o desinstalar drivers, borrar cualquier fichero, y cualquier comando que pueda cortar `eth0` o la sesión SSH. Tras un reinicio, esperar a que SSH vuelva a responder antes de seguir.
- **Leer los scripts de instalación antes de ejecutarlos** y contar qué hacen. Ojo con `udevadm trigger` sin filtro y con instaladores que actualizan metapaquetes del kernel. Después de instalar, revisar `/boot/firmware/kernel8.img`.
- Copias de seguridad en `~/backups_sec2/<nombre>_<AAAAMMDD_HHMMSS>/` antes de cambiar ficheros del sistema.
- Diagnósticos en `~/diag/` con nombres numerados (`NN_descripcion.txt`); el siguiente número libre es el 18 en SEC2 y el 16 en SEC1.
- Comandos remotos con `|`, `"`, `$` o regex: siempre en un `.sh` subido con `scp` (en línea desde PowerShell se ejecutan trozos sueltos en la Pi).
- No desactivar servicios del sistema salvo lo imprescindible, y avisando.
- Trabajar por tareas: al acabar cada una, resumir y esperar al usuario.
- Para cambios grandes, actualizar `SEC2_documentacion.md` (esta carpeta).
