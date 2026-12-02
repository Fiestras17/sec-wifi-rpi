# Interferencias con el ADALM-Pluto (R2 #11, R5 #6, R6 #15)

Scripts que se ejecutan **en el PC** con el Pluto conectado por USB (red `192.168.2.1`, unidad `PlutoSDR`).

| Script | Qué hace |
| --- | --- |
| `pluto_tono.py` | Tono continuo (CW) en una subportadora de un canal WiFi, con horario de encendido y apagado |
| `pluto_interferencia.py` | Tono, multitono, barrido (chirp) o ruido de banda ancha, con el mismo horario. Añadido el 02/12 tras la prueba de jamming de R5 (ver más abajo y `HANDOFF.md` §8) |

## Preparar el PC (una vez)
1. venv con las librerías (en el clon del repo):
   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\python -m pip install numpy matplotlib "pylibiio==0.25" pyadi-iio
   ```
2. **libiio para Windows** (`pyadi-iio` la necesita): descargar `Windows.zip` de libiio **v0.26** desde la página oficial de versiones de Analog Devices (github.com/analogdevicesinc/libiio, *releases*, v0.26) y copiar el contenido de `Windows-VS-2022-x64\*.dll` en **`.venv\libiio\`**. `pluto_tono.py` la busca ahí (o en la carpeta indicada en `LIBIIO_DIR`), así que no hace falta instalar nada en el sistema. `pylibiio==0.25` es la que encaja con esa DLL; la 1.0 pide libiio 1.x.
3. Comprobar: `.\.venv\Scripts\python sensado\interferencia\pluto_tono.py --info` debería mostrar algo como `Pluto ip:192.168.2.1: TX LO … MHz, tasa … MS/s, ganancia TX … dB`.

Rango del Pluto de fábrica (AD9363): 325 MHz–3,8 GHz, así que 2,4 GHz funciona tal cual. Para 5 GHz, ver la issue #6 (modo AD9364).

## `pluto_tono.py`
```powershell
.\.venv\Scripts\python sensado\interferencia\pluto_tono.py --canal 4 --k 10 --ganancia -60                      # ya, hasta Enter
.\.venv\Scripts\python sensado\interferencia\pluto_tono.py --canal 4 --k 10 --ganancia -60 --inicio 18:30:00 --off 20 --on 20
```
| Opción | Por defecto | Notas |
| --- | --- | --- |
| `--canal` | 4 | Canal WiFi; LO en su centro (canal 4 = 2427 MHz) |
| `--k` | 10 | Subportadora del tono: f = centro + k × 312,5 kHz (k=10 → 2430,125 MHz). Evitar 0 (DC) y ±7/±21 (pilotos) |
| `--ganancia` | −60 | Ganancia de TX, de −89 (mínimo) a 0 dB. Empezar bajo y subir de 10 en 10 |
| `--inicio` | `ya` | `ya`, `HH:MM[:SS]` o epoch (igual que `captura.sh`) |
| `--off` / `--on` | 0 / 0 | Segundos sin tono antes de encender / con tono (`--on 0` = hasta Enter) |
| `--uri` | `ip:192.168.2.1` | |
| `--info` | | Solo muestra el estado del Pluto |

Imprime con hora (epoch) cada encendido y apagado, y **siempre apaga el tono al salir** (fin, Enter, Ctrl+C o error): DDS desactivado y ganancia −89 dB. El oscilador del Pluto tiene unas ±25 ppm (±60 kHz a 2,4 GHz): el tono puede caer entre dos subportadoras.

Probado el 01/12 en el PC: conexión, canal 4 k=+10 a −89 dB durante 2 s, y apagado.

## Prueba R2 (una placa + tono)
**Relojes:** para usar la misma `--inicio` en el PC y en la placa, la hora de la placa tiene que ser la real. Sin SEC1, chrony no tiene fuente (el 01/12 SEC2 iba 5 h 24 min atrasada). En casa, con la conexión compartida del PC:
```bash
sudo chronyc add server time.cloudflare.com iburst && sleep 8 && sudo chronyc makestep && date
```
(No persiste tras reiniciar). Alternativa sin relojes: lanzar la captura con `ya` y, justo después, el tono con `--off 20 --on 20`; los bordes se ven en el espectrograma.

Ejemplo con el router de casa en el canal 4 (PC en la misma red, para que el ping genere tramas de datos):
```bash
# SEC2
sudo bash ~/sensado/csi/csi_setup.sh <BSSID_router_2G4> 4/20
sudo bash ~/sensado/csi/captura.sh tono_c4_k10_g60_60s 60 18:30:00 1.1.1.1
```
```powershell
# PC (Pluto): 20 s sin tono, 20 s con tono, 20 s sin tono
.\.venv\Scripts\python sensado\interferencia\pluto_tono.py --canal 4 --k 10 --ganancia -60 --inicio 18:30:00 --off 20 --on 20
```
```bash
# SEC2: espectrogramas en los dos modos
~/sensado/venv/bin/python ~/sensado/csi/csi_espectrograma.py ~/sensado/capturas/tono_c4_*.pcap --mac <BSSID_router_2G4> --fc 0x88 --modo agc
~/sensado/venv/bin/python ~/sensado/csi/csi_espectrograma.py ~/sensado/capturas/tono_c4_*.pcap --mac <BSSID_router_2G4> --fc 0x88 --modo db
```
Qué se espera: una franja en k ≈ +10 entre los segundos 20 y 40, **muy variable de trama a trama** (el tono se suma al preámbulo con fase distinta en cada trama); con potencia alta, el AGC baja la ganancia (en `db` cae todo el espectro) y la compensación `agc` sobrestima el nivel porque el RSSI incluye el tono; si es muy fuerte, menos tramas con CSI. Repetir variando `--ganancia` (−60, −40, −20…) y `--k`.

## `pluto_interferencia.py` y el jamming de R5 (02/12)
Probado en una red de pruebas aislada (SEC3 de AP, SEC4 de cliente), sin tocar `tfg-star`. Detalle completo en `HANDOFF.md` §8; resumen:

- **Lo que decide si corta el enlace es el RSSI, no el tipo de interferencia.** Con el enlace muy fuerte (−33 dBm, equipos a 1 m) nada cortaba el ping, solo degradaba la CSI. Separando los equipos a −54 dBm, sí se cortó.
- **A ese RSSI, lo que corta es que la energía llegue, con potencia suficiente, a una subportadora piloto (k=±7 o k=±21):** `--tipo tono --ganancia 0` sobre cualquiera de los 4 pilotos corta el enlace por completo mientras dura (probado sostenido 60 s → corte de 66,7 s). `--tipo ruido --ancho 18 --ganancia 0` (todo el canal) también, porque de paso cruza los pilotos.
- **Lo que no corta:** ruido estrecho que no llega a ningún piloto (p. ej. `--ancho 2 --desplaz 0`), y `--tipo multitono` (la potencia se reparte entre los tonos y cada uno queda demasiado débil).
- El corte dura lo que dura la interferencia más el tiempo de reconexión de `wpa_supplicant` (~5-7 s): no es un ciclo que se recupere solo mientras el Pluto sigue encendido.

Pendiente: repetir con `tfg-star` montada (SEC1 de AP) para confirmar que corta también la red de producción.
