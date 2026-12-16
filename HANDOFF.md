# HANDOFF — Proyecto SEC: red WiFi de Raspberry Pi con sensado CSI

> **Nota de reorganización (30/11/2026, repo git):** las rutas de este documento son las de la carpeta original. Ahora `INFORME_estrella_CSI.md` y `SEC2_documentacion.md` están en `docs/`; el PDF, en `docs/obsoleto/`; `diag_SEC1/` y `diag_SEC2/`, en `diag/SEC1/` y `diag/SEC2/`; `sec2_kit.tar.gz` está extraído en `kit/sec2_kit/`; y `csi_reader.py` está en `kit/sec2_kit/csi_reader.py`. Las rutas `~/...` se refieren a las placas y no cambian.

Fecha del traspaso: 30/11/2026 · Último trabajo en las placas: 19/11/2026 (después se apagaron por temperatura y no se han vuelto a tocar).
Documentos que hay que leer después de este: `CLAUDE.md`, `INFORME_estrella_CSI.md` (resultados + guía de despliegue manual) y `SEC2_documentacion.md` (nexmon, batman e historial hasta el 18/11).

## 1. Resumen del proyecto
Red WiFi de Raspberry Pi 4B (objetivo final: 4 nodos). Cada nodo mide el canal con **CSI** usando **nexmon_csi** en el chip WiFi interno (BCM43455c0, `wlan0`), con la idea de **cambiar de canal de forma adaptativa** la red entre nodos, que va por un dongle USB (Tenda U11). La mesh 802.11s/IBSS se abandonó porque el Tenda no la soporta. Ahora hay una **red en estrella**, y cada uno extrae la CSI del otro. Lo que falta está en la hoja de ruta R1–R7 (§8 y las issues con la etiqueta `hoja-de-ruta`).

> **⚠️ Roles cambiados el 15/12/2026: ahora SEC3 = punto de acceso (`tfg-star`) y SEC1 = cliente.** El resto de este documento, salvo que se diga lo contrario, describe la configuración anterior (SEC1 = AP, SEC2 = cliente) y queda como historial. Detalle del cambio y por qué, en §8 (R5, sesión del 15/12).

## 2. Stack técnico

| Componente | Versión / detalle | Dónde |
| --- | --- | --- |
| Hardware | 2 × Raspberry Pi 4B (SEC1, SEC2) + 2 × Tenda U11 (AIC8800D80); hay 2 Pi más sin configurar | — |
| SO | Debian 13 (trixie) aarch64, **kernel 6.18.50+rpt-rpi-v8** (retenido con `apt-mark hold`) | las dos Pi |
| Firmware CSI | nexmon_csi **7.45.189** (`nexmon.org/csi: -3`), compilado en SEC2 el 10/11 | `/usr/lib/firmware/nexmon/brcmfmac43455-sdio.bin` mediante `update-alternatives` |
| Herramientas CSI | `nexutil`, `makecsiparams` | `/usr/local/bin` |
| Driver Tenda (SEC1) | kilam994/aic8800d80-linux-driver (commit 65f74cc), DKMS `aic8800/1.0.0`, firmware MCU0 | `~/src/aic8800d80-linux-driver` |
| Driver Tenda (SEC2) | shenmintao/aic8800d80 rama `legacy-mcu1` (630f4eb), DKMS `aic8800/1.0.0`, firmware MCU1 «zh Dec 29 2023» | `~/src/aic8800d80-legacy-mcu1` |
| Red | hostapd 2:2.10-24+rpt3, dnsmasq 2.91, wpa_supplicant (del sistema), dhcpcd 10.1.0, iperf3 3.18, tcpdump 4.99.5 | paquetes apt |
| Python (Pi) | Python 3.13.5; numpy 2.2.4 (sistema); en el venv `~/sensado/venv`: scipy 1.18.1, matplotlib 3.11.2, CSIKit 2.5, nexcsi 0.5.2 (`--no-deps`) | las dos Pi |
| Python (PC) | **[POR CONFIRMAR]** No hay venv en el PC del proyecto; versión de Python en Windows sin comprobar | — |
| PC de control | Windows 11, PowerShell 5.1, OpenSSH, git (repo `Fiestras17/sec-wifi-rpi`) | — |

## 3. Montar el entorno

