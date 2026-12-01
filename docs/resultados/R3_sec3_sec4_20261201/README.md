# R3 (#12): SEC3 y SEC4. Captura simultánea de prueba (01/12/2026, 21:05)

**Montaje:** SEC3 y SEC4 en casa, cada una con su cable a un adaptador USB-Ethernet del PC (SEC3 192.168.137.3 con internet; SEC4 192.168.138.4 sin internet). Las dos escuchan con nexmon al router doméstico (BSSID `6c:4f:89:67:91:71`, 2,4 GHz, canal 4, 20 MHz). Captura de 30 s programada a la misma hora (`captura.sh simult_c4_30s 30 21:05:28`). **Solo SEC3 genera tráfico** (ping cada 10 ms a 1.1.1.1, que sale por el PC y su WiFi). SEC4 escucha las mismas respuestas que el router manda al PC.

## Resultados
| | SEC3 | SEC4 |
| --- | --- | --- |
| Tramas de datos con CSI | 2966 (98,9/s) | 2924 (97,5/s) |
| RSSI medio | −47,7 dBm | −50,2 dBm |
| Huecos > 100 ms | 0 | 1 (144 ms) |
| Arranque de la captura | 21:05:28.052 | 21:05:28.008 |

- **La misma trama vista por las dos placas: 2878 tramas (97 % de las de SEC3, 98 % de las de SEC4)**, emparejadas por número de secuencia y hora.
- **Reloj de SEC4: −77 ms respecto al de SEC3.** SEC4 no tiene internet ni AP, así que chrony no tiene fuente y su reloj deriva. Una vez corregido ese desfase, las marcas de tiempo de las tramas comunes coinciden con 0,7 ms de dispersión. Hasta que SEC4 tenga fuente de hora (el AP de SEC1 en la estrella), conviene alinear las capturas por número de secuencia y no por hora.
- **Correlación media entre el perfil por subportadora de la misma trama en las dos placas: +0,90.** Están cerca una de otra y el perfil en campana del router (visto también en SEC2 el 30/11) es común a las dos. Las diferencias muestran que cada placa ve un canal propio.

| SEC3 | SEC4 |
| --- | --- |
| ![](simult_c4_30s_SEC3_6c4f89679171_fc88_agc_espectrograma.png) | ![](simult_c4_30s_SEC4_6c4f89679171_fc88_agc_espectrograma.png) |

## Conclusión
SEC3 y SEC4 capturan CSI correctamente y a la vez, y se puede trabajar con las dos en paralelo desde el PC. Para cerrar R3 falta copiar `psk.txt` y probarlas como clientes de `tfg-star` contra el AP de SEC1 (y con ello la hora por chrony).

Ficheros: los pcaps y los espectrogramas (modo `agc`, `--fc 0x88`) están en esta carpeta.
