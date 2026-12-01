# R2 (#11): tono continuo con el ADALM-Pluto y su efecto en la CSI (01/12/2026)

**Montaje:** SEC2 sola, en casa, escuchando al router doméstico (BSSID `6c:4f:89:67:91:71`, 2,4 GHz, **canal 3**, 20 MHz). El tráfico lo genera un ping cada 10 ms a 1.1.1.1: el PC comparte su WiFi con SEC2 por cable, así que el router le transmite al PC. El Pluto, conectado al PC por USB y **muy cerca de SEC2**, emite un tono continuo con su DDS en **k = +10** (2422 + 3,125 = **2425,125 MHz**). Script: `sensado/interferencia/pluto_tono.py`.

**Protocolo (todas las pruebas):** captura de 60 s (`captura.sh … 60 HH:MM:SS 1.1.1.1`) y tono a la misma hora con `--off 20 --on 20`: **sin tono 0–20 s, con tono 20–40 s y sin tono 40–60 s**. Relojes sincronizados por NTP en el PC y en SEC2. Los registros del Pluto (`pluto_g*.log`) confirman el encendido y el apagado a los 20,0 s y 40,0 s de captura. Se analizan solo las tramas de datos del router (`--fc 0x88`).

## Resultado principal
El tono **aparece en la CSI como una franja en k = +10 justo en la ventana 20–40 s**, y su efecto crece con la potencia del Pluto hasta bloquear la recepción.

| Prueba | Ganancia TX | Tramas/s antes / con tono / después | Desvío de k=+10 respecto a sus vecinas* antes / con tono / después | Lectura |
| --- | --- | --- | --- | --- |
| `g60` | −60 dB | 115 / 140 / 128 | 0,09 / 0,09 / 0,09 dB | Sin efecto |
| `g30` | −30 dB | 108 / 103 / 101 | 0,10 / **0,27** / 0,16 dB | Apenas perceptible (no se ve en la imagen) |
| `g20` | −20 dB | 100 / 136 / 99 | 0,16 / **1,16** / 0,15 dB | **Franja clara en k=+10**, sin pérdida de tramas |
| `g10` | −10 dB | 99 / **6** / 85 | 0,15 / **6,35** / 0,18 dB | **Bloqueo**: casi no se recibe nada; en lo poco que llega, franja fuerte; se recupera al apagar |
| `g0` | 0 dB | 132 / **0** / (no válido) | 0,13 / – / – | Bloqueo total; además el PC se pasó a la red de 5 GHz y la parte posterior **no es válida** (ver incidencias) |

\* Mediana, por trama, de |P₁₀ − (P₉ + P₁₁)/2| en modo `db`: mide cuánto se separa k = +10 de sus vecinas y no le afectan las variaciones que mueven todo el espectro.

### Espectrogramas
| | Modo `db` (escala del chip) | Modo `agc` (dBm por subportadora) |
| --- | --- | --- |
| **−20 dB** (franja clara) | ![](tono_c3_k10_g20_60s_SEC2_6c4f89679171_fc88_espectrograma.png) | ![](tono_c3_k10_g20_60s_SEC2_6c4f89679171_fc88_agc_espectrograma.png) |
| **−10 dB** (bloqueo) | ![](tono_c3_k10_g10_60s_SEC2_6c4f89679171_fc88_espectrograma.png) | ![](tono_c3_k10_g10_60s_SEC2_6c4f89679171_fc88_agc_espectrograma.png) |
| −30 dB (referencia) | ![](tono_c3_k10_g30_60s_SEC2_6c4f89679171_fc88_espectrograma.png) | ![](tono_c3_k10_g30_60s_SEC2_6c4f89679171_fc88_agc_espectrograma.png) |
| −60 dB (referencia) | ![](tono_c3_k10_g60_60s_SEC2_6c4f89679171_fc88_espectrograma.png) | ![](tono_c3_k10_g60_60s_SEC2_6c4f89679171_fc88_agc_espectrograma.png) |

### Interpretación
- **La franja cae exactamente en k = +10**, así que el reparto de subportadoras y la frecuencia del Pluto son correctos (el error del oscilador no la desplaza a la vecina).
- **La franja «parpadea» de una trama a otra**, alternando colores. Es lo esperado: la CSI se estima con el preámbulo de cada trama y el tono se suma con una fase distinta cada vez, así que esa subportadora cambia aleatoriamente. Esa variabilidad localizada, más que un nivel fijo, es la huella del tono continuo.
- **Por encima de un umbral (entre −20 y −10 dB, con los equipos muy cerca) el tono deja de verse como franja y pasa a bloquear la recepción**: el receptor (AGC/sincronización) no decodifica las tramas y desaparece la CSI. Para la CNN (R6), las dos firmas son útiles: franja estrecha con potencia moderada y caída de tramas con potencia alta.
- A −20 dB sube la tasa de tramas durante el tono (100 → 136/s). Probablemente son retransmisiones del router porque el PC recibe peor; no está comprobado. Hay que tenerlo en cuenta al comparar tasas.
- Comprobación con el propio receptor del Pluto (a centímetros): el tono se distingue del ruido solo a partir de −10 dB (34,6 dB por encima). A −60 y −30 dB el tono emitido es muy débil, lo que cuadra con el efecto nulo o mínimo de esas dos pruebas.

## Incidencias
- **El router cambió solo del canal 4 al 3** antes de la primera prueba (selección automática de canal), y la captura de las 01:31 salió con 0 tramas. Antes de cada prueba hay que comprobar el canal (`netsh wlan show interfaces` en el PC) o fijarlo en el router.
- **Prueba de 0 dB:** con el tono, el enlace de 2,4 GHz del PC empeoró y el PC se cambió a la red de 5 GHz del router (`DIGIFIBRA-PLUS-5EB5`, canal 60). A partir de ahí el router ya no transmite al PC en 2,4 GHz y SEC2 no recibe tramas, ni siquiera después de apagar el tono. Solo son válidos los 20 s iniciales y el bloqueo al encender. Para repetirla, hay que impedir que el PC cambie de banda (desactivar temporalmente la conexión automática a la red de 5 GHz) o generar el tráfico con un dispositivo fijo en 2,4 GHz.
- **Sin SEC1, SEC2 no tiene hora:** chrony solo tiene SEC1 como fuente e iba 5 h 24 min atrasada. Se arregla con `sudo chronyc add server time.cloudflare.com iburst && sudo chronyc makestep` (no persiste tras reiniciar).
- Las «tramas sin CSI» por número de secuencia que da `csi_espectrograma.py` no son pérdidas: el router lleva un contador por destino.

## Siguientes pasos propuestos
1. Barrido fino entre −20 y −10 dB (−18, −15, −12) para localizar el umbral de bloqueo, anotando la distancia Pluto–SEC2.
2. Otras posiciones con −20 dB: `--k -15`, `--k 3` y una frecuencia entre dos subportadoras (`--k 10.5`) para ver cómo se reparte.
3. Repetir 0 dB con el PC fijo en 2,4 GHz.
4. Con esto, preparar las muestras de la clase «tono» y la referencia «sin interferencia» para R6 (#15).

## Ficheros
- pcaps: `sensado/capturas/tono_c3_k10_{g60,g30,g20,g10,g0}_60s_SEC2.pcap` (+ `_ping.txt` y `_salida.txt`).
- Espectrogramas y registros del Pluto: esta carpeta. Para regenerarlos: `python sensado/csi/csi_espectrograma.py sensado/capturas/tono_c3_*.pcap --mac 6c:4f:89:67:91:71 --fc 0x88 --modo db` (y `--modo agc`).
