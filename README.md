# SEC — Red WiFi de Raspberry Pi con sensado CSI

Proyecto de la asignatura **Sistemas Emergentes de Comunicación (SEC)**.

Red WiFi de Raspberry Pi 4B (objetivo: 4 nodos). Cada nodo mide el canal con **CSI**
(nexmon_csi en el chip interno BCM43455c0, `wlan0`). El objetivo es **cambiar de canal
de forma adaptativa** la red entre nodos, que va por un dongle USB Tenda U11 (AIC8800D80).

**Estado (19/11/2026):** red en estrella de 2 nodos funcionando.

| Nodo | Papel | `wtenda` | IP |
| --- | --- | --- | --- |
| SEC1 | Punto de acceso `tfg-star` (canal 36/20 MHz, WPA2) | 02:00:00:00:00:01 | 10.20.0.1 |
| SEC2 | Cliente | 02:00:00:00:00:02 | 10.20.0.20 (DHCP) |

Cada nodo extrae la CSI del otro. La mesh (802.11s/IBSS) se descartó porque el Tenda no la soporta.

## Por dónde empezar

1. [`HANDOFF.md`](HANDOFF.md): traspaso completo (stack, acceso a las placas, decisiones y problemas conocidos).
2. [`CLAUDE.md`](CLAUDE.md): estado detallado de los nodos y reglas fijas al trabajar con las placas.
3. [`docs/INFORME_estrella_CSI.md`](docs/INFORME_estrella_CSI.md): resultados de la red en estrella y guía de despliegue manual.
4. [`docs/SEC2_documentacion.md`](docs/SEC2_documentacion.md): nexmon, batman, réplica de nodos e historial hasta el 18/11.

## Estructura

| Ruta | Contenido |
| --- | --- |
| `sensado/red/` | `ap_up.sh`, `ap_down.sh`, `sta_up.sh`, `sta_down.sh`, `mesh_off.sh` (desactiva la mesh antigua de `wlan0`, #19) (espejo de `~/sensado/red/` en las placas) |
| `sensado/red/` | `ap_up.sh`, `ap_down.sh`, `sta_up.sh`, `sta_down.sh` (espejo de `~/sensado/red/` en las placas). Hora (#5): `chrony_ap.conf`, `chrony_nodo.conf` y `ntp_instalar.sh ap|nodo`; el AP es la referencia y los nodos se sincronizan al conectarse (`sta_up.sh`) |
| `sensado/csi/` | `csi_setup.sh`, `captura.sh`, `pcap_resumen.py` (espejo de `~/sensado/csi/`) y `csi_espectrograma.py` (mapa de calor subportadora × tiempo de un pcap: modos `db`, `norm` y `agc` en dBm por subportadora; ver su cabecera). Flujo de trabajo completo (configurar → capturar → espectrograma → PC) en `docs/INFORME_estrella_CSI.md`, «Flujo de trabajo de captura» |
| `sensado/capturas/` | Capturas CSI de prueba de 60 s (19/11) y sus logs |
| `sensado/evaluacion_librerias.md` | Comparativa de CSIKit, nexcsi, WiFiEye y csi_collector |
| `kit/debs/` | Paquetes para instalar sin internet en las placas (Debian 13 arm64) con `SHA256SUMS`: `chrony` |
| `kit/sec2_kit/` | Kit de réplica: firmware nexmon ya compilado, `nexutil`, `makecsiparams`, `csi_reader.py`. **No ejecutar `instalar_nodo.sh` entero** (toca netplan y monta IBSS, que está obsoleto) |
| `diag/SEC1/`, `diag/SEC2/` | Copia de los diagnósticos numerados `~/diag/NN_*.txt` de cada placa |
| `docs/` | Informes; `docs/obsoleto/` guarda el PDF del 10/11, desactualizado |

## Próximos pasos

La hoja de ruta (R1–R7) está en `HANDOFF.md` §8 y en las *issues* con la etiqueta `hoja-de-ruta`. La etiqueta `resp:*` indica quién hace cada tarea: el equipo, los agentes o ambos.

## Entorno en el PC (análisis de pcaps sin las placas)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install numpy scipy matplotlib
pip install --no-deps nexcsi==0.5.2 CSIKit==2.5
python sensado/csi/pcap_resumen.py sensado/capturas/prueba60_SEC2.pcap 60
# Resultado esperado: tramas CSI 4293 en 60.0 s (71.5/s)
```

## Secretos (nunca en el repo)

- Contraseña WPA2 de `tfg-star`: `~/sensado/red/psk.txt`, solo en las placas (está en el `.gitignore`).
- Contraseña del usuario `proyecto` y claves SSH: las tiene el equipo y no se versionan.
