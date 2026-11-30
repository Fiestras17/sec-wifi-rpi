# SEC2 - Configuración Raspberry Pi 4 (Mesh + Nexmon CSI)

Última actualización: 10/11/2026 · Enrique

Este fichero es la versión de referencia del documento. La copia online (https://claude.ai/artifact/5L6FPxusaneZP6K8Xmk3mC) es una instantánea del 10/11 y puede quedar desactualizada.

Contenido:

1. [Hardware e interfaces](#hardware-e-interfaces)
2. [Estado actual](#estado-actual)
3. [Uso diario](#uso-diario)
4. [Replicar la configuración en otro nodo](#replicar-la-configuración-en-otro-nodo)
5. [Internet desde eduroam](#internet-desde-eduroam)
6. [Guía de Nexmon CSI y batman-adv](#guía-de-nexmon-csi-y-batman-adv)
7. [Historial y notas de la puesta en marcha](#historial-y-notas-de-la-puesta-en-marcha)
8. [Evaluación del Tenda U11 (18/11)](#evaluación-del-tenda-u11-1811)

> **Aviso (18/11):** el mesh IBSS del TP-Link (`sec2-mesh`, bat0 10.0.0.1/24) está **deshabilitado** porque se cambió el adaptador. Las secciones del mesh IBSS describen esa configuración anterior.

---

## Hardware e interfaces

| Campo | Valor |
| --- | --- |
| Modelo | Raspberry Pi 4 Model B Rev 1.5 |
| Hostname | SEC2.local |
| Usuario SSH | proyecto |
| Arquitectura | aarch64 (64-bit) |
| Kernel | 6.18.50+rpt-rpi-v8 |
| OS | Raspberry Pi OS (Debian Trixie) |
| Chipset WiFi interno | BCM4345/6 (bcm43455c0) |
| Firmware WiFi | 7.45.189 nexmon CSI (el original era 7.45.265) |
| Adaptador USB WiFi | Tenda U11 (AIC8800D80, revisión MCU1) desde el 18/11, como `wmesh`. **No sirve para la mesh 802.11s** (ver [Tenda U11](#evaluación-del-tenda-u11-1811)). Antes: TP-Link rtw88_8822bu |

Interfaces:

- `wlan0` — WiFi interno BCM43455, solo nexmon CSI (no gestionada por NetworkManager, sin IP).
- `wlan1` — TP-Link USB, batman-adv en IBSS ad-hoc (el driver rtw88_8822bu no soporta 802.11s).
- `eth0` — Ethernet, SSH e internet: IP fija 192.168.137.2, portátil en 192.168.137.1 con la conexión compartida (ICS) de Windows.
- `bat0` — interfaz virtual de batman-adv, IP 10.0.0.1/24.

## Estado actual

La captura CSI funciona en wlan0 con el brcmfmac de serie del kernel 6.18 y el mesh de wlan1 está activo; todo arranca solo (comprobado en el tercer reinicio, 10/11 19:15).

| Pieza | Estado | Dónde |
| --- | --- | --- |
| Firmware CSI 7.45.189 (nexmon.org/csi) | Instalado y activo, persiste al reiniciar (update-alternatives, modo manual) | `/usr/lib/firmware/nexmon/brcmfmac43455-sdio.bin` |
| Backup del firmware original | Hecho, con SHA256SUMS | `~/backups_sec2/20261110_175914/` |
| Driver | brcmfmac de serie + `brcmfmac_cyw` (vendor commands); no hizo falta portar el de 5.10 | — |
| nexutil / makecsiparams | Compilados e instalados | `/usr/local/bin/` |
| Lector CSI en Python | Probado en vivo | `~/csi_reader.py` |
| wlan0 y wlan1 fuera de NetworkManager | Persistente (un solo fichero para las dos) | `/etc/NetworkManager/conf.d/99-sec2-unmanaged.conf` |
| Modo monitor en wlan0 | Descartado: el firmware CSI no trae el hook de monitor y el CSI no lo necesita | — |
| batman-adv al arranque | Activo | `/etc/modules-load.d/batman-adv.conf` |
| Mesh wlan1 (IBSS `sec-mesh`, canal 6, bat0 10.0.0.1/24) | Activo desde el 10/11 18:37, servicio `sec2-mesh` habilitado; sin vecinos aún | `/etc/sec2-mesh/mesh.conf`, `~/sec2_mesh/` |
| eth0 con IP fija | Persistente en el perfil `netplan-eth0` (manual, puerta de enlace y DNS 192.168.137.1) | backup en `~/backups_sec2/netplan_20261110_182233/` |
| Kit para otros nodos | Generado | `~/sec2_kit.tar.gz` (copia en esta carpeta) |

Pendiente:

- [ ] Repetir en los demás nodos cambiando `BAT_IP` (comprobar que se ven con `sudo batctl meshif bat0 n`).

Notas:

- Tras cada reinicio `sudo` pide contraseña (no hay NOPASSWD configurado).
- Tras cada reinicio hay que volver a cargar el filtro CSI con `nexutil` (ver [Uso diario](#uso-diario)).
- Si la Pi pierde internet por eth0 (p. ej. tras reiniciar el portátil o cambiar de red), volver a ejecutar el script de ICS del apartado de réplica.

## Uso diario

### Capturar CSI

```bash
sudo ip link set wlan0 up
sudo iw dev wlan0 set power_save off
sudo nexutil -Iwlan0 -s500 -b -l34 -v$(makecsiparams -c 1/20 -C 1 -N 1)
sudo tcpdump -i wlan0 dst port 5500 -w csi.pcap      # o: sudo python3 ~/csi_reader.py wlan0
```

Referencias medidas: 584 paquetes en 20 s en canal 1; ≈10 paquetes/s del propio mesh en canal 6 filtrando la MAC de wlan1.

### Mesh

```bash
systemctl status sec2-mesh
sudo sec2-mesh-channel 11           # cambiar de canal (iw ... set channel no funciona en IBSS)
sudo batctl meshif bat0 n           # vecinos
```

### Volver al firmware original

```bash
sudo update-alternatives --auto cyfmac43455-sdio.bin
sudo modprobe -r brcmfmac_cyw brcmfmac && sudo modprobe brcmfmac
```

## Replicar la configuración en otro nodo

Con el kit `sec2_kit.tar.gz` (≈1 MB, generado en SEC2; copia en esta carpeta) cada compañero monta su nodo en unos minutos, sin compilar nada. Sirve para cualquier Raspberry Pi 4 (chip bcm43455c0); se probó con el kernel 6.18.50+rpt-rpi-v8. El instalador no se ha probado todavía en otra placa.

| Contenido del kit | Para qué |
| --- | --- |
| `brcmfmac43455-sdio.bin` | Firmware CSI 7.45.189 ya compilado |
| `nexutil`, `makecsiparams` | Configurar el extractor CSI |
| `csi_reader.py` | Lector de CSI en tiempo real |
| `sec2_mesh/` | Scripts y servicio del mesh IBSS + batman-adv |
| `instalar_nodo.sh` | Hace backup, instala todo y deja el mesh preparado sin activar |
| `SHA256SUMS` | Comprobación de integridad (el instalador la verifica) |

### 1. Portátil Windows: compartir internet por cable

Conectar la Pi al portátil por Ethernet y ejecutar en PowerShell **como administrador** (cambiar `Ethernet 3` por el nombre del adaptador de cable de cada uno, visible con `Get-NetAdapter`). Desde el panel de control no se aplicó en SEC2; el script sí.

```powershell
$m=New-Object -ComObject HNetCfg.HNetShare; $c=@($m.EnumEveryConnection); $w=$c|?{$m.NetConnectionProps($_).Name -eq 'Wi-Fi'}; $e=$c|?{$m.NetConnectionProps($_).Name -eq 'Ethernet 3'}; $m.INetSharingConfigurationForINetConnection($w).DisableSharing(); $m.INetSharingConfigurationForINetConnection($e).DisableSharing(); $m.INetSharingConfigurationForINetConnection($w).EnableSharing(0); $m.INetSharingConfigurationForINetConnection($e).EnableSharing(1); 'ICS activado'
```

El portátil queda en 192.168.137.1 y hace de puerta de enlace y DNS. Si tras reiniciar el portátil la Pi pierde internet, se vuelve a ejecutar.

### 2. Raspberry Pi: instalar el kit

Primera conexión: la Pi coge IP por DHCP del portátil (192.168.137.x); se encuentra con `ping <hostname>.local` o con monitor. Después:

```bash
scp sec2_kit.tar.gz <usuario>@<ip-de-la-pi>:~
ssh <usuario>@<ip-de-la-pi>
tar xzf sec2_kit.tar.gz
sudo bash sec2_kit/instalar_nodo.sh 192.168.137.2 10.0.0.2/24
sudo reboot
```

El primer argumento es la IP fija de eth0 (cada uno con su portátil puede usar .2); el segundo, la IP del nodo en el mesh, distinta en cada nodo (SEC2 = 10.0.0.1/24, el siguiente 10.0.0.2/24…). Tras reiniciar: capturar CSI como en [Uso diario](#uso-diario) y activar el mesh con `bash ~/sec2_mesh/activar.sh`.

### Volver atrás en un nodo

El instalador guarda firmware, alternatives y netplan en `~/backups_sec2/<fecha>/`. Para el firmware basta `sudo update-alternatives --auto cyfmac43455-sdio.bin` y recargar el driver.

## Internet desde eduroam

Sí se puede: el portátil se conecta a eduroam por WiFi y comparte esa conexión por cable con el mismo script; la Pi no necesita credenciales de eduroam porque sale detrás del portátil (NAT).

- El script comparte el adaptador `Wi-Fi`, no una red concreta: funciona igual en casa y en eduroam. Si al cambiar de red la Pi se queda sin salida, se repite el script.
- Las normas de eduroam y de la universidad suelen prohibir dar acceso a terceros. Aquí es un dispositivo propio del proyecto, pero conviene confirmarlo con el servicio de informática o el tutor antes de usarlo de forma habitual.
- La red de la facultad filtra tráfico: en SEC2 GitHub ya estaba bloqueado y solo pasaban apt, pypi.org y deb.debian.org. Descargas de GitHub: hacerlas en el portátil y subirlas por scp.
- Conectar la Pi directamente a eduroam no compensa: wlan0 está dedicada al CSI y wlan1 al mesh, y habría que guardar las credenciales personales en la placa.

---

# Guía de Nexmon CSI y batman-adv

Cómo funcionan las dos piezas de SEC2 y los comandos para usarlas en el proyecto. Comandos comprobados en SEC2 (kernel 6.18.50, batctl 2025.0, batman-adv 2025.4). Casi todos necesitan `sudo`.

## Cómo encaja todo

```
wlan0 · CSI (el filtro se carga con nexutil tras cada arranque)
[Tramas en el aire] --> [Firmware nexmon]       --> [UDP por wlan0]        --> [Tu programa]
 canal fijado con -c     filtra canal, MAC y        10.10.10.10 -> :5500      tcpdump o
                         tipo de trama              18 B cabecera + CSI       csi_reader.py

wlan1 · malla batman-adv (servicio sec2-mesh)
[Tu programa]       --> [bat0]                   --> [wlan1 IBSS]           --> [Otros nodos]
 IP 10.0.0.x             batman-adv, capa 2          sec-mesh, canal 6          OGM cada 1 s,
                         elige ruta por TQ           BSSID fijo                 reenvían por saltos

eth0 · gestión e internet
[eth0 192.168.137.2] --> [Portátil (ICS) 192.168.137.1, NAT] --> [Internet: casa o eduroam]
```

Cada interfaz hace una sola cosa: wlan0 solo mide el canal (no tiene IP ni se asocia), wlan1 solo transporta la malla y eth0 queda para SSH e internet.

## Nexmon CSI: cómo funciona

El CSI (Channel State Information) es la respuesta del canal en cada subportadora OFDM: un número complejo (amplitud y fase) por subportadora y por trama recibida. El chip lo calcula para demodular, pero el firmware de fábrica no lo entrega; Nexmon parchea el firmware para sacarlo.

1. **Firmware parcheado** (`/usr/lib/firmware/nexmon/brcmfmac43455-sdio.bin`, versión 7.45.189): el microcódigo del chip copia el CSI de cada trama que cumple el filtro configurado.
2. **Filtro**: canal y ancho de banda, núcleos y flujos espaciales, MAC de origen (hasta 4) y tipo de trama (primer byte). Se genera con `makecsiparams` y se envía al chip con `nexutil`.
3. **Entrega**: el firmware empaqueta el CSI en un paquete UDP falso, de 10.10.10.10:5500 a 255.255.255.255:5500, y lo sube por wlan0 como si fuera tráfico recibido. Se captura con `tcpdump` o un socket raw en modo promiscuo.
4. **Driver**: el brcmfmac de serie del kernel; `nexutil` habla con el firmware mediante comandos *vendor* de nl80211 (`brcmfmac_cyw`).

Puntos a tener en cuenta:

- El CSI solo sale de tramas que el chip recibe en el canal configurado: si nadie transmite en ese canal, no hay paquetes.
- wlan0 no debe estar asociada a ninguna red ni gestionada por NetworkManager (ya está excluida), porque el chip cambiaría de canal al escanear.
- La configuración del extractor no persiste: tras cada reinicio o recarga del driver hay que volver a enviarla.
- Modo monitor: no disponible en wlan0 con este firmware, y no hace falta para capturar CSI.
- En el BCM43455 hay 1 núcleo y 1 flujo espacial: `-C 1 -N 1` siempre.

## Nexmon CSI: comandos

Secuencia mínima tras cada arranque (canal 1, 20 MHz, todas las tramas):

```bash
sudo ip link set wlan0 up
sudo iw dev wlan0 set power_save off
sudo nexutil -Iwlan0 -s500 -b -l34 -v$(makecsiparams -c 1/20 -C 1 -N 1)
sudo tcpdump -i wlan0 -n dst port 5500 -w csi.pcap
```

### makecsiparams: generar el filtro

Devuelve una cadena base64 que se pasa a `nexutil -v`.

| Opción | Qué hace | Ejemplo |
| --- | --- | --- |
| `-c canal/ancho` | Canal y ancho de banda (20, 40 u 80 MHz) | `-c 6/20`, `-c 36/80` |
| `-C máscara` | Núcleos que capturan (BCM43455: solo 1) | `-C 1` |
| `-N máscara` | Flujos espaciales (BCM43455: solo 1) | `-N 1` |
| `-m mac[,mac…]` | Solo tramas de estas MAC de origen (máx. 4) | `-m aa:bb:cc:dd:ee:ff` |
| `-b byte` | Solo tramas cuyo primer byte (frame control) coincide | `-b 0x80` balizas, `-b 0x88` datos QoS |
| `-e 0` | Desactivar la captura | `-e 0` |
| `-d us` | Retardo tras cada captura (solo para configuraciones MIMO grandes) | — |
| `-r` | Salida binaria en vez de base64 | — |

Subportadoras por paquete según el ancho: 20 MHz = 64, 40 MHz = 128, 80 MHz = 256. A más ancho, más resolución en frecuencia, pero solo en 5 GHz para 40/80.

Ejemplos útiles:

```bash
# Solo las tramas de un emisor concreto (p. ej. otro nodo o un AP) en canal 6
sudo nexutil -Iwlan0 -s500 -b -l34 -v$(makecsiparams -c 6/20 -C 1 -N 1 -m aa:bb:cc:dd:ee:ff)
# 5 GHz, canal 36 a 80 MHz, solo datos QoS
sudo nexutil -Iwlan0 -s500 -b -l34 -v$(makecsiparams -c 36/80 -C 1 -N 1 -b 0x88)
# Parar la extracción
sudo nexutil -Iwlan0 -s500 -b -l34 -v$(makecsiparams -e 0 -c 1/20)
```

### nexutil: hablar con el firmware

| Comando | Para qué |
| --- | --- |
| `sudo nexutil -Iwlan0 -V` | Versión del firmware (debe decir `nexmon.org/csi`) |
| `sudo nexutil -Iwlan0 -s500 -b -l34 -v<base64>` | Cargar la configuración CSI (comando 500) |
| `sudo nexutil -Iwlan0 -k` | Ver el canal (chanspec) actual |
| `sudo nexutil -Iwlan0 -k6/20` | Cambiar de canal (el valor va pegado: con espacio da «Too many arguments»). Para capturar en otro canal es más fiable recargar el filtro con -c |
| `sudo nexutil -Iwlan0 -w` | No usar: en SEC2 se queda colgado sin devolver nada |

### Capturar y comprobar

```bash
sudo tcpdump -i wlan0 -n -c 10 dst port 5500          # ver que llegan paquetes
sudo timeout 60 tcpdump -i wlan0 dst port 5500 -w csi_$(date +%H%M%S).pcap   # 1 minuto a fichero
sudo tcpdump -r csi.pcap -n | wc -l                     # cuántos paquetes hay
```

### Qué tráfico da CSI

Solo hay paquetes CSI si alguien transmite en ese canal tramas que el chip pueda medir (OFDM). Medido en SEC2 el 10/11, 20 MHz, sin filtro de MAC salvo donde se indica:

| Canal | Paquetes CSI | Origen |
| --- | --- | --- |
| 1 | ≈30 por segundo | Balizas y datos de los AP vecinos |
| 6, filtrando la MAC de wlan1 | ≈10 por segundo | Balizas y datos del propio mesh (wlan1 de SEC2) |
| 36 | ≈2–3 por segundo | AP de 5 GHz cercanos |
| 11 | 0 | Hay AP, pero no dieron CSI |

Para el proyecto, lo útil es el segundo caso: en el canal del mesh, filtrando con `-m` las MAC de wlan1 de los nodos vecinos, cada nodo mide el canal hacia los demás con el tráfico normal de batman, sin generar nada extra. Si un canal da 0, comprobar con `-m` y la MAC del emisor que de verdad transmite ahí.

`makecsiparams -e 0` para la captura (comprobado: 0 paquetes) y `-b 0x80` deja solo balizas.

### Ejemplo: canal 8 con el router de casa (10/11)

Captura de ≈95 paquetes con `-c 8/20` y sin filtro de MAC. Se ven varios emisores mezclados:

| Emisor | Paquetes | Tipo de trama | RSSI medio (dBm) | Amplitud media (desv.) |
| --- | --- | --- | --- | --- |
| 6c:4f:89:67:91:71 (router DIGIFIBRA-5EB5) | 42 | 0x88 datos QoS | −55,4 (±0,9) | 1923 (±4,3 %) |
| 70:32:17:8b:a4:7a (dispositivo Intel muy cercano) | 30 | 0x88 datos QoS | −25,8 (±0,6) | 1922 (±2,4 %) |
| ca:ca:82:7b:b1:25 (MAC aleatoria, cercano) | 20 | 0xe0 acción sin ACK | −32,8 (±2,0) | 1815 (±2,9 %) |
| 28:f5:2b:48:d7:a4 | 3 | 0xe0 | −57,7 | 2061 |

Qué se aprende para medir interferencias:

- **La amplitud media sale parecida (≈1800–2000) aunque el RSSI varíe 30 dB.** Parece que el chip normaliza la ganancia antes de calcular el CSI, así que la amplitud absoluta no indica la potencia. Lo que sirve es la **forma** de la amplitud a lo largo de las 64 subportadoras y su variación en el tiempo, junto con el RSSI por separado.
- **Medir siempre un solo emisor** (`-m <MAC>`): mezclados, las diferencias entre emisores tapan el efecto. Aquí el mejor candidato es el router (tráfico continuo y estable).
- **Números de secuencia repetidos** (p. ej. `seq=201` siete veces) son retransmisiones de la misma trama: dan más muestras del canal pero no son tramas nuevas.
- Línea base sin interferencia de esta captura: variación de la amplitud media del 2–4 % y del RSSI de ±1 dB. Un cambio por interferencia tiene que quedar claramente por encima de eso.

## Leer el CSI: formato del paquete

Cada paquete UDP lleva una cabecera de 18 bytes (little-endian) seguida de los valores CSI. Formato tomado de `csi_extractor.c` del firmware y comprobado con una baliza real capturada en SEC2.

| Bytes | Campo | Ejemplo real |
| --- | --- | --- |
| 0–1 | Mágico `0x1111` | 0x1111 |
| 2 | RSSI (dBm, con signo) | −74 |
| 3 | Frame control (tipo de trama) | 0x80 = baliza |
| 4–9 | MAC de origen | 62:a2:37:8b:2a:cc |
| 10–11 | Número de secuencia 802.11 (los 12 bits altos) | 603 |
| 12–13 | Núcleo (bits 0–2) y flujo espacial (bits 3–5) | 0, 0 |
| 14–15 | Chanspec de Broadcom (canal y ancho codificados) | — |
| 16–17 | Versión de chip | — |
| 18… | CSI: por subportadora, int16 real + int16 imaginaria | 64 × 4 bytes a 20 MHz |

Algunos paquetes traen 4 bytes extra tras el CSI (el lector antiguo mostraba `n=65` y una amplitud media más baja). Desde el 10/11 `csi_reader.py` se queda solo con las 64/128/256 subportadoras válidas.

Amplitud = `abs(c)`, fase = `cmath.phase(c)`. El orden de subportadoras es el de la FFT (la mitad negativa va al final): para dibujarlas en orden se aplica `numpy.fft.fftshift`.

### Lector en tiempo real

Está en SEC2 como `~/csi_reader.py` (y en el kit). Lee de wlan0 con un socket raw, sin pasar por tcpdump (pone wlan0 en modo promiscuo: sin él no llegan los paquetes CSI), y muestra por paquete MAC, RSSI, tipo de trama, secuencia y amplitud media. Es la base para guardar a CSV o alimentar el script del proyecto.

```bash
sudo python3 ~/csi_reader.py wlan0
```

Salida real (canal 6, wlan1 de SEC2 emitiendo):

```
a8:29:48:01:b6:68 rssi=-26 fc=0x80 seq=0 n=64 amp_media=1514.9
a8:29:48:01:b6:68 rssi=-26 fc=0x08 seq=417 n=64 amp_media=1526.5
```

La función `parse(payload)` devuelve un diccionario con `mac`, `rssi`, `fc`, `seq`, `core`, `ss`, `chanspec` y `csi` (lista de complejos); se puede importar desde otro script. Para ficheros `.pcap` ya capturados, el mismo `parse()` sirve con la carga UDP (por ejemplo leída con `scapy` o `dpkt`). Los scripts MATLAB del repositorio (`utils/matlab/csireader.m`) también leen estos pcap.

## batman-adv: cómo funciona

batman-adv (B.A.T.M.A.N. advanced) es un protocolo de enrutamiento mesh que corre dentro del kernel, en capa 2: todos los nodos ven `bat0` como si estuvieran en el mismo switch Ethernet, aunque los paquetes salten por varios nodos intermedios.

1. **Enlace físico**: wlan1 en modo IBSS (ad-hoc) con el mismo SSID (`sec-mesh`), canal y BSSID fijo en todos los nodos. Así cada nodo oye directamente a sus vecinos de radio.
2. **Interfaz hard**: wlan1 se añade a batman (`batctl meshif bat0 if add wlan1`). Desde ese momento wlan1 solo transporta tramas de batman; no lleva IP propia.
3. **Originator messages (OGM)**: cada nodo emite un OGM cada 1 s por defecto (`orig_interval`). Los vecinos los reenvían y cada nodo cuenta cuántos le llegan por cada vecino; con eso calcula la calidad del enlace (TQ, 0–255) y elige el mejor siguiente salto hacia cada nodo (algoritmo BATMAN_IV, el que usa SEC2).
4. **Interfaz virtual `bat0`**: es la que lleva la IP (10.0.0.1/24 en SEC2). Lo que se envía por bat0 se encapsula y se entrega por el mejor camino; si un enlace cae, los OGM dejan de llegar y la ruta cambia sola en unos segundos.

Vocabulario de `batctl`:

- **Neighbor**: nodo que se oye directamente por radio.
- **Originator**: cualquier nodo de la malla, directo o a varios saltos.
- **TQ (transmit quality)**: calidad de la ruta, de 0 a 255; 255 es perfecta.
- **Translation table**: qué MAC de cliente vive detrás de qué nodo.

MTU: batman añade unos 32 bytes por paquete; por eso wlan1 está a 1560, para que bat0 pueda seguir usando 1500 sin fragmentar.

## batman-adv: comandos

Sintaxis de batctl 2025: `sudo batctl meshif bat0 <comando>`. Todos admiten la forma corta entre paréntesis.

### Ver el estado de la malla

| Comando | Qué muestra |
| --- | --- |
| `sudo batctl meshif bat0 if` | Interfaces físicas en batman (debe salir `wlan1: active`) |
| `sudo batctl meshif bat0 neighbors` (`n`) | Vecinos directos por radio y hace cuánto se oyeron |
| `sudo batctl meshif bat0 originators` (`o`) | Todos los nodos, su TQ y el siguiente salto elegido |
| `sudo batctl meshif bat0 translocal` (`tl`) | MAC locales anunciadas por este nodo |
| `sudo batctl meshif bat0 transglobal` (`tg`) | MAC de los demás nodos y detrás de quién están |
| `sudo batctl meshif bat0 statistics` (`s`) | Contadores de tráfico, reenvíos y pérdidas |
| `sudo batctl event` (`e`) | Eventos en vivo (vecino nuevo, ruta cambiada) |
| `sudo batctl -v` | Versiones de batctl y del módulo |

Para tratarlo desde Python están las variantes JSON: `neighbors_json` (`nj`), `originators_json` (`oj`), `mesh_json` (`mj`), `hardifs_json` (`hj`).

```bash
sudo batctl meshif bat0 oj | python3 -m json.tool
```

### Probar enlaces

```bash
sudo batctl meshif bat0 ping <MAC-del-nodo>        # ping en capa 2, salto a salto
sudo batctl meshif bat0 traceroute <MAC-del-nodo>  # ruta que sigue el tráfico
sudo batctl meshif bat0 throughputmeter <MAC>      # mide el caudal real hacia ese nodo
ping 10.0.0.2                                      # ping normal en capa 3 por bat0
sudo batctl tcpdump wlan1                          # ver los OGM y el tráfico batman
```

La MAC de un nodo es la de su wlan1 (la de SEC2 es a8:29:48:01:b6:68); sale en `neighbors` y `originators`.

### Ajustes

| Comando | Qué cambia | Valor leído en SEC2 (10/11) |
| --- | --- | --- |
| `sudo batctl meshif bat0 orig_interval [ms]` (`it`) | Cada cuánto se envían OGM: menos = reacciona antes, más tráfico | 1000 |
| `sudo batctl meshif bat0 hop_penalty [0–255]` (`hp`) | Penalización por salto: más alto = prefiere rutas cortas | 30 |
| `sudo batctl meshif bat0 gw_mode [off\|client\|server]` (`gw`) | Anunciar o buscar un nodo con salida a internet | off |
| `sudo batctl meshif bat0 aggregation [0\|1]` (`ag`) | Agrupar OGM en un solo paquete | activado |
| `sudo batctl meshif bat0 bonding [0\|1]` (`b`) | Repartir tráfico por varios enlaces si hay | desactivado |
| `sudo batctl meshif bat0 loglevel [nivel]` (`ll`) | Nivel de log del módulo (necesita el debug compilado) | no devuelve nada (sin debug) |
| `sudo batctl routing_algo` (`ra`) | Algoritmo de enrutamiento (BATMAN_IV o BATMAN_V) | BATMAN_IV |

Los ajustes no persisten tras reiniciar: si se cambian, añadirlos al final de `/usr/local/sbin/sec2-mesh-up`. El algoritmo tiene que ser el mismo en todos los nodos y se elige antes de crear bat0.

## Scripts del proyecto

El mesh lo levanta el servicio `sec2-mesh` al arrancar, con los parámetros de `/etc/sec2-mesh/mesh.conf` (SSID, frecuencia, BSSID, IP de bat0, MTU).

| Comando | Qué hace |
| --- | --- |
| `systemctl status sec2-mesh` | Estado del servicio y último mensaje |
| `sudo systemctl restart sec2-mesh` | Rehacer el mesh desde cero (p. ej. tras editar `mesh.conf`) |
| `sudo systemctl stop sec2-mesh` | Sacar wlan1 de batman y devolverla a modo managed |
| `sudo systemctl disable sec2-mesh` | Que no arranque solo al iniciar |
| `sudo sec2-mesh-channel <canal>` | Cambiar de canal sin tocar bat0 (sale y vuelve a entrar en la IBSS) |
| `iw dev wlan1 info` | Comprobar SSID, tipo IBSS y canal actual |
| `journalctl -u sec2-mesh -b` | Registro del servicio en este arranque |

Cambio de canal desde Python, para el script del proyecto:

```python
import subprocess
def set_mesh_channel(ch: int) -> None:
    subprocess.run(["sudo", "/usr/local/sbin/sec2-mesh-channel", str(ch)], check=True)
```

Todos los nodos tienen que cambiar al mismo canal: mientras uno esté en otro, no se ven y batman lo da por perdido tras unos segundos. En SEC2 se probó un cambio 6 → 11 → 6 y bat0 conservó su IP.

---

# Historial y notas de la puesta en marcha

### 10/11, mañana (antes de esta configuración)

- Se instaló `batctl` y se cargó `batman-adv` a mano (`sudo apt install -y batctl && sudo modprobe batman-adv`).
- Se intentó compilar nexmon en la Pi y falló: el plugin GCC de nexmon está escrito para GCC 5.x ARM de 32 bits.
- GitHub está bloqueado en la red de la Pi: los repositorios se descargaron en el portátil y se subieron por scp. `nexmon.zip` (≈604 MB) fallaba por timeout al subirlo entero.
- `~/nexmon_fw.bin` (firmware nexmon base 7_45_206) no sirve para CSI: solo da modo monitor. No se instaló.

### 10/11, tarde

- La Pi resultó estar en el kernel 6.18.50, no en el 6.1.21. Con el `Makefile.rpi` de nexmon_csi no hace falta driver modificado: basta el brcmfmac de serie.
- Compilación del firmware CSI en la Pi: tar reducido de nexmon desde el portátil (163 MB), toolchain armv7l de nexmon con librerías armhf (enlaces de compatibilidad en `~/nexmon/buildtools/armhf-compat`, entorno en `~/nexmon/env_sec2.sh`) y `b43-beautifier` portado a Python 3 (originales en `*.py2`).
- La Pi no tenía salida a internet: los .deb se bajaron en el portátil y se instalaron con `apt --no-download`. Después se configuró ICS en el portátil (desde el panel no se aplicó; con el script como administrador sí).
- La IP 192.168.137.2 de eth0 no estaba guardada; se fijó en el perfil `netplan-eth0`.
- Modo monitor en wlan0 descartado: el firmware CSI no incluye el hook de monitor de nexmon y el CSI funciona sin él.
- 802.11s descartado: rtw88_8822bu no soporta mesh point; se usa IBSS.
- Reinicios de prueba:
  1. OK: firmware CSI, batman-adv, eth0 fija y 584 paquetes CSI en 20 s tras arrancar.
  2. Con el mesh activo, a los 50 s NetworkManager se llevó wlan1 a DIGIFIBRA-5EB5: los dos ficheros de exclusión definían la misma clave y el segundo pisaba al primero. Corregido a las 19:06 con un solo fichero (`99-sec2-unmanaged.conf`); `activar.sh` y el kit ya lo usan.
  3. 19:15, OK: a los 130 s del arranque wlan1 sigue en IBSS `sec-mesh` canal 6 unida a bat0, wlan0 y wlan1 fuera de NetworkManager, firmware CSI cargado e internet por eth0.
- Pruebas en vivo de comandos (19:00–19:08): `nexutil -k 6/20` con espacio falla (usar `-k6/20`); `nexutil -w` se cuelga; el lector necesitaba modo promiscuo (corregido).
- 20:03: corregido `csi_reader.py` para paquetes con 4 bytes extra (`n=65`); actualizado en la Pi, en el kit y en esta carpeta.

---

# Evaluación del Tenda U11 (18/11)

**Veredicto: no compatible con la mesh 802.11s.** El driver AIC8800 compila en arm64 y el dongle funciona como WiFi normal (escanea en 2,4 y 5 GHz, canales 36–48 habilitados, anuncia `mesh point` y `monitor`), pero el firmware se cuelga en cuanto la interfaz pasa a mesh point: el dongle se desconecta del USB y `mesh join` da timeout. Se probó con los dos firmwares disponibles (MCU0 de kilam994 y MCU1 de la rama `legacy-mcu1` de shenmintao), en 5 GHz y 2,4 GHz, y con la alimentación corregida. Tampoco ofrece IBSS. Informe completo en SEC2: `~/diag/INFORME.md` (diagnósticos numerados en `~/diag/`).

Estado que queda en SEC2:

| Pieza | Estado |
| --- | --- |
| Driver | shenmintao `legacy-mcu1` (630f4eb) por DKMS; firmware MCU1 «zh Dec 29 2023». Firmware anterior en `/var/backups/aic8800-firmware-install-20261118-190007` |
| Interfaz | `wmesh`, MAC `02:00:00:00:00:01`, por `/etc/systemd/network/10-wmesh.link` (`Driver=usb` + `Type=wlan`; `Driver=aic8800_fdrv` no coincide) |
| NetworkManager | excluye `wlan0`, `wlan1` y `wmesh` (`99-sec2-unmanaged.conf`) |
| `sec2-mesh` (TP-Link) | deshabilitado; ficheros conservados |
| Kernel | el instalador de `legacy-mcu1` instaló el 6.18.60 y lo puso como kernel de arranque. Se restauró el 6.18.50 en `kernel8.img`/`initramfs8` y se retuvo con `apt-mark hold`. Comprobado al reiniciar (18/11 19:28): arranca 6.18.50, nexmon OK, Tenda como `wmesh` |
| Alimentación | con la fuente anterior había subtensión (16 avisos); con la nueva, `throttled=0x0` |
| Portátil | `~/.ssh/config` con la clave de SEC2: `ssh proyecto@SEC2.local` entra sin contraseña |

Lecciones:

- Los AIC8800D80 tienen dos revisiones: buscar `chip_mcu_id` en el log. Con MCU1 hay que usar la rama `legacy-mcu1` de shenmintao.
- El instalador de `legacy-mcu1` actualiza los metapaquetes del kernel. En la Raspberry eso cambia el kernel de arranque: revisar `kernel8.img` después de instalar.
- Que `iw phy` anuncie `mesh point` no garantiza que funcione: hay que probar `mesh join` antes de comprar más unidades.
- Para la mesh 802.11s: buscar un dongle con driver mac80211 probado en mesh (por ejemplo MediaTek mt7612u / mt7921au o Atheros ath9k_htc).