### 3.1 Entorno virtual en el PC (analizar pcaps sin las placas)
El análisis (#1 `csi_matrix.py`, #14 espectrograma) puede desarrollarse en el PC con los pcaps de `sensado/capturas/`. No existe `requirements.txt`; estos son los paquetes que funcionaron en la Pi:
```powershell
cd "<carpeta del proyecto>"
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install numpy scipy matplotlib
pip install --no-deps nexcsi==0.5.2 CSIKit==2.5   # nexcsi exige numpy<2 en sus metadatos, pero funciona con numpy 2.x
python sensado\csi\pcap_resumen.py sensado\capturas\prueba60_SEC2.pcap 60
```
Resultado esperado: `tramas CSI 4293 en 60.0 s (71.5/s)`, con el emisor `02:00:00:00:00:01`.
Probado solo en la Pi, no en Windows **[POR CONFIRMAR]**. Si `pip install --no-deps` se salta alguna dependencia que CSIKit necesite al importarlo, instalarla aparte.

### 3.2 Acceso a las placas desde el PC
1. Conectar la placa por Ethernet al PC y activar la conexión compartida (ICS) de Windows de `Wi-Fi` hacia el adaptador de cable. Hay un script en `SEC2_documentacion.md`, sección «Replicar la configuración…», paso 1; se ejecuta como administrador y hay que cambiar `Ethernet 3` por el nombre del adaptador. El PC queda en 192.168.137.1.
2. Claves SSH (no están en la carpeta; generar las propias): `ssh-keygen -t ed25519 -f $env:USERPROFILE\.ssh\id_ed25519_sec1` (lo mismo para `_sec2`) y copiar la pública con:
   ```powershell
   type $env:USERPROFILE\.ssh\id_ed25519_sec1.pub | ssh proyecto@SEC1.local "mkdir -p ~/.ssh; chmod 700 ~/.ssh; cat >> ~/.ssh/authorized_keys; chmod 600 ~/.ssh/authorized_keys"
   ```
3. `~/.ssh/config` usado en el PC original:
   ```
   Host SEC2.local SEC2 192.168.137.2
       User proyecto
       IdentityFile ~/.ssh/id_ed25519_sec2
       IdentitiesOnly yes
   Host SEC1.local SEC1
       User proyecto
       IdentityFile ~/.ssh/id_ed25519_sec1
       IdentitiesOnly yes
   Host sec1w
       HostName 10.20.0.1
       User proyecto
       ProxyJump proyecto@SEC2.local
       IdentityFile ~/.ssh/id_ed25519_sec1
       IdentitiesOnly yes
   ```
   `sec1w` llega a SEC1 a través de SEC2 por la WiFi `tfg-star`. Solo funciona con el AP y el cliente levantados.
4. Direcciones: SEC2 tiene IP fija 192.168.137.2 en `eth0`; SEC1 coge IP por DHCP del ICS (el 19/11 era 192.168.137.176). Usuario en las dos: `proyecto`.

### 3.3 Variables de entorno y secretos
- El proyecto **no usa variables de entorno** ni `.env`.
- Secretos, que **no están** en esta carpeta:
  - Contraseña de `proyecto` en cada Pi (sudo la pide siempre). La tiene el equipo.
  - Contraseña WPA2 de `tfg-star`: fichero `~/sensado/red/psk.txt` (permisos 600) en SEC1 y SEC2, generada al azar el 19/11; la misma en las dos placas. Si se cambia, hay que cambiarla en las dos.
  - Claves SSH privadas (`~/.ssh/id_ed25519_sec{1,2}`): solo en el PC original.

### 3.4 Ejecutar y probar (en las placas)
Secuencia completa en `INFORME_estrella_CSI.md` → «Guía de despliegue a mano». Resumen:
```bash
# SEC1 (punto de acceso)
sudo bash ~/sensado/red/ap_up.sh 36
sudo bash ~/sensado/csi/csi_setup.sh 02:00:00:00:00:02 36/20
# SEC2 (cliente)
sudo bash ~/sensado/red/sta_up.sh            # → wtenda 10.20.0.20/24
sudo bash ~/sensado/csi/csi_setup.sh 02:00:00:00:00:01 36/20
# Prueba: iperf3 -s en SEC1; en SEC2:
iperf3 -c 10.20.0.1 -t 10; iperf3 -c 10.20.0.1 -t 10 -R; ping -c 100 -i 0.5 10.20.0.1
# Captura sincronizada (mismo epoch en las dos placas; SEC2 genera el ping)
sudo bash ~/sensado/csi/captura.sh <nombre> 60 $(date -d "HH:MM:SS" +%s) [10.20.0.1]
~/sensado/venv/bin/python ~/sensado/csi/pcap_resumen.py ~/sensado/capturas/<nombre>_SEC2.pcap
```
No hay tests automáticos. La validación consiste en las métricas de `pcap_resumen.py` y en comparar con nexcsi (`~/diag/cmp_dec.py` en SEC2).

## 4. Estructura del repositorio (carpeta del PC)

| Ruta | Contenido |
| --- | --- |
| `CLAUDE.md` | Instrucciones para Claude Code: estado de los nodos, acceso, reglas fijas |
| `HANDOFF.md` | Este documento |
| `INFORME_estrella_CSI.md` | Informe de la red en estrella + CSI (19/11): datos reales, incidencias, pendiente y guía manual |
| `SEC2_documentacion.md` | Documento principal hasta el 18/11: nexmon, batman, réplica, eduroam, evaluación del Tenda. **No incluye todavía la red en estrella** |
| `SEC2_documentacion.pdf` | Exportación del 10/11, **obsoleta** |
| `sec2_kit.tar.gz` | Kit de réplica: firmware CSI ya compilado, `nexutil`, `makecsiparams`, `csi_reader.py`, scripts IBSS antiguos, `instalar_nodo.sh`. La parte de firmware sigue siendo válida (se usó en SEC1); **no ejecutar `instalar_nodo.sh` entero** (toca netplan y monta IBSS) |
| `csi_reader.py` | Lector de CSI en tiempo real (texto) |
| `sensado/red/` | `ap_up.sh`, `ap_down.sh`, `sta_up.sh`, `sta_down.sh`: copia de `~/sensado/red/` de las placas (sin `psk.txt`) |
| `sensado/csi/` | `csi_setup.sh`, `captura.sh`, `pcap_resumen.py`: copia de `~/sensado/csi/` |
| `sensado/capturas/` | `prueba60_SEC1.pcap`, `prueba60_SEC2.pcap` (60 s, 19/11) + logs de ping y tcpdump |
| `sensado/evaluacion_librerias.md` | Comparativa de CSIKit, nexcsi, WiFiEye/WirelessEye y csi_collector |
| `diag_SEC1/`, `diag_SEC2/` | Copia de los diagnósticos numerados `~/diag/NN_*.txt` de cada placa (19/11) |

En las placas, además: `~/sensado/venv`, `~/sensado/wheelhouse` (wheels para instalar sin internet, 71 MB), `~/src/` (drivers, nexmon_csi, WirelessEye, csi_collector), `~/backups_sec{1,2}/` y `~/diag/`. En SEC2: `~/nexmon` (toolchain), `~/diag/INFORME.md` (Tenda vs mesh).

## 5. Estado actual

**Hecho**
- SEC1 configurada desde cero: SSH por clave, driver del Tenda (kilam994/MCU0), `wtenda` con MAC 02:00:00:00:00:01, nexmon desde el kit (con copia del firmware original en `~/backups_sec1/firmware_*`).
- AP `tfg-star` en SEC1: canal 36, 20 MHz, WPA2, DHCP 10.20.0.0/24; 5 minutos estable, sin errores en `dmesg`.
- Cliente en SEC2 con Tenda nuevo (MCU1): VHT-MCS 8, RSSI −39 a −50 dBm, ping 0 % de pérdidas, iperf3 47,8 Mbit/s (SEC2→SEC1) y 67,0 Mbit/s (SEC1→SEC2).
- CSI en los dos `wlan0` filtrando por la MAC del otro Tenda; 64 subportadoras con RSSI por trama.
- Captura sincronizada de 60 s: 61,6 tramas/s en SEC1 y 71,5/s en SEC2, sin huecos > 100 ms.
- Evaluación de librerías; venv instalado en las dos Pi.
- `INFORME_estrella_CSI.md` y `CLAUDE.md` actualizados.
- **01/12: SEC3 y SEC4 preparadas como clientes** (R3, #12): kernel 6.18.60 retenido, nexmon en `wlan0`, `wtenda` :03 (TP-Link `rtw88_8822bu`) y :04 (Archer T2U `mt76x0u`), chrony, venv y scripts. CSI probada contra el router de casa en las dos (731 y 1351 tramas en 15 s). Acceso en paralelo por dos adaptadores USB-Ethernet: SEC3 192.168.137.3 (con internet) y SEC4 192.168.138.4 (solo SSH). Detalles en `CLAUDE.md`, «SEC3 y SEC4».
- 01/12: R1 (40/80 MHz) y R2 (tono con el ADALM-Pluto) avanzados en los PR #23 y #24.

**En curso**
- R3 (#12): falta copiar `psk.txt` a SEC3/SEC4 y probar `sta_up.sh` contra el AP de SEC1 (y la hora con chrony). SEC4 ha tenido falta de tensión (`throttled=0x50000`): cambiar su fuente.

**Pendiente**
- Hoja de ruta R1–R7: ver §8.
- #1: `csi_matrix.py` (tarea de apoyo).
- #2: experimento con los nodos quietos y con movimiento (fuera de la hoja de ruta, pendiente de decidir).
- `~/diag/INFORME_ESTRELLA_CSI.md` en cada nodo; actualizar `SEC2_documentacion.md` con la red en estrella.
- Configurar las Pi 3 y 4.

## 6. Decisiones técnicas clave
1. **Estrella AP/cliente en lugar de mesh 802.11s o IBSS.** El firmware del Tenda se cuelga en `mesh join` (ASSERT y desconexión USB, con los firmwares MCU0 y MCU1) y el driver no tiene IBSS. En cambio, el modo AP es estable.
2. **Driver kilam994 en SEC1, no `legacy-mcu1`.** El instalador de `legacy-mcu1` instaló el kernel 6.18.60 en SEC2 y lo puso como kernel de arranque. En SEC2 se mantiene `legacy-mcu1` porque su Tenda (MCU1) funciona con él.
3. **Canal 36/20 MHz.** No tiene no-IR en el driver self-managed (`country 00`); 20 MHz da 64 subportadoras.
4. **Nombre `wtenda` con MAC 02:00:00:00:00:0X** (X = número de nodo) mediante `.link` con `Driver=usb` + `Type=wlan`. `Driver=aic8800_fdrv` no coincide. Una MAC fija simplifica el filtro de CSI.
5. **wpa_supplicant ligado solo a `wtenda`** (`-i wtenda`, socket de control propio `/run/wpa_supplicant_wtenda`) y **nunca `pkill wpa_supplicant`**, para no tumbar el cliente. `wlan0` queda fuera de NetworkManager.
6. **Firmware nexmon del kit en SEC1, sin recompilar.** El firmware no depende del kernel; se comprobaron los SHA256.
7. **Sin la variante de mzakharo.** El firmware oficial ya incluye RSSI (byte 2) y frame control (byte 3) en la cabecera de 18 B.
8. **Decodificador propio en NumPy** (cabecera de 18 B + I/Q int16 + `fftshift`) como base. nexcsi para validación cruzada (es rápido, pero exige numpy<2) y CSIKit solo para comprobaciones (80 veces más lento y pierde tramas). **Compensación del AGC** con la fórmula de WirelessEye: `H' = H·sqrt(10^(RSSI/10)/Σ|H_k|²)`.
9. **Sin persistencia** (sin servicios systemd) a propósito durante la fase de pruebas.
10. **Captura sincronizada por epoch** (`captura.sh` espera hasta T0) y procesado posterior por MAC.
11. **Captura de todo el canal (propuesta, sin probar):** `makecsiparams` sin `-m` extrae CSI de todos los emisores y cada trama trae su MAC (`addr2`), así que se separa por emisor después. Una matriz por MAC, no una conjunta.

## 7. Problemas conocidos y workarounds

| Problema | Workaround |
| --- | --- |
| El Tenda arranca como disco `Aic MSC` (`a69c:5723`) tras instalar el driver | Reenchufar; las reglas udev lo expulsan en los arranques siguientes |
| Sin internet, SEC1 no tiene NTP; llegó a ir 771 s atrasada | `sudo date -s @$(epoch de SEC2)` antes de capturar. Pendiente: chrony en SEC2 como servidor |
| PowerShell 5.1 + `ssh host '... "a\|b" ...'` pierde las comillas internas y ejecuta en la Pi trozos sueltos como comandos (pasó 4 veces) | Todo comando remoto con `\|`, `"`, `$` o regex va en un `.sh`: `scp`, luego `sed -i 's/\r$//'` y `bash` |
| `apt` interactivo (debconf de `iperf3`) colgado en una sesión cerrada bloqueó dpkg | `echo "iperf3 iperf3/start_daemon boolean false" \| sudo debconf-set-selections` + `DEBIAN_FRONTEND=noninteractive` |
| `pip install nexcsi` intenta compilar numpy 1.x en la Pi (más de 30 min) | `pip install --no-deps nexcsi`; scipy y matplotlib con `--only-binary=:all:` |
| El instalador de kilam994 falla si se ejecuta fuera de su carpeta; su `udevadm trigger` no tiene filtro | Copiarlo dentro del repositorio como `install_sec1.sh` con `--subsystem-match=block --action=add` |
| El driver AIC no da `iw station dump` en modo cliente | Usar `iw dev wtenda link` |
| sudo pide contraseña (Claude no la escribe) | El usuario ejecuta `ssh -t <host> sudo -v` o un `~/diag/run_*.sh` que empieza por `sudo -v` |
| Solo hay un cable Ethernet en el PC del usuario | Cable en SEC2 y `ssh sec1w`. SEC1 no tiene internet por esa vía: los paquetes se descargan en SEC2 y se copian con `scp -3` |
| Las placas se calientan | Disipador o ventilador **[POR CONFIRMAR]**; vigilar `vcgencmd measure_temp` |
| RSSI asimétrico (~15 dB más en SEC1) | Sin explicar (¿antena o potencia de cada Tenda?) **[POR CONFIRMAR]** |
| El filtro de CSI, el AP y el cliente se pierden al reiniciar | Relanzar `ap_up.sh`, `sta_up.sh` y `csi_setup.sh` |
| `batman.service` (mesh antigua) mete `wlan0` en la IBSS `mesh-net` del canal 1 al arrancar: la CSI sale con 0 tramas, y además hace `killall wpa_supplicant` | `sudo bash ~/sensado/red/mesh_off.sh` una vez por placa; `csi_setup.sh` saca `wlan0` de la mesh si sigue ahí (#19) |
| SEC2 todavía tiene instalados los paquetes del kernel 6.18.60 (con hold) | Decidir si se desinstalan (requiere confirmación) |
| La numeración de `diag_SEC1` repite el 15 (`15_nexmon_estado.txt` y `15_evaluacion_librerias.md`) | Cosmético; el siguiente libre en SEC1 es el 16 y en SEC2 el 18 |

## 8. Próximos pasos: hoja de ruta (acordada el 30/11/2026)
Cada tarea es una issue con la etiqueta `hoja-de-ruta`; el responsable va en la etiqueta `resp:equipo` (lo hacen las personas), `resp:agentes` (lo hacen los agentes de Claude Code) o `resp:mixto`.

| # | Tarea | Issue | Responsable | Depende de |
| --- | --- | --- | --- | --- |
| R1 | Capturas variando canal, ancho de banda, duración y filtro (MAC concreta, varias o todo el canal) | #10 | equipo | #4 |
| R2 | Una placa + interferencia de tono continuo; ver su efecto en el espectrograma | #11 | equipo | — |
| R3 | Configurar SEC3 y SEC4 como clientes del AP, igual que SEC2 | #12 | agentes | Preparadas el 01/12; falta la prueba con SEC1 |
| R4 | Todas las placas en el AP y espectrograma del tráfico en tiempo real | #13 | mixto | #4, #12, #14 |
| R5 | Salto de canal dinámico con una placa según el RSSI, con ruido de banda ancha del ADALM-Pluto | #6 | equipo (agentes: consulta) | — |

**R5, estado al 02/12 (pausa hasta la semana que viene):**
- **El jamming por energía sí corta el enlace, pero solo si el RSSI es lo bastante bajo.** Con el AP y el cliente muy cerca (RSSI ≈ −33 dBm) ninguna interferencia del Pluto cortaba el ping, solo degradaba la CSI (visto el 01–02/12). Separando los equipos a un RSSI ≈ −54 dBm, un **tono único a máxima potencia sobre una subportadora piloto** (k=±7 o k=±21) corta el enlace por completo mientras está encendido (probado sostenido 60 s → corte de 66,7 s) y lo mantiene caído mientras dure. El ruido ancho (18 MHz) también corta, porque de paso cruza los pilotos; el ruido fuera de los pilotos y repartir la potencia en varios tonos a la vez (multitono) no cortan nada. Detalle en un informe personal (no en git), disponible si hace falta.
- **Con dos ADALM-Pluto (uno de interferencia, otro para graficar/medir el espectro), el interferente solo puede estar en una de dos posiciones**, con implicaciones distintas para la detección:
  1. **Junto al AP:** el AP deja de poder comunicarse con cualquier equipo de la red y de coordinar el tráfico (la detección es del propio AP, y afecta a todos los clientes a la vez).
  2. **Junto a un STA:** el AP debe detectar que ese STA en concreto se ha vuelto inalcanzable (fallo localizado a un enlace, el resto de clientes siguen bien).
- **Decisión confirmada:** en los dos casos, **el AP es quien decide el salto de canal**; los STA, tras un tiempo sin recibir tráfico del AP, lo buscan solos (ya implementado: `sta_up.sh` sin `freq_list` fuera de 2,4 GHz + `bss_expiration_scan_count=1`).
- **Siguiente sesión:** seguir con el código de sensado ya en SEC1 (ACS/`elige_canal.sh`, PR #26, sin fusionar); optimizar el modelo de interferencia para concentrar la energía en los pilotos en vez de repartirla; y hacer una prueba completa con la red `tfg-star` montada (SEC1 de AP, con SEC1/SEC2/SEC3/SEC4), para confirmar que corta también el enlace de producción y no solo la red de pruebas aislada de hoy.

**R5, sesión del 14/12 (jamming contra `tfg-star` real, con SEC1 como AP):**
- **Con el AP real, a −44/−50 dBm, ni el tono en un piloto ni el ruido de 20 MHz a máxima potencia cortaron el ping** (0 % de pérdidas en las dos pruebas). Motivo probable, visto en directo: la subida (STA→AP) alterna sola entre **CCK** (5,5/11 Mbit/s) y **OFDM** (MCS 4-7) en segundos; el tono en un piloto solo ataca OFDM, y ni el RSSI ni el ancho de banda explican por sí solos por qué el ruido de 20 MHz tampoco bastó aquí (en la red de pruebas aislada del 02/12 sí cortaba a RSSI parecido). **Pendiente de repetir** con más cuidado (confirmar RSSI y modulación de subida en el instante exacto de la prueba) y, si hace falta, probar el barrido rápido a todo el canal.
- **SEC1 se reinició solo dos veces** durante las pruebas (no fue el cable, `uptime -s` lo confirmó: ~100 s desde el arranque). `throttled=0x0` tras el reinicio, así que no queda demostrado que fuera subtensión, pero coincide con los momentos de más consumo (AP recién levantado, Pluto a 0 dB). **Sin journal persistente** (solo en memoria), así que no se pudo ver la causa real. Para la próxima vez: `sudo mkdir -p /var/log/journal` en SEC1 (no hecho todavía, pendiente de confirmación), y evitar añadir más carga al USB (hub alimentado aparte) si se conecta un segundo Pluto.
- **Para medir la potencia real del canal, no sirve ningún dongle WiFi** (ni `wlan0`/nexmon, ni Tenda, ni rtw88, ni el mt76x0u: ninguno da el campo `noise` de `nl80211`, y el `busy time` del mt76x0u solo cuenta tramas WiFi, confirmado en diag 22c). **Un RTL-SDR tampoco sirve**: el sintonizador R820T/R820T2 llega hasta ~1,7 GHz, no alcanza los 2,4 GHz de WiFi. La solución, sin comprar nada: usar el **segundo ADALM-Pluto ("el de graficar") en RX, conectado a SEC1** (no al PC). Script: `sensado/red/sondeo_canal_pluto.py`. Da potencia en dBFS (relativa, no dBm absolutos sin calibrar), pero ve cualquier energía, no solo tramas WiFi.
- **Reconocimiento del `debugfs` de mt76 (probado el 15/12, SEC3 con el Archer T2U):** existe `/sys/kernel/debug/ieee80211/phyN/mt76/agc` (campo `avg_rssi`) y `edcca`. **No sirven**: `avg_rssi` se queda fijo en −75 tanto en un canal vacío como en uno con una red real a −55 dBm (probado con escaneo real, canal 2 vacío vs canal 9 con `DIGIFIBRA-5EB5`). Es una constante del driver, no una medida en directo. El radiotap en modo monitor sí da el RSSI de cada trama decodificada (nada nuevo: mismo problema de siempre, solo cuenta tramas). Confirma que no hay forma de medir energía con los dongles WiFi disponibles.
- **`sondeo_canal_pluto.py` probado con hardware real el 15/12** (SEC3, Archer T2U cedido a SEC3, Pluto "de graficar" conectado a SEC3 por USB): instalado sin apt (sin internet en SEC3 por fallo de la conexión compartida de Windows): `.deb` de `libiio0`, `libiio-utils`, `python3-libiio` y `libserialport0` para Debian trixie/arm64 descargados en el PC y pasados por `scp`, más el `.whl` de `pyadi-iio` (`pip install --no-deps`). Funciona: en el canal del WiFi del portátil (canal 9, con tráfico real) la lectura osciló entre −65 y −24 dBFS seg
ún la ráfaga, nada estático.
- **Nuevo: `sensado/red/espectrograma_pluto.py`** (potencia por frecuencia y tiempo, no solo una cifra). **Limitación real medida, no teórica:** el Pluto no sostiene streaming continuo a 20 MS/s por USB; cada bloque de ~52 ms de RF tarda ~0,4 s reales en llegar (unos 20-25 MB/s efectivos, igual con el backend `ip:` que con `usb:` nativo). Un espectrograma de "5 s" tarda ~38 s reales y en realidad son fotos de 52 ms cada ~0,4 s, no continuo. Primera versión además guardaba ~800 MB para 5 s a 20 MHz (una fila por ventana de FFT); corregido para promediar a 8 filas por bloque (~6 MB para 5 s). Probado en el canal 9 con la red real del portátil de fondo: PNG y `.npz` generados correctamente.

**R5, sesión del 15/12: SEC3 pasa a ser el AP, SEC1 el cliente; sensado en paralelo con el AP, probado de verdad.**
- **Cambio de roles:** el Archer T2U (único dongle WiFi de SEC3 ahora; se retiró el TP-Link `rtw88`) levanta `tfg-star` en SEC3. `psk.txt` puesto en `~/sensado/red/` de SEC3. **SEC1 no se ha podido probar como cliente**: ha estado inalcanzable por Ethernet toda la sesión (ni ping; el mismo patrón de caídas del 14/12). Pendiente confirmarlo cuando vuelva a responder.
- **Evaluación: ¿puede SEC3 hacer de AP y de sensor (el segundo Pluto) a la vez, con salto de canal por umbral de potencia?** Sí, probado con hardware real, no solo en teoría:
  - **Conviven sin problema.** El AP (`hostapd`) y el Pluto (otro dispositivo USB, en RX) no comparten nada salvo el bus USB y la CPU; 24 s de prueba en paralelo sin un solo fallo. Ojo: el `mt76x0u` transmitiendo + un segundo dispositivo USB es justo el tipo de combinación que causó los reinicios sin explicar del 14/12 en SEC1 — aquí no ha pasado, pero convendría un hub USB alimentado aparte antes de dejarlo así muchas horas seguidas.
  - **El ritmo de medida es bueno para esto:** con un buffer pequeño (`--muestras` por defecto 2^14, no los 2^20 del espectrograma) sale aproximadamente 1 medida/segundo, de sobra para decidir un salto (no hace falta reaccionar en milisegundos: la propia interferencia, una vez corta el enlace, se sostiene segundos, no hay prisa en detectarla al milisegundo).
  - **Nuevo script: `sensado/red/vigilante_canal.py`.** Lee el canal actual de `wtenda`, mide con el Pluto, y si la potencia se mantiene por encima de `--umbral` varias medidas seguidas (`--consecutivas`), salta a otro canal de una lista (`--candidatos`, round-robin) relanzando `ap_up.sh`. Probado de extremo a extremo: detecta, llama a `ap_up.sh`, el AP vuelve a subir en el canal nuevo, y el propio vigilante se resincroniza solo (dos saltos seguidos en la prueba, canal 6 → 1 → 11, sin fallos).
  - **El umbral es el punto débil, confirmado con datos, no una sospecha:** en el propio canal del AP, sin tráfico de la red y sin ninguna interferencia nuestra, la potencia ambiental saltó varias veces de un suelo de −58/−60 dBFS a picos de −33, −25 e incluso −16 dBFS (de redes vecinas reales, nada que ver con jamming). `--consecutivas` (exigir que se mantenga, no un pico suelto) ayuda, pero **un umbral fijo sin más dará falsos positivos en un entorno con WiFi alrededor** (el caso normal). Hace falta calibrar el umbral con `--dry-run` en el sitio real antes de dejarlo saltando solo, y probablemente combinarlo con la señal que ya sabemos que funciona bien (pérdida de tramas / reintentos del lado WiFi), no usar la potencia del Pluto sola.
  - **Un bug real encontrado al probarlo:** al lanzar el script con `sudo`, `~` se expande a `/root`, no a `/home/proyecto` — `ap_up.sh` no se encontraba. Corregido para resolver la ruta a partir de la carpeta del propio script, no de `~`.

**Ampliado el mismo 15/12, a petición:** ¿puede correr en segundo plano o solo invocado de vez en cuando? ¿umbral sobre la media, no sobre una medida suelta? ¿criterio de elección de canal configurable?
- **Las dos formas de desplegarlo, las dos probadas:** en segundo plano continuo (`sudo nohup python3 vigilante_canal.py ... &`, igual que `csi/seguir_canal.sh`) o periódico con la opción nueva `--una-vez` (pensado para cron/systemd timer: toma un puñado de medidas, decide, y sale — no se queda con el Pluto reservado entre llamadas). Probado: con `--una-vez`, exactamente `--ventana-promedio + --consecutivas` rondas y sale con código 1 si ha saltado, 0 si no, para poder revisar el log de cron.
- **La decisión ya no mira una medida suelta: mira la media de las últimas `--ventana-promedio` medidas**, y exige que esa media se mantenga por encima del umbral `--consecutivas` rondas. Probado: un pico suelto (p. ej. −50 dBFS entre un suelo de −60) ya no dispara nada; una racha sostenida de picos (varias redes vecinas activas seguidas) sigue pudiendo disparar — ayuda, pero no es un umbral a prueba de bombas, sigue siendo el punto débil.
- **Unidades, aviso explícito:** la medida sigue en dBFS (relativa), no dBm. No hay calibración frente a una fuente conocida. Añadida `--offset-dbm` por si en algún momento se calibra a mano (una constante que se suma a cada lectura); por defecto es 0 y todo sigue en dBFS puro. Un umbral de "−10" tal cual **no es −10 dBm reales**.
- **Criterio de elección de canal, ahora intercambiable (`--estrategia`), para estudiar la viabilidad de varios, no solo uno fijo:**
  - `lista` (la de antes): recorre los candidatos en orden, round-robin.
  - `barrido` (nueva, probada): mide con el Pluto cada canal candidato (una medida corta cada uno) y elige el más silencioso, descartando el canal actual. Probado en vivo: con candidatos 1/6/11 midió 1:−60,7, 6:−58,9, 11:−60,8 y eligió el 1 correctamente.
  - **Pendiente de estudiar, no implementado:** combinar con la ocupación de `iw survey` (`elige_canal.sh`, PR #26) para tener en cuenta también las redes WiFi vecinas, no solo la energía que ve el Pluto; y dar prioridad a algún candidato según otros criterios que decida el equipo (distancia al canal actual, históricos de qué canal ha funcionado mejor...).
- **Sigue pendiente:** probar con un cliente real asociado (SEC1, cuando responda) para medir el corte que ve el cliente, no solo que `ap_up.sh` devuelve 0.

**Calibración real, mismo 15/12 (dos capturas con `espectrograma_pluto.py`, canal 11, 30 MHz, y análisis columna a columna de los `.npz`):**
- **Encender y apagar la interferencia rápido para "ver si se notaba" no sirve.** Las distribuciones de potencia de banda completa (promedio lineal de todos los bins, por columna) de una captura sin interferencia y otra con un toque corto de ruido salieron **casi idénticas** (mediana −56,2 vs −55,4 dBFS; P99 −20,4 vs −20,1). En la serie temporal no hay ningún tramo sostenido distinto, solo los mismos picos sueltos de redes vecinas.
- **El ambiente normal, sin interferencia nuestra, ya toca picos altos a menudo:** en una captura de ~5 s, P90 = −42 dBFS, P95 = −27 dBFS, P99 = −20 dBFS. Un umbral por debajo de esto (como el −45 que se sugirió al principio) salta solo con tráfico de redes vecinas, confirmado con datos.
- **Ojo con la dilución de ancho de banda:** `vigilante_canal.py` promedia TODO el `--ancho` que captura (20 MHz por defecto). Concentrar la interferencia en menos ancho (p. ej. 5 MHz) sube mucho la densidad de potencia ahí, pero si se sigue midiendo a 20 MHz completos, esa subida se diluye entre 3/4 de espectro limpio. Hay que estrechar también el `--ancho` del vigilante (a juego con el de la interferencia) para no perder sensibilidad.
- **Prueba de calibración que sí funcionó:** interferencia sostenida 30 s (`--tipo ruido --ancho 5 --ganancia 0`), vigilante en `--dry-run --ancho 8e6 --ventana-promedio 4 --consecutivas 3`. Resultado: antes/después de la interferencia, la media de 4 medidas se quedó entre −61 y −76 dBFS; durante, con tramos de 4 rondas seguidas entre −47 y −55. **Con `--umbral -55` habría saltado justo durante la interferencia y no antes ni después**, en esta prueba concreta — punto de partida razonable, no una cifra definitiva (una sola prueba, un solo entorno).

**Salto real de extremo a extremo, mismo 15/12, sin `--dry-run`** (`--umbral -55 --ancho 8e6 --ventana-promedio 4 --consecutivas 3 --estrategia barrido --candidatos 1,6`, interferencia sostenida 30 s en el canal 11):
- **Salto 1, correcto:** detectó el umbral superado en el canal 11 (media −51,3), barrió candidatos (1: −48,0, ensuciado por una ráfaga ambiental puntual en ese instante; 6: −77,9, limpio), **eligió bien el 6** (no el primero de la lista) y `ap_up.sh 6` devolvió 0.
- **Salto 2, un falso positivo real, no provocado:** ya en el canal 6, sin ninguna interferencia nuestra (la nuestra solo apuntaba al 11 y ya había terminado), detectó el umbral superado otra vez por **tráfico ambiental real** (pico de −22 dBFS seguido de una racha sostenida) y saltó del 6 al 1, donde quedó el AP al terminar la prueba.
- **Conclusión:** el mecanismo completo (detectar → barrer candidatos de verdad con el Pluto → elegir el más silencioso → `ap_up.sh`) funciona correctamente. Pero el salto 2 confirma, en una prueba real y no buscada, el punto débil que ya se sospechaba: con `--umbral -55` y este `--ventana-promedio`/`--consecutivas`, **el tráfico de una red vecina real puede disparar un salto sin que haya interferencia nuestra**. Antes de dejarlo desatendido hace falta o un umbral más alto (con el coste de tardar más en detectar interferencias débiles) o combinarlo con otra señal (pérdida de tramas/reintentos del lado WiFi), como ya se apuntaba antes.

**Segunda prueba, mismo 15/12, subiendo el umbral (`--umbral -45 --consecutivas 5`, resto igual, interferencia sostenida 35 s en el canal 1): no saltó, ni con la interferencia real encendida.**
- Durante toda la interferencia (correlación clara por el tiempo), la media se mantuvo estable en **−55/−56 dBFS** — el mismo nivel que ya dio la interferencia (y el falso positivo) de la prueba anterior — y nunca llegó a cruzar los −45.
- **Conclusión importante, con dos pruebas independientes que lo confirman:** con esta potencia y este hardware, la interferencia real y el tráfico ambiental que antes dio un falso positivo caen en **el mismo rango** (−47 a −56 dBFS). **No existe un umbral fijo que separe limpiamente los dos casos**: subirlo quita falsos positivos a costa de no detectar la interferencia real; bajarlo, al revés. El umbral por sí solo no basta como criterio único.
- **Por esto tiene sentido explorar otras vías**, evaluadas el mismo día (sin implementar todavía):
  - **Combinar con la ocupación del canal (WiFi), en paralelo al sensado de potencia:** si al superar el umbral hay tramas WiFi reales pasando (tasa de CSI de nexmon, o `iw station dump` en el AP), es tráfico; si hay energía pero nada que decodificar, es interferencia. No necesita entrenar nada, usa señales que ya sabemos que funcionan.
  - **Un modelo CNN ya existente de otro proyecto** (`TDSC/proyecto/Jamming_Classifier`, `modelo_equilibrado_L5.keras`): arquitectura de dos salidas muy adecuada conceptualmente (CNN sobre el espectrograma + detección diferenciable del punto de cambio + clasificador compartido antes/después de 5 clases `banda_ancha`/`barrido`/`limpio`/`pulsado`/`tono` + regresión de duración). **No usable tal cual con capturas reales**: entrenado con datos simulados, 97,7 % de acierto en simulado pero solo **10 %** con capturas reales del Pluto (38 % con un ajuste de nivel a mano), ya diagnosticado por el propio proyecto (`ANALISIS_real_vs_sim.md`): desajuste de nivel de ruido simulado vs. real, y el tono/pulsado simulados no se parecen a los emitidos de verdad. Revisada también una versión posterior (`modelos_v2/modelo_v2_L5.keras`, misma arquitectura): mejora mucho en su propio dominio (75-90 % en real tras corregir el nivel), **pero ese proyecto es para interferencias en GNSS** (ventanas de 400 µs, ~1,2-1,6 GHz), no WiFi — ni la banda ni la escala temporal (µs frente a nuestros ms) se parecen a lo nuestro, así que la mejora no se traslada. Para poder usar esta arquitectura aquí haría falta reentrenar con capturas reales nuestras (coincide con R6 de nuestra propia hoja de ruta), no es un atajo gratis en ninguna de las dos versiones.

**Prueba de reconexión del cliente tras un salto real, 15/12 (SEC4 como cliente de SEC3, dos saltos reales 1→6→11, el segundo un falso positivo):** `sta_up.sh` sigue funcionando bien tras todos los cambios de esta sesión, **sin que haga falta tocar nada**. Visto solo desde el AP (SEC3), sin tocar SEC4: tras cada salto, SEC4 queda `associated: yes` en el canal nuevo sin intervención. Coste medido: dos cortes de **≈15 s y ≈12 s** (uno por salto), 32,8 % de paquetes perdidos en la ventana de 60 s, todo concentrado en esos dos tramos — coherente con lo ya medido antes (sin CSA, 10-20 s de corte con este hardware).

**R5, sesión posterior (mismo 15/12): clasificador CNN propio de 2 clases (tráfico/interferencia), entrenado con capturas reales, no simuladas.**
- **Se evaluó bajar la potencia de TX del cliente (SEC4) para lograr un SINR realista (el margen real era enorme, ~40-50 dB) y se descartó con una prueba real, no en teoría:** el driver del dongle de SEC4 (AIC8800, no el Archer T2U/`mt76x0u` que decía la tabla de hardware de más abajo — en algún momento se intercambiaron los dongles entre placas y esta documentación se quedó desfasada, **pendiente de auditar qué dongle tiene cada placa ahora mismo**) acepta `iw ... set txpower fixed` sin error (y envía de verdad `MM_SET_POWER_REQ` al firmware, confirmado leyendo `~/src/aic8800d80-linux-driver`), pero **no tiene ningún efecto real**: pedir 5 dBm y luego −20 dBm (hasta 38 dB de reducción) dejó el RSSI visto en el AP clavado en −47/−50 dBm las dos veces. `iw ... info` tampoco sirve para comprobarlo: su `get_tx_power` está hardcodeado a devolver el máximo regulatorio, nunca el valor real. Conclusión: este hardware no permite variar la SINR real del enlace; hay que seguir con calibración por software (ganancia del Pluto) para la diversidad del dataset.
- **La "ganancia RX manual" del Pluto sensor sí es controlable y se usó para eso:** barrido de `--ganancia` en `espectrograma_pluto.py` (40/25/10 dB probado, luego 40/25 para el dataset grande — a 10 dB la interferencia y el tráfico casi no se distinguen, se descartó). Confirma además que el techo de −24/−25 dBFS visto en el primer piloto no era un clip del ADC: escala limpiamente con la ganancia (~12-13 dB por cada 15 dB de ganancia retirada).
- **Nueva herramienta unificada de captura: `sensado/red/capturar_muestras.sh`** (sustituye a los `capturar_dataset.sh`/`capturar_validacion.sh` ad-hoc de esta sesión): etiqueta de configuración en el nombre de fichero, barrido de ganancias, y directorio base configurable (para no mezclar el dataset de entrenamiento con una tanda de validación).
- **Primer modelo, dataset de un único tipo de interferencia (ruido de banda completa de 20 MHz, centrado, potencia máxima), 220 muestras:** CNN pequeña a propósito (`sensado/clasificador/entrenar_clasificador.py`: espectrograma reducido a 128 bins de frecuencia, 3 bloques Conv2D+MaxPool + GlobalAveragePooling, **3.857 parámetros, 91 KB**), 100 % de acierto en test. **Ese 100 % no generalizaba**, confirmado con una tanda de validación real de 7 configuraciones nuevas (ancho 2-20 MHz, desplazamiento dentro del canal, potencia hasta −20 dB): **52,5 % global**, 100 % solo en la configuración idéntica a la de entrenamiento, y 0-50 % en todas las demás. Causa identificada con los propios datos de potencia media (no una suposición): el modelo aprendió a mirar la potencia media de toda la banda de 20 MHz, señal que se diluye casi hasta desaparecer cuando el interferente ocupa solo una parte del ancho o emite más flojo (de +8,9 dB de subida en el caso de entrenamiento a +0,9-1,3 dB en los casos estrechos/débiles).
- **Reentrenado con 20 configuraciones de interferencia distintas** (ancho 1-20 MHz, desplazamiento −7..+7 MHz, ganancia 0 a −25 dB; 312 muestras en total) **y validado con 6 configuraciones completamente nuevas, no vistas ni en la primera tanda de validación:** acierto global del **81,2 %** (antes 52,5 %), acierto perfecto o casi en 5 de las 6 configuraciones nuevas. El único caso que sigue fallando es el más extremo (1 MHz de ancho, más estrecho que cualquier cosa vista en entrenamiento) — una extrapolación, no un fallo dentro del rango cubierto.
- **Aviso de hardware para quien repita esto:** el Pluto emisor del PC se quedó colgado (red USB/RNDIS sin responder) tras muchos ciclos rápidos de abrir/cerrar el contexto TX seguidos (una veintena de configuraciones en ~20 minutos); se recuperó desconectando y reconectando el cable USB. Conviene dejar más margen entre una configuración y la siguiente, o reiniciar el proceso cada pocas configuraciones.
- **Pendiente:** modelo y scripts en `sensado/clasificador/`; falta probarlo desplegado de verdad en una Raspberry Pi (inferencia medida solo en el PC, ~16 ms/muestra con llamada directa, debería ser igual de rápida en la Pi dado el tamaño del modelo, pero sin medir todavía) y falta integrarlo en `vigilante_canal.py` como señal adicional al umbral de potencia.

**R5, sesión del 15/12 (despliegue real de la CNN en SEC3, sin TensorFlow):**
- **Ni `tflite-runtime` ni su sucesor `ai-edge-litert` tienen rueda compilada para Python 3.13/aarch64** (el Debian 13 de las Raspberry Pi): comprobado con `pip download --platform manylinux2014_aarch64 --python-version 313` desde el PC, sin resultado en ninguno de los dos. Instalar el TensorFlow completo sí tiene rueda (`tensorflow-2.20.0-cp313-cp313-manylinux_...aarch64.whl`, 260 MB), pero va en contra de la idea de modelo ligero para el borde que es parte de la tesis del proyecto.
- **Solución: reimplementar la pasada hacia adelante a mano, en NumPy puro.** `sensado/clasificador/extraer_pesos.py` saca los pesos del `.keras` a `pesos_cnn.npz`; `sensado/clasificador/inferencia_numpy.py` hace la convolución 3x3 "same" por desplazar-y-acumular (una matmul `(H,W,Cin)@(Cin,Cout)` por posición del kernel), `MaxPool2D`, `GlobalAveragePooling2D` y las 2 `Dense`. **Verificado frente al modelo real de Keras en 10 muestras reales de `dataset_cnn/`: diferencia máxima de 6,6e-7** (redondeo de float32, no una aproximación).
- **Medido en SEC3 de verdad (no en el PC): ~19,9 ms/inferencia** (antes solo se tenía la cifra del PC, ~16 ms) — consistente con el objetivo de diseño.
- **Banco de pruebas de convivencia con el sensado** (`sensado/clasificador/benchmark_convivencia.py`, dos procesos separados, no hilos, para medir contención de CPU real): con la CNN y el sensado del Pluto compitiendo a máxima velocidad a la vez (caso extremo, no el uso real de ~1 medida/inferencia por segundo), la CNN pasa de 19,9 a 22,4 ms/inferencia (+12 %) y el Pluto de 5,7 a 6,1 ms/medida (+7 %) — **degradación moderada, no un fallo**.
- **Sigue sin integrarse en `vigilante_canal.py`**: la CNN está entrenada, validada (81,2 % de generalización) y ahora también desplegada y probada en la propia Pi, pero como pieza independiente — conectarla al bucle de decisión real (como "segunda opinión" junto al umbral de potencia, tal como aparece en el pseudocódigo de la presentación) sigue pendiente, no implementado.

| R6 | Dataset de espectrogramas en 3 clases: sin interferencia, chirp y banda ancha | #15 | equipo | #14, #1 |
| R7 | Entrenar la CNN y desplegarla en las placas (detección + salto de canal) | #16 | equipo | #6, #15, #14 |

Tareas de apoyo de los agentes: #4 (`csi_setup.sh` con varias MAC o todo el canal), #14 (espectrograma en tiempo real), #1 (`csi_matrix.py`: rejilla temporal fija y métricas por ventana), #5 (sincronización de hora, PR #9) y #3 (documentación). La #2 (experimento con los nodos quietos y con movimiento) queda **aplazada** (decisión del 30/11): se evaluará al terminar R1–R7.

Avisos que se repiten en varias tareas:
- **Hardware de R3 (decidido en #12):** los 2 Tenda U11 están en SEC1 y SEC2 y no se compran más. SEC3 lleva el TP-Link `2357:0138` (`rtw88_8822bu`) y SEC4 el TP-Link Archer T2U (MT7610U, `mt76x0u`), los dos con driver en el kernel. La interfaz se sigue llamando `wtenda` (MAC `…:03` y `…:04`) para no tocar los scripts. `wlan0` sigue reservado a nexmon.
- **ADALM-Pluto (R2, R5, R6):** de fábrica cubre 325 MHz–3,8 GHz y no llega a 5 GHz. Para el canal 36 se configura como AD9364 por software (`fw_setenv attr_val ad9364`, 70 MHz–6 GHz; procedimiento en #6). Fuera de especificación: menos potencia y posibles espurias. Falta comprobarlo con nuestra versión de firmware **[POR CONFIRMAR]**; si falla, se trabaja en 2,4 GHz.
- **Normativa:** las interferencias se generan con montaje conducido (cable + atenuadores) o en jaula, con potencia mínima y sin afectar a redes ajenas.
- **Máscara de subportadoras:** comprobada solo a 20 MHz (`csi_espectrograma.py`); a 40/80 MHz hay que revisarla en R1.

## 9. Convenciones
- **Control de versiones:** repositorio git `Fiestras17/sec-wifi-rpi` (desde el 30/11/2026), con una rama y un PR por issue; normas en `CLAUDE.md` («Coordinación entre agentes»). Los secretos y entornos quedan fuera por `.gitignore`.
- **Código:** bash para la configuración del sistema (`set -e`, uso indicado en la cabecera, comentarios en español) y Python 3 con NumPy para el procesado. Sin linters ni tests.
- **Ubicaciones:** código en `~/sensado/{red,csi}` de cada placa, espejo en `sensado/` del PC (copia manual con `scp`); capturas en `~/sensado/capturas/<nombre>_<HOST>.pcap`.
- **Diagnósticos:** `~/diag/NN_descripcion.txt`, numerados y nunca sobrescritos; informes en `.md`.
- **Copias de seguridad:** `~/backups_sec{1,2}/<nombre>_<AAAAMMDD_HHMMSS>/` antes de tocar ficheros del sistema.
- **MAC e IP:** nodo X → `wtenda` 02:00:00:00:00:0X; red 10.20.0.0/24, AP = .1, clientes por DHCP .10–.50.
- **Idioma:** documentación y comentarios en español.

## 10. Reglas seguidas como agente (para copiar en el CLAUDE.md)
- No tocar `eth0` (es la vía SSH), ni `/boot`, ni el kernel, ni el firmware o la configuración de nexmon en `wlan0` sin permiso. Comprobar el md5 de `/boot/firmware/kernel8.img` antes y después de instalar.
- **Pedir confirmación antes de:** reiniciar o apagar, cambiar firmwares, instalar o desinstalar drivers, borrar ficheros y cualquier cosa que pueda cortar `eth0` o SSH.
- Leer los scripts de instalación antes de ejecutarlos y explicar qué hacen. Simular `apt` con `apt-get -s` para comprobar que no instala paquetes del kernel. Limitar `udevadm trigger`. Mantener el kernel retenido con `apt-mark hold`.
- No escribir nunca contraseñas: para sudo, el usuario ejecuta `ssh -t <host> sudo -v`, o Claude deja un `~/diag/run_*.sh` que empieza por `sudo -v`. No mostrar `psk.txt` en el chat ni copiarlo al PC.
- Comandos remotos complejos siempre en un `.sh` (`scp` → `sed -i 's/\r$//'` → `bash`); nunca `|` ni comillas dobles dentro de `ssh "..."` desde PowerShell.
- Procesos largos en la Pi con `setsid nohup … &` y consultar el fichero de salida, en vez de dejar `ssh` bloqueado.
- No hacer `pkill wpa_supplicant` global; no desactivar servicios del sistema salvo lo imprescindible, y avisando.
- Guardar toda salida en `~/diag/NN_*.txt` y mostrar en el chat solo las líneas relevantes; respuestas breves, con resúmenes de 5 líneas como máximo por tarea.
- Trabajar por tareas: al acabar cada una, resumir y esperar al usuario.
- Minimizar los cambios de cable: terminar todo lo posible en un nodo y usar `ssh sec1w`.
- Vigilar la alimentación y la temperatura (`vcgencmd get_throttled`, `measure_temp`), sobre todo si falla el dongle.
- No limitarse a ver `mesh point` en `iw phy`: probar de verdad (`mesh join`). En general, verificar con pruebas reales antes de dar algo por soportado.
- Mantener sincronizados `CLAUDE.md`, `INFORME_estrella_CSI.md` y la copia del código en `sensado/`.
