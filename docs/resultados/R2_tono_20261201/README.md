# R2 (#11): tono continuo con el ADALM-Pluto. Primeras pruebas (01/12/2026, 01:35 y 01:42)

**Montaje:** SEC2 sola, en casa, escuchando al router doméstico (BSSID `6c:4f:89:67:91:71`, 2,4 GHz, **canal 3**, 20 MHz). El tráfico lo genera un ping cada 10 ms a 1.1.1.1: el PC comparte su WiFi con SEC2 por cable, así que el router le transmite al PC. El Pluto, conectado al PC por USB, emite un tono continuo con su DDS en **k = +10** (2422 + 3,125 = **2425,125 MHz**). Script: `sensado/interferencia/pluto_tono.py`.

**Protocolo:** captura de 60 s (`captura.sh … 60 HH:MM:SS 1.1.1.1`) y tono a la misma hora con `--off 20 --on 20`: **sin tono 0–20 s, con tono 20–40 s y sin tono 40–60 s**. Relojes sincronizados por NTP en el PC y en SEC2 (en SEC2, con `chronyc add server`). Los registros del Pluto (`pluto_g60.log` y `pluto_g30.log`) confirman el encendido y el apagado a los 20,0 s y 40,0 s de captura.

## Resultados
| Prueba | Ganancia TX | Tramas CSI (datos) | Tramas/s con / sin tono | RSSI con / sin tono | Cambio en k=+10 con tono (media / desviación, modo `db`) | Ídem en subportadoras vecinas (k=5, 6, 14, 15) |
| --- | --- | --- | --- | --- | --- | --- |
| `tono_c3_k10_g60_60s` | −60 dB | 7391 (125/s) | 132 / 121 | −50,8 / −51,1 dBm | −0,19 / −0,39 dB | −0,18 / −0,38 dB |
| `tono_c3_k10_g30_60s` | −30 dB | 6062 (101/s) | 98 / 105 | −54,6 / −53,9 dBm | −0,16 / −0,54 dB | −0,17 / −0,55 dB |

**En ninguna de las dos pruebas hay efecto localizado en k = +10.** Los cambios son iguales en k = +10 que en las vecinas y del orden de las variaciones naturales del canal. Los espectrogramas no muestran ninguna franja entre los segundos 20 y 40. Las bandas verticales que se ven son cambios del propio canal (movimiento, AGC).

| | Modo `agc` (dBm por subportadora) | Modo `db` (escala del chip) |
| --- | --- | --- |
| −60 dB | ![](tono_c3_k10_g60_60s_SEC2_6c4f89679171_fc88_agc_espectrograma.png) | ![](tono_c3_k10_g60_60s_SEC2_6c4f89679171_fc88_espectrograma.png) |
| −30 dB | ![](tono_c3_k10_g30_60s_SEC2_6c4f89679171_fc88_agc_espectrograma.png) | ![](tono_c3_k10_g30_60s_SEC2_6c4f89679171_fc88_espectrograma.png) |

## Por qué no se ve: el tono era demasiado débil
Comprobación posterior con el **propio receptor del Pluto** (LO 2422 MHz, ganancia RX 20 dB, a centímetros del TX). Altura del pico en +3,125 MHz sobre el ruido:

| Ganancia TX | Pico sobre el ruido |
| --- | --- |
| sin tono | 9,1 dB (ruido) |
| −60 dB | 9,8 dB (indistinguible) |
| −30 dB | 9,1 dB (indistinguible) |
| **−10 dB** | **34,6 dB** (tono claro, en +3,1248 MHz) |

Con −60 y −30 dB el tono no se distingue ni a centímetros del Pluto, así que en SEC2 quedaba muy por debajo de la señal del router (unos −51 a −54 dBm). **Las pruebas son válidas como referencia «sin interferencia efectiva»**, pero para R2 hay que emitir a **−10 dB o más**. Pendiente: comprobar que el Pluto tiene antena en el puerto **TX** y anotar la distancia Pluto–SEC2.

## Incidencias
- **El router cambió solo del canal 4 al 3** (selección automática de canal). La primera captura de las 01:31 salió con 0 tramas. Antes de cada prueba hay que comprobar el canal (`netsh wlan show interfaces` en el PC) o fijarlo en el router.
- **Sin SEC1, SEC2 no tiene hora.** chrony solo tiene SEC1 como fuente e iba 5 h 24 min atrasada. Se arregla con `sudo chronyc add server time.cloudflare.com iburst && sudo chronyc makestep` (no persiste tras reiniciar).
- Las «tramas sin CSI» por número de secuencia no son pérdidas: el router lleva un contador por destino.

## Siguientes pasos propuestos
1. Repetir con `--ganancia -10` y `0`, anotando la distancia y si hay antena en TX.
2. Una vez visible la franja: barrido de potencia (−20, −10, −5, 0) y de posición (`--k -15`, `--k 3`, y entre dos subportadoras para ver el reparto).
3. Comparar los modos `db` y `agc`: con el tono fuerte, el RSSI lo incluye y la compensación `agc` sobrestima el nivel.

## Ficheros
- pcaps: `sensado/capturas/tono_c3_k10_g{60,30}_60s_SEC2.pcap` (+ `_ping.txt` y `_salida.txt`).
- Espectrogramas: esta carpeta. Para regenerarlos: `python sensado/csi/csi_espectrograma.py sensado/capturas/tono_c3_*.pcap --mac 6c:4f:89:67:91:71 --fc 0x88 --modo agc`.
