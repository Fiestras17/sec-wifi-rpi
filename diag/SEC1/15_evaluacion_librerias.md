# Evaluación de librerías CSI (19/11/2026, SEC2 y SEC1)

Entorno: venv `~/sensado/venv` (`--system-site-packages`, numpy 2.2.4 del sistema), Python 3.13.5. En SEC1 se instaló sin internet desde `~/sensado/wheelhouse` (descargada en SEC2).
Prueba: `~/sensado/capturas/prueba60_SEC2.pcap` (4293 tramas, 64 subportadoras).

| Opción | Estado en la Pi 4 / kernel 6.18.50 | Resultado de la prueba | Valoración |
| --- | --- | --- | --- |
| nexcsi 0.5.2 (nexmonster) | Fija `numpy<2` en sus metadatos: pip intentaba compilar numpy 1.x (más de 30 min). Instalado con `--no-deps`: funciona con numpy 2.2 | 4293 tramas en 0,06 s; campos rssi, fctl, mac, seq, css y csp; amplitud idéntica a la del decodificador propio tras aplicar `fftshift` | Rápido, vectorizado y con RSSI |
| CSIKit 2.5 | Se instala; sus dependencias (scikit-learn, pandas, PyWavelets) no hacen falta para leer | 4291 tramas (pierde 2) en 5,2 s (80 veces más lento); `rssi` correcto; `get_CSI(metric="amplitude")` devuelve dB | Útil para contrastar resultados y para otros formatos (Intel, Atheros). No sirve como base en tiempo real |
| Decodificador oficial (seemoo-lab/nexmon_csi, 1232edf) | Solo trae MATLAB (`utils/matlab/csireader.m`, `readpcap.m`); no hay decodificador en Python | — | Referencia del formato |
| WiFiEye / WirelessEye (pkindt, 398b092, 02/2024) | `CSIServer_ng` compila en la Pi sin cambios (`gcc -lpthread`): reenvía el UDP 5500 por TCP 5501 y no depende del kernel. La interfaz *Studio* es Qt5 y requiere Linux en el PC (el PC del proyecto es Windows) | No se ha ejecutado la interfaz | Interesa su filtro `AGCCompensation.c`: Ec. (9) de CRISLoc, `s = sqrt(10^(RSSI/10) / Σ|H_k|²)`, `H' = s·H`. **Se reimplementa en csi_matrix.py** |
| csi_collector (knu-wcsl, 3ad674f, 01/2023) | Python + Scapy, cliente/servidor, guarda texto y analiza en MATLAB; configura con `nexutil` como nosotros | No se ha ejecutado | Sin mantenimiento. Su idea (recoger en un servidor) se cubre con `captura.sh` + copia de pcaps, o con un reenvío UDP a SEC2 |

## Recomendación
Base: **un decodificador propio en NumPy con el mismo formato que nexcsi** (cabecera de 18 B + int16 I/Q, `fftshift`), dentro de `csi_matrix.py`. Motivos: velocidad similar a nexcsi, sin dependencias frágiles (nexcsi exige numpy<2), control de pilotos y nulas, y RSSI para la compensación del AGC (la fórmula de WirelessEye). nexcsi queda instalado para validación cruzada automática y CSIKit para comprobaciones puntuales.
