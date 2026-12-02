# Red en estrella con Tenda U11 + CSI con nexmon: informe de progreso

**Fecha:** 19/11/2026 · **Nodos:** SEC1 (punto de acceso) y SEC2 (cliente), Raspberry Pi 4B, Debian 13, kernel 6.18.50+rpt-rpi-v8
**Estado:** tareas 1 a 6 terminadas; quedan la 7 (matriz de canal) y la 8 (experimento). Las placas se apagaron el 19/11 por la tarde por temperatura.

> **Actualizado el 30/11/2026** (repo `sec-wifi-rpi`): los resultados de §1–§4 son los del 19/11. Desde entonces hay cambios: hora sincronizada con chrony desde el AP (#5, PR #9); `captura.sh` acepta `ya` o `HH:MM:SS` y comprueba `wlan0`; `csi_setup.sh` acepta `todos` (#18); nuevo `csi_espectrograma.py` (#8); MAC de los equipos y filtros (más abajo). **01/12:** flujo de trabajo de captura con todos los parámetros, 40/80 MHz comprobados, máscara de 80 MHz y `csi_espectrograma.py` con varios pcap. La hoja de ruta actual (R1–R7) está en `HANDOFF.md` §8 y en las issues.

## 1. Resumen

| Elemento | Estado |
| --- | --- |
| Red `tfg-star` (Tenda de SEC1 como punto de acceso → Tenda de SEC2 como cliente) | **Funciona**: canal 36 (5180 MHz), 20 MHz, WPA2-PSK, DHCP 10.20.0.0/24 |
| nexmon_csi en el `wlan0` de los dos nodos | **Funciona**: firmware 7.45.189 (nexmon.org/csi), 64 subportadoras, RSSI en cada trama |
| Captura simultánea de 60 s | **Hecha**: 61,6 tramas de CSI/s en SEC1 y 71,5/s en SEC2, sin huecos > 100 ms |
| Librerías | Instaladas en `~/sensado/venv` de los dos nodos (CSIKit 2.5, nexcsi 0.5.2, scipy, matplotlib) |
| `/boot` y kernel | Sin cambios en los dos nodos (md5 de `kernel8.img` comprobado) |
| Alimentación | `throttled=0x0` en todas las medidas |

## 2. Configuración de cada nodo

| | SEC1 (punto de acceso) | SEC2 (cliente) |
| --- | --- | --- |
| Acceso | `ssh proyecto@SEC1.local` (clave `id_ed25519_sec1`); con el cable en SEC2: `ssh sec1w` (salto por SEC2 → 10.20.0.1) | `ssh proyecto@SEC2.local` (192.168.137.2) |
| Tenda U11 | MAC del chip `e8:65:d4:d6:04:18`, USB `2604:001f` | Tenda nuevo, revisión MCU1 (`chip_mcu_id=1`), USB `a69c:8d81`, MAC del chip `e8:65:d4:d6:04:28` |
| Driver del Tenda | kilam994 por DKMS (`aic8800/1.0.0`), firmware MCU0 | shenmintao `legacy-mcu1` por DKMS (ya estaba), firmware MCU1 «zh Dec 29 2023» |
| Interfaz del Tenda | `wtenda`, MAC 02:00:00:00:00:01 (`/etc/systemd/network/10-wtenda.link`) | `wtenda`, MAC 02:00:00:00:00:02 (la antigua `10-wmesh.link` está guardada en `~/backups_sec2/wtenda_*`) |
| IP en `tfg-star` | 10.20.0.1/24 (fija) | 10.20.0.20/24 (por DHCP, sin puerta de enlace) |
| NetworkManager | `99-sec-unmanaged.conf`: `wtenda` y `wlan0` fuera de NM | `99-sec2-unmanaged.conf`: `wlan0`, `wlan1`, `wmesh` y `wtenda` fuera de NM |
| nexmon | Instalado el 19/11 desde `sec2_kit` (SHA256 OK); firmware original en `~/backups_sec1/firmware_*` | Ya instalado desde el 10/11 |
| Paquetes añadidos | dkms, mokutil, hostapd, dnsmasq, iperf3, tcpdump (sin recomendados). hostapd viene enmascarado y dnsmasq queda deshabilitado: no arrancan solos | iperf3 |
| Kernel retenido (`apt-mark hold`) | linux-image/headers-rpi-v8 y -rpi-2712 | Igual, más las imágenes 6.18.60 |

Los scripts del proyecto están en `~/sensado/` de cada nodo y se copian en `sensado/` de esta carpeta (salvo `psk.txt`, `venv` y `wheelhouse`):

| Script | Para qué |
| --- | --- |
| `red/ap_up.sh [canal]` · `red/ap_down.sh` | Arrancar o parar el punto de acceso y su DHCP (SEC1) |
| `red/sta_up.sh` · `red/sta_down.sh` | Conectar o desconectar el cliente: `wpa_supplicant` solo en `wtenda` + `dhcpcd` (SEC2) |
| `red/psk.txt` | Contraseña WPA2 (permisos 600; está solo en las placas) |
| `csi/csi_setup.sh <MAC[,MAC]\|todos> [canal/ancho]` | Configurar nexmon en `wlan0`: filtrar por uno o varios emisores, o `todos` (todo el canal) |
| `csi/captura.sh <nombre> <s> [ya\|HH:MM:SS\|epoch] [ping_dst]` | Captura de CSI (tcpdump en el UDP 5500), a una hora común en todos los nodos y con tráfico opcional |
| `csi/pcap_resumen.py <pcap> [s]` | Tramas por MAC, tasa por segundo, RSSI y huecos |
| `csi/csi_espectrograma.py <pcap> [<pcap>…] [--mac] [--fc 0x88] [--modo db\|norm\|agc] [--crudo]` | Espectrograma subportadora × tiempo (PNG + `.npz`) de uno o varios pcap. Se ejecuta con `~/sensado/venv/bin/python`. Ver «Flujo de trabajo de captura» |
| `red/ntp_instalar.sh ap\|nodo` | chrony: el AP es la referencia de hora (PR #9; ya instalado en SEC1 y SEC2) |

## 3. Resultados de las pruebas (datos reales)

### 3.1 Punto de acceso en SEC1 (tarea 2)
- `iw phy`: el Tenda lista el modo AP. Combinaciones: `#{managed, mesh point} ≤ 1, #{AP} ≤ 1, …, total ≤ 4, #channels ≤ 3`.
- Dominio regulatorio: `phy1` es self-managed con `country 00`; el canal 36 está a 20 dBm **sin no-IR**. No hizo falta pasar al canal 1.
- `hostapd`: `AP-ENABLED` en 5180 MHz, 20 MHz, VHT activado. Desde `wlan0` de SEC1 se ve `tfg-star` con señal 100 %.
- Vigilancia de 5 minutos tras el reinicio de SEC1 (15:15–15:20): `hostapd` vivo, interfaz arriba y USB conectado en todo momento. En `dmesg`, ningún ASSERT ni desconexión después de arrancar el AP; las desconexiones USB que aparecen son el cambio de modo normal al arrancar (disco → WiFi). **A diferencia del modo mesh point, el modo AP es estable.**
- El primer intento se cortó a los 240 s porque SEC1 se reinició; no fue un fallo del Tenda.

### 3.2 Cliente en SEC2 (tarea 3)

| Medida | Valor |
| --- | --- |
| Asociación y DHCP | Conectado a 02:00:00:00:00:01 en 5180 MHz; IP 10.20.0.20 en menos de 2 s |
| RSSI (`iw dev wtenda link`) | −47 a −50 dBm al conectar; −39 dBm tras la prueba (placas a menos de 1 m) |
| MCS | VHT-MCS 8, 1 flujo espacial, 78 Mbit/s en TX y RX |
| Ping, 100 paquetes cada 0,5 s | **0 % de pérdidas**; RTT min/media/máx/desv = 0,61 / 2,65 / 56,0 / 9,6 ms |
| iperf3 TCP SEC2 → SEC1 (10 s) | **47,8 Mbit/s** (1 retransmisión) |
| iperf3 TCP SEC1 → SEC2 (10 s, `-R`) | **67,0 Mbit/s** (0 retransmisiones) |

El driver no devuelve `iw station dump` en modo cliente; el RSSI y el MCS salen de `iw link`.

### 3.3 nexmon_csi (tarea 4)
- Configuración: `makecsiparams -c 36/20 -C 1 -N 1 -m <MAC del otro Tenda>`, chanspec `0xd024`. SEC1 filtra por 02:00:00:00:00:02 y SEC2 por 02:00:00:00:00:01.
- `wlan0` está fuera de NetworkManager y no hay `wpa_supplicant` sobre ella. **No se hizo `pkill wpa_supplicant`**: el `wpa_supplicant` del Tenda de SEC2 (`-i wtenda`) sigue intacto.
- Variante de mzakharo: **no hace falta**. El firmware oficial actual ya incluye en la cabecera de 18 bytes el RSSI (byte 2) y el frame control (byte 3), que es lo que aportaba esa variante. El firmware no depende del kernel.

### 3.4 Captura de 60 s (tarea 5)
Ping desde SEC2 cada 10 ms (en la práctica unos 63/s, con 3819 paquetes y 0 % de pérdidas). Las capturas arrancaron con 26 ms de diferencia entre nodos.

| Nodo receptor | Emisor | Tramas CSI | Tasa media (máx./s) | RSSI med (min/máx) | Tipos de trama | Huecos > 100 ms |
| --- | --- | --- | --- | --- | --- | --- |
| SEC1 | 02:..:02 (SEC2) | 3698 | **61,6/s** (64) | −37 dBm (−42/−32) | 3698 datos QoS (97 % de los pings) | 0 (máx. 20 ms) |
| SEC2 | 02:..:01 (SEC1) | 4293 | **71,5/s** (81) | −52 dBm (−70/−40) | 3686 datos QoS + 576 balizas + 31 respuestas a sondeo | 0 (máx. 52 ms) |

Observaciones:
- El RSSI medido con nexmon es unos 15 dB mayor en SEC1 que en SEC2: hay asimetría de potencia o de antena entre los dos Tenda.
- La tasa de CSI la marca el tráfico. Las balizas del AP añaden unas 10 tramas/s solo en el sentido SEC1 → SEC2.
- Pcaps: `sensado/capturas/prueba60_SEC1.pcap` y `prueba60_SEC2.pcap`.

### 3.5 Librerías (tarea 6)

| Opción | Resultado con `prueba60_SEC2.pcap` (4293 tramas) | Veredicto |
| --- | --- | --- |
| nexcsi 0.5.2 | 0,06 s; incluye RSSI, fctl, MAC y secuencia; amplitud idéntica a la del decodificador propio tras `fftshift`. Exige numpy<2 (pip intentaba compilar numpy durante más de 30 min): instalado con `--no-deps`, funciona con numpy 2.2 | Contraste |
| CSIKit 2.5 | 5,2 s (80 veces más lento) y pierde 2 tramas | Comprobaciones puntuales |
| Decodificador oficial | Solo MATLAB (`utils/matlab/csireader.m`) | Referencia |
| WiFiEye / WirelessEye | `CSIServer_ng` compila en la Pi (reenvía el UDP 5500 por TCP 5501). La interfaz es Qt5 y necesita Linux en el PC. Su filtro AGC usa `H' = H·sqrt(10^(RSSI/10)/Σ|H_k|²)` (Ec. 9 de CRISLoc) | Se reutiliza la fórmula |
| csi_collector | Scapy + MATLAB, sin mantenimiento desde 01/2023 | Descartado |

**Recomendación:** un decodificador propio en NumPy con el formato de nexcsi, más la compensación del AGC con la fórmula de WirelessEye, dentro de `csi_matrix.py`.

## 4. Incidencias
1. **Instalación del driver en SEC1:** un `apt-get` de una sesión cerrada se quedó colgado en la pregunta de debconf de `iperf3` y bloqueó dpkg. Se mató (no había desempaquetado nada) y se repitió con `DEBIAN_FRONTEND=noninteractive`.
2. **El instalador de kilam994** necesita ejecutarse desde su carpeta. Su `udevadm trigger` se limitó a dispositivos de bloque.
3. **El Tenda arranca como disco** (`Aic MSC`, `a69c:5723`) la primera vez después de instalar: hay que reenchufarlo. Después cambia solo en cada arranque.
4. **Reloj de SEC1:** sin internet no tiene NTP y llegó a ir 771 s atrasado. Se puso en hora a mano con el de SEC2 (`date -s @epoch`). Para las capturas conjuntas hay que comprobarlo siempre.
5. **Comandos por SSH desde PowerShell 5.1:** las comillas dobles internas se pierden y los `|` se convierten en tuberías en la Pi. Se ejecutaron por error palabras sueltas como comandos, sin daños. Regla: los comandos complejos van en un `.sh` subido con `scp`.
6. **Temperatura:** las placas se calientan con el Tenda y nexmon activos. Conviene disipador o ventilador y vigilar `vcgencmd measure_temp`.

## 5. Pendiente
- [ ] **Tarea 7:** `~/sensado/csi_matrix.py`: decodificar, etiquetar subportadoras (datos, piloto ±7/±21, DC, guardas), comprobar si los pilotos y las nulas del BCM43455c0 traen valores válidos, matriz P[k,t] en dB con rejilla de 10 ms y compensación del AGC por RSSI, guardar `.npy` + JSON + mapa de calor PNG, métricas por ventana de 1 s, y modo en tiempo real desde el UDP 5500.
- [ ] **Tarea 8:** 2 min con los nodos quietos y 2 min con una persona moviéndose entre ellos, en los dos sentidos del enlace. Matrices, mapas de calor y comparación.
- [ ] Generar `~/diag/INFORME_ESTRELLA_CSI.md` en cada nodo y actualizar `SEC2_documentacion.md`.
- [ ] Opcional: servicios systemd para que el AP o el cliente arranquen solos; NTP para SEC1 (por ejemplo, SEC2 como servidor chrony por `tfg-star`).
- [ ] Heredado de SEC2: decidir si se desinstalan los paquetes del kernel 6.18.60.

---

# Guía de despliegue a mano (compañero en SEC1, tú en SEC2)

Todo lo necesario ya está instalado en las dos placas. Tras **cada arranque** hay que levantar a mano el AP, el cliente y el filtro de CSI: nada de eso es persistente. Solo se conservan las reglas de nombre y MAC de `wtenda` y la configuración de NetworkManager.

## Direcciones MAC de los equipos

| Nodo | Interfaz | MAC | Para qué |
| --- | --- | --- | --- |
| SEC1 | `wtenda` (Tenda U11, AP) | **02:00:00:00:00:01** | BSSID de `tfg-star`. Es la MAC emisora de todo lo que manda el AP (balizas, respuestas, datos): **la que se filtra en SEC2** |
| SEC2 | `wtenda` (Tenda U11, cliente) | **02:00:00:00:00:02** | Emisora de lo que manda SEC2: **la que se filtra en SEC1** |
| SEC1 | `wlan0` (BCM43455, nexmon) | dc:a6:32:50:2f:db | Solo recibe (extrae la CSI); no aparece como emisora |
| SEC2 | `wlan0` (BCM43455, nexmon) | e4:5f:01:84:46:f0 | Ídem |
| SEC1 | `eth0` | dc:a6:32:50:2f:da | Cable al PC (SSH) |
| SEC2 | `eth0` | e4:5f:01:84:46:ef | Cable al PC (SSH) |

- Las MAC de `wtenda` las fija la regla `/etc/systemd/network/10-wtenda.link` (02:00:00:00:00:0X, con X el número del nodo; SEC3 y SEC4 tendrán `:03` y `:04`). La MAC «de fábrica» que informa el driver del Tenda no sirve para identificarlo: los dos Tenda han llegado a mostrar la misma (`e8:65:d4:d6:04:18`).
- Hay **dos filtros distintos**:
  1. **nexmon** (`csi_setup.sh <MAC|todos>`): decide de qué emisores extrae CSI el chip. Con `todos` no filtra y entra todo el canal, incluidas las redes vecinas.
  2. **El script de análisis** (`csi_espectrograma.py --mac`): de lo capturado, elige qué emisor dibujar. Si no se le pasa `--mac`, coge **el más frecuente**, porque mezclar emisores en un espectrograma no tiene sentido (cada uno es un canal distinto). Las MAC presentes se ven en la línea `MAC: {...}` de su salida.

## Paso 0. Encender y comprobar (los dos)
1. Conectar cada placa a su PC por Ethernet, con la conexión compartida (ICS) de Windows activa (script de `SEC2_documentacion.md`, «Replicar…», paso 1). Encender **primero SEC1** (es el AP) y luego SEC2.
2. Entrar por SSH:
   - SEC1: `ssh proyecto@SEC1.local`
   - SEC2: `ssh proyecto@SEC2.local`
3. Comprobar el estado (debe salir `wtenda` y `throttled=0x0`):
   ```bash
   ip -br link | grep -E "wtenda|wlan0"
   vcgencmd get_throttled; vcgencmd measure_temp
   timedatectl | grep -E "Local time|synchronized"
   ```
   Si no aparece `wtenda` y `lsusb` muestra `Aic MSC`, reenchufar el Tenda.
4. **Hora:** las dos placas deben tener la misma hora para que las capturas coincidan. Desde el 30/11 lo hace **chrony** (#5): SEC1 sirve su reloj en 10.20.0.1 y SEC2 lo sigue; `sta_up.sh` fuerza la sincronización al conectarse. Comprobar en SEC2 con `chronyc tracking` (`Reference ID … 10.20.0.1`).

## Paso 1. SEC1: levantar el punto de acceso
```bash
sudo bash ~/sensado/red/ap_up.sh 36
sudo tail -n 3 /var/log/tfg-star-hostapd.log     # debe decir AP-ENABLED
```
Para cambiar de canal, por ejemplo al 1 (2,4 GHz): `sudo bash ~/sensado/red/ap_up.sh 1`. El cliente se reconecta solo y la CSI hay que reconfigurarla con el canal nuevo.

## Paso 2. SEC2: conectar el cliente
```bash
sudo bash ~/sensado/red/sta_up.sh                # debe acabar con "wtenda UP 10.20.0.20/24"
iw dev wtenda link                                # SSID tfg-star, signal, MCS
ping -c 10 10.20.0.1
```
La contraseña se lee de `~/sensado/red/psk.txt`, que ya está en las dos placas (es la misma).

## Paso 3. Los dos: activar la CSI en wlan0
Cada nodo filtra por la MAC del Tenda del **otro** nodo:
```bash
# en SEC1
sudo bash ~/sensado/csi/csi_setup.sh 02:00:00:00:00:02 36/20
# en SEC2
sudo bash ~/sensado/csi/csi_setup.sh 02:00:00:00:00:01 36/20
```
Sin filtro de MAC (todo el canal, también redes vecinas):
```bash
sudo bash ~/sensado/csi/csi_setup.sh todos 36/20
```
Sin tráfico propio (sin ping), SEC2 sigue recibiendo las **balizas** del AP (unas 10 por segundo). SEC1, en cambio, necesita que SEC2 transmita algo (p. ej. `ping -i 0.2 10.20.0.1` en SEC2).

Para comprobar que llegan tramas (Ctrl+C para salir):
```bash
sudo tcpdump -i wlan0 -nn dst port 5500 -c 20
```
En SEC2 también hay un visor de texto en tiempo real: `sudo python3 ~/csi_reader.py wlan0`. En SEC1 está en `~/sec2_kit/csi_reader.py`.

## Paso 4. Pruebas de la red
```bash
# SEC1: servidor de rendimiento (deja la terminal ocupada)
iperf3 -s
# SEC2: rendimiento en los dos sentidos y pérdidas
iperf3 -c 10.20.0.1 -t 10
iperf3 -c 10.20.0.1 -t 10 -R
ping -c 100 -i 0.5 10.20.0.1 | tail -n 2
iw dev wtenda link
```

## Paso 5. Captura de CSI simultánea
1. Acordar una hora de inicio, por ejemplo las 17:05:00 (dejad al menos 1 minuto de margen).
2. Lanzar en los dos nodos, antes de esa hora. Cada nodo espera solo hasta la hora acordada:
   ```bash
   # SEC1 (solo captura)
   sudo bash ~/sensado/csi/captura.sh quieto 120 17:05:00
   # SEC2 (captura y genera el tráfico con ping cada 10 ms hacia SEC1)
   sudo bash ~/sensado/csi/captura.sh quieto 120 17:05:00 10.20.0.1
   ```
3. Al acabar, cada nodo imprime el resumen: tramas por segundo, RSSI y huecos. Los ficheros quedan en `~/sensado/capturas/<nombre>_<SEC1|SEC2>.pcap`. Para volver a ver el resumen:
   ```bash
   ~/sensado/venv/bin/python ~/sensado/csi/pcap_resumen.py ~/sensado/capturas/quieto_SEC2.pcap
   ```
   Espectrograma (con el Python del venv, no con `python3` del sistema, que no tiene matplotlib):
   ```bash
   ~/sensado/venv/bin/python ~/sensado/csi/csi_espectrograma.py ~/sensado/capturas/quieto_SEC2.pcap --fc 0x88 --modo agc
   ```
   Para capturar al momento: `captura.sh <nombre> 60 ya [10.20.0.1]`. Sin el último argumento no hay ping: SEC2 solo recibe las balizas del AP (unas 10/s).
4. Experimento previsto (tarea 8): `quieto` 120 s con nadie cerca y `movimiento` 120 s con una persona caminando entre las placas. Anotad la hora y lo que pasa.
5. Pasar los pcaps al PC: `scp proyecto@SEC1.local:sensado/capturas/*.pcap .` (lo mismo con SEC2).

## Flujo de trabajo de captura (R1): configurar → capturar → espectrograma → PC

Resumen en 4 órdenes (SEC2 escuchando al AP de SEC1 en el canal 36 a 20 MHz):
```bash
sudo bash ~/sensado/csi/csi_setup.sh 02:00:00:00:00:01 36/20                 # 1. configurar CSI (MAC, canal, BW)
sudo bash ~/sensado/csi/captura.sh c36_bw20_60s 60 ya 10.20.0.1               # 2. capturar (título, duración, inicio, IP del ping)
~/sensado/venv/bin/python ~/sensado/csi/csi_espectrograma.py ~/sensado/capturas/*.pcap --fc 0x88 --modo agc   # 3. espectrogramas
```
```powershell
scp "proyecto@SEC2.local:sensado/capturas/*_espectrograma.png" .              # 4. en el PC (PowerShell): traer los PNG
```

### 1. Configurar la CSI: `csi_setup.sh <MAC|MAC,MAC|todos> [canal/ancho]` (sudo)
| Parámetro | Valores | Notas |
| --- | --- | --- |
| MAC | MAC del emisor (2.ª dirección 802.11), varias separadas por comas, o `todos` | En la red: AP = `02:00:00:00:00:01`, SEC2 = `:02` (ver «Direcciones MAC»). Con `todos` entra todo el canal, incluidas redes vecinas |
| canal/ancho | `<canal primario>/20`, `/40` u `/80` (por defecto `36/20`) | El canal es el **primario** del emisor; `makecsiparams` calcula el centro. Comprobado: `60/20` → `chanspec 0xd03c` (64 subportadoras), `60/40` → `0xd83e` (128), `60/80` → `0xe23a` (256) |

Hay que lanzarlo **tras cada arranque** (el filtro se pierde) y cada vez que cambie el canal o el ancho.

### 2. Capturar: `captura.sh <título> <duración_s> [inicio] [IP_ping]` (sudo)
| Parámetro | Valores | Notas |
| --- | --- | --- |
| título | texto sin espacios | Nombre del pcap: `~/sensado/capturas/<título>_<SEC1\|SEC2>.pcap`. Recomendado: `<lugar>_c<canal>_bw<ancho>_<duración>[_<filtro>]` |
| duración_s | segundos | Por defecto 60 |
| inicio | `ya` (por defecto), `HH:MM[:SS]` o epoch | Con la misma hora en dos nodos capturan a la vez (hora sincronizada con chrony, #5). Si la hora ya pasó, avisa y no captura |
| IP_ping | IP de destino (opcional) | Ping cada 10 ms durante la captura. **Sin tráfico no hay CSI**: sin ping, SEC2 solo recibe las balizas del AP (~10/s) y SEC1 casi nada |

Comprueba antes que `wlan0` está arriba y fuera de la mesh antigua; al final imprime el resumen (tramas/s por MAC, RSSI, huecos) y da error si hay 0 tramas.

### 3. Espectrograma: `csi_espectrograma.py <pcap> [<pcap> ...] [opciones]`
Con el Python del venv (`~/sensado/venv/bin/python …` o `source ~/sensado/venv/bin/activate` y `python3 …`; el `python3` del sistema no tiene matplotlib). Acepta **varios pcap o comodines** (`~/sensado/capturas/c60_*.pcap`) con las mismas opciones; si uno falla, sigue con los demás.

| Opción | Por defecto | Para qué |
| --- | --- | --- |
| `--mac AA:BB:…` | emisor más frecuente | Qué emisor dibujar (las MAC presentes salen en la línea `MAC: {...}`) |
| `--fc 0x88` | todos | Tipo de trama: `0x88` datos QoS (recomendado), `0x80` balizas, `0x50` respuestas de sondeo |
| `--modo db\|norm\|agc` | `db` | `db`: escala del chip (cambia con el AGC); `norm`: amplitud/máximo por trama; `agc`: **dBm por subportadora** compensando con el RSSI (el más útil para comparar) |
| `--crudo` | no | Todas las subportadoras, sin máscara (para revisar guardas/DC a 40 MHz) |
| `--out carpeta` | junto al pcap | Carpeta de salida |
| `--puerto` | 5500 | Puerto UDP de nexmon |

Salidas: `<pcap>_<mac>[_fcXX][_modo][_crudo]_espectrograma.png` y `.npz` (`P[t,k]`, `t`, `t0`, `k`, `rssi`, `fc`, `seq`, `mac`, `nsub`, `chanspec`). Resumen rápido sin gráfica: `python3 ~/sensado/csi/pcap_resumen.py <pcap> [duración]`.

### 4. Traer resultados al PC (PowerShell, desde la carpeta de destino)
```powershell
scp "proyecto@SEC2.local:sensado/capturas/*_espectrograma.png" .
scp "proyecto@SEC2.local:sensado/capturas/<título>_SEC2.pcap" .      # el pcap, para regenerar en el PC
```
(Para SEC1, `proyecto@SEC1.local:` o `sec1w:`.) En el PC el script funciona igual con un venv (`numpy` y `matplotlib`).

### Lo aprendido en R1 (01/12, SEC2 contra el router de casa)
- **Una sola placa contra un router**: no hace falta SEC1. MAC = BSSID del router en esa banda y canal = su primario; se averiguan escaneando con el Tenda (`sudo ip link set wtenda up; sudo iw dev wtenda scan | grep -E "^BSS|SSID:|freq:|primary channel"`) o en Windows con `netsh wlan show interfaces`. Tráfico: si el PC comparte su WiFi con la placa por cable, `IP_ping = 1.1.1.1` hace que el router transmita al PC; **solo sirve si el PC está en la misma banda** que se captura.
- **40/80 MHz funcionan** (128/256 subportadoras), pero **las balizas solo ocupan su subcanal de 20 MHz** dentro de la rejilla ancha (p. ej. primario 60 en un 80 MHz 52–64: k = 4…60); para ver todo el ancho hacen falta **tramas de datos** (`--fc 0x88`) de un dispositivo conectado en esa banda.
- Máscara: 20 MHz k = −28…27 sin 0; 80 MHz k = −122…−2 y 3…122 (k = +2 fijo); 40 MHz sin comprobar (`--crudo`).
- Las «tramas sin CSI» por número de secuencia no son pérdidas cuando el emisor es un router con varios clientes (lleva un contador por destino).
- Si un script da `Permission denied` al llamarlo sin intérprete: `chmod +x ~/sensado/csi/* ~/sensado/red/*.sh`, o llamarlo con `bash …`/`python3 …`.

## Paso 6. Apagar las placas y cerrar SSH
Orden: **primero SEC1 y después SEC2**. Si solo hay un cable (en SEC2), a SEC1 se llega a través de SEC2 por la WiFi, y ese camino desaparece al apagar SEC2.

**Caso A: cada placa conectada a su PC.** Cada uno, en su propia sesión SSH:
```bash
# SEC1 (compañero)
sudo bash ~/sensado/red/ap_down.sh; sudo poweroff
# SEC2 (tú)
sudo bash ~/sensado/red/sta_down.sh; sudo poweroff
```

**Caso B: solo SEC2 está conectada a un PC.** Hay dos opciones para apagar SEC1:
- Desde el PC configurado (alias `sec1w`, sin contraseña de SSH; pide la de sudo):
  ```powershell
  ssh -t sec1w sudo poweroff
  ```
- Desde una sesión dentro de SEC2, saltando a SEC1 por la WiFi (pide la contraseña SSH de `proyecto` en SEC1 y después la de sudo):
  ```bash
  ssh -t proyecto@10.20.0.1 sudo poweroff
  ```

Después, SEC2:
```powershell
ssh -t proyecto@SEC2.local sudo poweroff
```

**Notas:**
- `poweroff` cierra solo la sesión SSH. Lo normal es que salga `Connection to … closed by remote host`: no es un error. Si una sesión se queda colgada, se cierra con `Enter`, `~` y `.` (en ese orden).
- La placa está apagada cuando el LED verde deja de parpadear (unos 10–20 s). Solo entonces se quita la alimentación. Desenchufar sin apagar puede corromper la tarjeta SD.
- Para comprobar desde el PC que está apagada: `Test-Connection SEC2.local -Count 1 -Quiet` debe devolver `False`.
- Si al apagar había una captura en marcha, el pcap puede quedar incompleto: hay que esperar a que `captura.sh` imprima `fin`.

## Problemas frecuentes

| Síntoma | Causa probable / solución |
| --- | --- |
| No aparece `wtenda`; `lsusb` muestra `Aic MSC` | El Tenda no ha cambiado a modo WiFi: reenchufarlo |
| `sta_up.sh` no conecta | El AP de SEC1 no está levantado, o los `psk.txt` no coinciden. Ver `sudo tail /var/log/tfg-star-wpa.log` |
| `tcpdump` no ve tramas en el puerto 5500 | `wlan0` sigue en la mesh antigua (`iw dev wlan0 info` → `type IBSS`, canal 1): `sudo bash ~/sensado/red/mesh_off.sh` (#19). Si no, falta `csi_setup.sh` tras el arranque, el canal no es el del AP, la MAC es incorrecta o no hay tráfico (lanzar ping) |
| La captura empieza a destiempo | Relojes desincronizados: paso 0.4 |
| Pérdidas o caídas del Tenda | `vcgencmd get_throttled` (alimentación), `vcgencmd measure_temp` (temperatura) y `sudo dmesg \| tail` |
| No se puede entrar en SEC1 desde el PC de SEC2 | Usar `ssh sec1w` (solo en el PC configurado; requiere AP y cliente activos) |
