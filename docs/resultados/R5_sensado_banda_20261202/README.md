# R5 (#6): sensado de la banda de 2,4 GHz en el AP para el salto de canal (02/12/2026)

Sesión de Fiestras17 con su agente en SEC1. **Es un estudio previo para R5 (#6), no cierra la issue.** Recoge las decisiones de diseño y qué radio puede medir la ocupación de cada canal.

## 1. Premisas decididas
1. **Quien decide el salto es el AP (SEC1).** Elige el canal en 2,4 GHz.
2. **Interferencia TOTAL:** en el canal afectado no se puede transmitir ni recibir nada. Por tanto **el CSA (`hostapd_cli chan_switch`) no sirve como mecanismo principal**: el aviso no llegaría a los clientes. Sí sirve si se salta *antes* de perder el enlace (p. ej. con −20 dB en R2 la CSI ya se degrada y el enlace sigue vivo; con −10 dB se cae).
3. **Los clientes buscan solos el canal nuevo.** Esto ya funciona sin cambios: `sta_up.sh` lanza `wpa_supplicant` **sin `freq_list` ni `scan_freq`**. Al perder las balizas del AP, recorre todos los canales, encuentra `tfg-star` en el canal nuevo y se reasocia (más DHCP). Hay un corte de varios segundos.
4. **No vale una rotación fija 1 → 6 → 11.** Supone que la interferencia cae justo en uno de esos canales. Ejemplo: si hay emisiones en los canales 2 y 7, el 1 y el 6 quedan inservibles, el 11 roza el borde del 7 y **el 13 está limpio, pero la rotación nunca lo prueba**. Hay que **medir los 13 canales** y elegir la ventana de 20 MHz más limpia. La rotación fija solo sirve para probar el mecanismo de salto.

Datos de referencia:
- En España (región `ES`, `DFS-ETSI`) se pueden usar los canales **1–13**; el 14 no.
- Los canales están separados 5 MHz y cada uno ocupa unos 20 MHz. Un canal se solapa con ±4 canales.

## 2. ¿Qué radio puede medir la ocupación por canal?
Hace falta que el driver dé `iw survey dump` con tiempo ocupado (CCA) y/o ruido. Con eso, `hostapd` puede usar su **ACS** (`channel=acs_survey`), que mide la banda y elige el canal solo.

| Radio | Chip / driver | `iw survey dump` | CSA (`channel_switch`) | Diagnóstico |
| --- | --- | --- | --- | --- |
| `wlan0` (placa, nexmon) | Broadcom BCM43455c0, `brcmfmac` + nexmon_csi 7.45.189 | ❌ nada | – | diag 19, 20 |
| Tenda U11 (AP hasta hoy) | AIC 8800D80, driver DKMS `aic8800` | ⚠️ lista los canales **sin datos** | ✅ | (comprobado en vivo) |
| TP-Link `2357:0138` (de SEC3) | Realtek, `rtw88_8822bu` | ❌ nada | ❌ | (comprobado en vivo) |
| **Archer T2U (de SEC4)** | **MediaTek MT7610U, `mt76x0u`** | ✅ **tiempo activo/ocupado por canal**, 2,4 y 5 GHz | ✅ | **diag 20b** |

### wlan0 con nexmon: ninguna forma de medir (diag 19 y 20)
- `nexutil -k<canal>/20` **sí cambia de canal** del 1 al 13 (el chanspec se confirma).
- Ruido de fondo (`WLC_GET_PHY_NOISE`, ioctl 135): **siempre 0**, en modo normal, monitor y promiscuo. Lo más probable es que el firmware solo lo mida asociado a una red.
- `chanim_stats` (ioctl 262) y los contadores `nexutil -w` **se cuelgan**: sin respuesta y cortados por `timeout 5`. Los ficheros de contadores quedan vacíos.
- `nexutil` sin `sudo` se cuelga indefinidamente: usar siempre `sudo timeout …`.
- La CSI tampoco sirve para explorar otros canales: solo hay CSI si llegan tramas WiFi. Un canal vacío y uno bloqueado por interferencia no-WiFi se ven igual (0 tramas).

### MT7610U: sí mide (diag 20b)
Captura de SEC1 a las 16:40, todavía como `wlan1`, con datos del último escaneo de NetworkManager (unos 65 ms por canal):

| Canal | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Ocupado | 5 % | 8 % | 3 % | 6 % | 31 % | **54 %** | 41 % | 8 % | 5 % | 11 % | 17 % | 22 % | 15 % |

Un escaneo anterior, a las 16:37, dio 77 % en el canal 6 y 3 % en el 3 y el 13. En el laboratorio hay una red ajena fuerte en torno al canal 6.

- No da `noise` en dBm, solo **tiempo activo/ocupado**. Es lo que usa el ACS de `hostapd`.
- El tiempo ocupado (CCA) cuenta cualquier energía, también la no-WiFi del Pluto. Pero la energía no-WiFi solo cuenta por encima de su umbral (CCA-ED, unos −62 dBm a 20 MHz). Con una interferencia total se supera de sobra. Una interferencia débil no-WiFi puede no verse.
- Pendiente de comprobar: que el ACS de `hostapd` 2.10 funcione con este driver. Probar `channel=acs_survey`, `chanlist=1-13` y quizá `acs_num_scans`.

## 3. Flujo propuesto para R5
1. **Detectar** que el canal ha muerto: CSI y tramas de los clientes a 0 y/o ocupación del canal actual cerca del 100 %.
2. **Medir la banda** con el MT7610U: `iw scan` y `survey dump`, o directamente el ACS.
3. **Elegir** el canal: menor ocupación, teniendo en cuenta los solapes (un canal ve ±4 vecinos). El ACS ya los tiene en cuenta en 2,4 GHz.
4. **Volver a levantar el AP** en ese canal: `ap_down.sh` + `ap_up.sh <canal>`, o `ap_up.sh` con ACS. Sin CSA, por la premisa 2.
5. **Los clientes se reasocian solos** (premisa 3).
6. **Cada nodo reconfigura nexmon:** lee su canal nuevo con `iw dev wtenda info` y relanza `csi_setup.sh <MAC> <canal>/20`. Sin esto, `wlan0` sigue en el canal viejo y no llega CSI.

Opcional para el caso no total: CSA si se detecta la degradación antes de perder el enlace, o un canal de reserva repartido de antemano mientras hay enlace.

## 4. ⚠️ Cambio de hardware (02/12)
- **SEC1 lleva ahora el Archer T2U (MT7610U) de SEC4** como adaptador del AP. El Tenda U11 queda fuera.
- El TP-Link `2357:0138` de SEC3 se probó en SEC1 y se descartó (sin survey ni CSA).
- **SEC3 y SEC4 tienen que recuperar o recibir adaptador** antes de seguir con R3 (#12). Hay que acordar el reparto, por ejemplo el Tenda para SEC4. Al cambiar el adaptador hay que revisar la regla `.link` de cada placa.
- La regla `.link` de SEC1 (`Driver=usb`) no reconoce el `mt76x0u`: sale como `wlan1` con la MAC de fábrica. Se arregla con `red/wtenda_link.sh 01` (ver §4b).
- Hasta que se ejecute el diag 21, **SEC1 no tiene AP**.

## 4b. Scripts actualizados para el adaptador nuevo (desplegados en SEC1 el 02/12, backup en `~/backups_sec1/scripts_20261202_164546`)
| Script | Cambio |
| --- | --- |
| `red/wtenda_link.sh <NN>` (**nuevo**) | Regla `.link` genérica para cualquier WiFi USB (`Type=wlan` + `Property=ID_BUS=usb`) → `wtenda`, `02:00:00:00:00:<NN>`. Hace backup, avisa si NetworkManager no tiene `wtenda` como no gestionada y la aplica en caliente (`udevadm trigger` filtrado a esa interfaz) o pide reenchufar. Sirve también para SEC3/SEC4 al repartir adaptadores |
| `red/elige_canal.sh [if] [escaneos] [canales]` (**nuevo**, tras el diag 21) | Sustituye al ACS de hostapd. Hace 3 barridos de 1–13 (`iw scan freq …`) y suma el tiempo ocupado/activo de `iw survey dump`. Puntúa cada candidato con la ocupación de c−4…c+4 pesada por el solape, peso `(22−5·|d|)/22` (1; 0,77; 0,55; 0,32; 0,09). Gana la puntuación más baja. Devuelve el canal por stdout y la tabla por stderr. Con `escaneos=0` usa el último escaneo, sin sudo. Probado en SEC1 sin escanear: elige el 13 (10 % propio; vecinos 11–12 entre el 17 % y el 21 %). Con los datos del diag 20b elige el 1. Nota: los canales de los extremos (1, 13) tienen menos vecinos y salen favorecidos; es físicamente correcto (fuera de 1–13 no hay canales WiFi), pero conviene saberlo |
| `red/ap_up.sh` | **`ap_up.sh acs`**: para el AP, pone `wtenda` en managed, llama a `elige_canal.sh` y levanta el AP en el canal elegido. Salto de canal: `sudo bash ap_down.sh && sudo bash ap_up.sh acs`. La primera versión usaba `channel=acs_survey` de hostapd, que falla con el mt76x0u (diag 21). Añade `country_code=ES` + `ieee80211d=1` (canales 12 y 13), comprueba que existe `wtenda`, **espera a que hostapd esté `ENABLED`** (antes era un `sleep 3` fijo, corto para el ACS) y si falla muestra el log. Indica el canal real |
| `red/ap_up.sh … <MAC>` (02/12, tarde) | Segundo parámetro opcional: **`ap_up.sh <canal\|acs> <MAC\|todos>`** configura nexmon al final (`csi_setup.sh <MAC> auto`) en el canal en el que ha quedado el AP. Evita que el AP y la CSI queden en canales distintos (pasó al hacer `ap_up.sh 13` a mano) y completa el salto en un paso. Sin MAC, nexmon no se toca, como antes. `run_22` ya lo usa |
| `csi/csi_setup.sh` | **`csi_setup.sh <MAC> auto`**: lee el canal actual de `wtenda` (del AP en SEC1, del AP asociado en los clientes) y configura nexmon a 20 MHz. Es el paso 6 del flujo. Además, **error si se pasan más de 4 MAC** (límite de `makecsiparams -m`, comprobado, #4) |
| `red/sta_up.sh` | Solo el comentario (ya no dice «Tenda») |

`run_21_mt7610u_ap.sh` usa estos scripts:
1. `ap_down.sh`
2. `wtenda_link.sh 01`
3. survey
4. `ap_up.sh acs`, con el canal 1 como alternativa
5. `csi_setup.sh 02:00:00:00:00:02 auto`

## 4c. Resultado del diag 21 (02/12, 16:48)
- ✅ Regla `.link` aplicada en caliente, sin reenchufar: el MT7610U sale como `wtenda`, `02:00:00:00:00:01`. Backup de la regla del Tenda en `~/backups_sec1/link_20261202_164758/`.
- ❌ **El ACS de hostapd 2.10 NO funciona con el `mt76x0u`:** `ACS: Surveys have insufficient data` → `ACS: Failed to start`. El ACS de hostapd exige que el survey traiga **ruido de fondo (noise floor)** además del tiempo ocupado, y este driver solo da tiempos (ver diag 20b). Por tanto `ap_up.sh acs` no sirve con este adaptador: **hay que elegir el canal con un script propio** a partir del tiempo ocupado.
- ✅ Alternativa: AP en el **canal 1 (2,4 GHz)**, `hostapd` `ENABLED`, dnsmasq arriba, 17 dBm.
- ✅ `csi_setup.sh 02:00:00:00:00:02 auto` → nexmon en `1/20` (chanspec `0x1001`).
- Ocupación medida antes de levantar el AP: canales 2–4 y 12–13 entre el 7 % y el 10 %; 5–6 entre el 41 % y el 50 %.
- Pendiente: que SEC2 (o SEC3/SEC4) se conecte al AP nuevo en el canal 1.

## 4d. Resultado del diag 22: salto con `ap_up.sh acs` (02/12, 17:14)
- ✅ El salto funciona de principio a fin: AP en el canal 13 → `ap_down.sh` → 3 barridos → `elige_canal.sh` → AP en el canal 1 → `csi_setup.sh … auto` deja nexmon en `1/20`. **Tiempo de salto en el AP: 6,8 s** (parar, medir y levantar; sin contar la reasociación de los clientes).
- ⚠️ **Sesgo de los extremos:** eligió el canal **1 (33 % ocupado)** antes que el 2 (7 %) o el 13 (8 %). Puntuaciones: 1 → 44,8; 2 → 49,3; 13 → 49,4. El 1 y el 13 suman menos vecinos, así que salen favorecidos aunque su ocupación propia sea mucho mayor. **Corregido** (ver 4e).
- Pendiente: medir con un cliente conectado cuánto tarda en reasociarse solo.

## 4e. Corrección de `elige_canal.sh`: media ponderada
La puntuación pasa a ser una **media ponderada** de la ocupación de c−4…c+4, contando solo los canales que existen (1–13):
- **Peso del propio canal = 2** (`PESO_PROPIO`), porque es el tiempo de aire que el AP compartiría.
- **Peso de los vecinos = `(22−5·|d|)/22`**, según cuánto se solapan.

Al dividir por la suma de pesos, los extremos ya no salen favorecidos. Pruebas con datos simulados:

| Caso | Antes (suma) | Ahora (media ponderada) |
| --- | --- | --- |
| Ocupación del diag 22 | Canal 1 (33 %) ❌ | **Canal 2 (7 %)**; luego el 3 (5 %) y el 13 (8 %) |
| Ídem con `PESO_PROPIO=1` | – | Canal 2 |
| Canales 2 y 7 al 100 %, resto al 5 % | – | **Canal 12** (empata con el 13: ninguno se solapa con el 7) |
| Candidatos `1,6,11` con los datos del diag 22 | – | Canal 1 (es el menos malo de los tres) |

**Salto real con la versión corregida (diag 22b, 17:21):** AP en el canal 1 → `ap_up.sh acs` → **canal 1** otra vez, ahora por méritos propios. Medido con el AP parado, el 1 tiene un 9 % y sus vecinos 2–4 entre el 9 % y el 11 %: puntuación 10,1. Le siguen el 2 (12,4), el 3 (15,3) y el 13 (15,5, penalizado por el 11 al 40 %). El peor es el 6 (65 %; 37,6). nexmon en `1/20` con `auto`. **Tiempo de salto: 6,8 s.** Después, a las 17:22, el usuario puso el AP en el canal 13 a mano (`ap_up.sh 13`).

## 4f. Corrección de `elige_canal.sh`: contadores acumulados
Con el Pluto emitiendo ruido de banda ancha a 0 dB en el canal del AP, la ocupación medida apenas cambiaba. La causa es que **`iw survey dump` da contadores acumulados**. Lectura en SEC1 a las ~18:20, con el AP en el canal 1:
- **Canal 1:** 1 174 452 ms de tiempo activo (unos 20 min de AP) y un 10 % de media. Entre dos lecturas separadas 3 s, la ocupación era del **15,7 %**.
- **Resto de canales:** ~64 ms cada uno, que es solo el último barrido.

Así, el canal donde estaba el AP arrastra todo su historial, y una interferencia recién empezada apenas mueve su media. El driver (mt76) pone a cero los demás canales cada vez que el barrido entra en ellos. Solo acumula el canal `[in use]`. **Corrección:** se lee el survey antes y después de cada barrido. Del canal en uso se toma la diferencia entre las dos lecturas, y del resto, el valor nuevo. Ahora cada canal refleja solo lo ocurrido durante el barrido. `escaneos = 0` sigue leyendo los contadores tal cual (solo para pruebas).

## 4g. El Pluto no sube la ocupación: la baja (diag 22c)
**Pruebas con la versión corregida (§4f):**
- **Barrido de `elige_canal.sh` a las 18:33**, con un chirp del Pluto a 0 dB (−9…+9 MHz, canal 1): el canal 1 sale con un 13 % con el Pluto lejos y con un 11 % con el Pluto cerca. El AP vuelve a elegir el canal 1.
- **Medida segundo a segundo del canal del AP**, sin parar el AP (`mide_ocupacion.sh`), con ruido de 18 MHz a 0 dB pegado a la antena (`pluto_interferencia.py --tipo ruido --canal 1 --ancho 18 --ganancia 0 --off 20 --on 20`):

| Tramo (hora de SEC1) | Pluto | Ocupación |
| --- | --- | --- |
| 18:39:42 – 18:40:17 | apagado | 9–32 %, variable |
| **18:40:18 – 18:40:37** | **ruido 18 MHz, 0 dB** | **7–8 %, casi plano** |
| 18:40:38 – 18:41:09 | apagado | 9–27 %, variable |

**Interpretación:** el *busy time* del `mt76x0u` solo cuenta las tramas WiFi detectadas (preámbulo); no cuenta la energía de una señal que no es WiFi. El ruido tapa las tramas de las redes vecinas y la ocupación baja. Lo que queda (7–8 %) es, probablemente, el tráfico propio del AP. **Con este adaptador, el barrido sirve para evitar redes WiFi vecinas, no para evitar al Pluto.**

**Siguiente paso (pendiente):** diag 23, misma prueba de encender y apagar el Pluto leyendo el contador de falsas detecciones (*false CCA*) y lo que exponga el debugfs de mt76 (requiere sudo), y `iw station dump` (reintentos y fallos) si hay cliente. Si responde: `vigila_canal.sh` detecta la interferencia, `ap_up.sh` excluye el canal afectado (`elige_canal.sh` ya acepta la lista de candidatos) y el barrido elige entre el resto.

## 5. Ficheros
- `diag/SEC1/19_ruido_canales.txt`: barrido de canales 1–13 con ruido (ioctl 135) = 0.
- `diag/SEC1/20_ruido_canales2.txt`: monitor/promisc, `chanim_stats` y contadores `-w`, que fallan.
- `diag/SEC1/20b_survey_mt7610u.txt`: `iw survey dump` del MT7610U.
- `diag/SEC1/21_mt7610u_ap.txt`: regla `.link`, ACS (falla) y AP en el canal 1 con el MT7610U.
- `diag/SEC1/22_salto_acs.txt`: salto completo con `ap_up.sh acs` (6,8 s) y sesgo de los extremos.
- `diag/SEC1/22b_salto_acs_corregido.txt`: el mismo salto con `elige_canal.sh` corregido.
- `diag/SEC1/22c_pluto_ocupacion.txt`: ocupación del canal 1 segundo a segundo con el Pluto encendido y apagado (§4g).
- `docs/resultados/R5_sensado_banda_20261202/mide_ocupacion.sh`: el script de esa medida.
- `docs/resultados/R5_sensado_banda_20261202/run_19_ruido.sh`, `run_20_ruido2.sh` y `run_21_mt7610u_ap.sh`: los scripts lanzados en `~/diag/` de SEC1. 
- `sensado/red/ap_up.sh`, `sensado/red/wtenda_link.sh`, `sensado/csi/csi_setup.sh` y `sensado/red/sta_up.sh` (§4b).

## 6. Siguientes pasos
1. Ejecutar el diag 21 en SEC1 y comprobar que el AP funciona en 2,4 GHz con el MT7610U y que SEC2 se conecta.
2. Comprobar `ap_up.sh acs` con `elige_canal.sh` (diag 22).
3. Prueba de salto con el Pluto: AP en el canal X, ruido de banda ancha encima → detectar → ACS → comprobar que los clientes se reasocian solos y medir el tiempo de corte.
4. Reconfigurar nexmon tras el salto: ya existe `csi_setup.sh <MAC> auto`; falta lanzarlo solo cuando el cliente se reasocie.
5. Repartir adaptadores para SEC3 y SEC4 (#12) y actualizar `CLAUDE.md` (tabla de hardware) cuando se fusione el #25.
