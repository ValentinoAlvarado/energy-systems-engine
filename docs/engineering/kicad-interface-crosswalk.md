# NG-DEMO-165 — Correspondencia de interfaces para KiCad

## Alcance

Registro de correspondencia entre los cinco equipos seleccionados en NG-DEMO-165 y sus interfaces físicas/de comunicación. Esta memoria separa los equipos de potencia externos de los dispositivos que se comunican con la futura PCB.

Los estados `VERIFIED_FROM_SOURCE` documentan que se encontró evidencia OEM suficiente para el pinout/protocolo indicado; no significan ensayo físico de la unidad instalada ni aprobación integral del sistema.

## 1. Correspondencia de los cinco equipos

| Rol | Fabricante / MPN | Correspondencia | Interfaz relevante para PCB | Estado de interfaz |
|---|---|---|---|---|
| Módulo FV | CSUN / CSUN165-36M | Identidad y tabla comercial de 165 W registradas | Ninguna interfaz electrónica de datos; conexión DC al MPPT | No requiere bus de comunicaciones |
| Controlador MPPT | EPEVER / XTRA2210N-XDS2 | Modelo registrado; familia XTRA-N y XDS2 documentados | RJ45 RS-485, Modbus RTU | VERIFIED_FROM_SOURCE |
| BESS | LiTech / LP12100GB001 | MPN y datos básicos de producto registrados; BMS integrado | El fabricante anuncia CANBus, Modbus RS-485/232, UART y Bluetooth; pinout exacto no publicado en la página consultada | HOLD |
| Inversor | EPEVER / IP500-12-Plus | Modelo y variante DC 12 V registrados | RJ45 RS-485, Modbus RTU | VERIFIED_FROM_SOURCE |
| Medidor AC | Eastron / SDM120-M MID | Modelo registrado; página OEM MID y manual SDM120-M consultados | Bornera RS-485: 9 = B-, 10 = A+; Modbus RTU | VERIFIED_FROM_SOURCE |

### Evidencia por equipo

**CSUN165-36M.** ESE registra Pmax 165 W, Vmp 18.95 V, Imp 8.71 A, Voc 22.35 V e Isc 9.15 A. La fuente actualmente asociada es una ficha comercial de RED SOLAR alojada por AutoSolar, no una revisión OEM CSUN controlada. Faltan coeficientes térmicos, NOCT/NMOT y confirmación de conectores/caja de conexiones para cerrar el modelo FV completo. El panel no se monta en la PCB: su interfaz es DC hacia el controlador.

**EPEVER XTRA2210N-XDS2.** El manual XTRA-N EN V4.8 incluye la familia XTRA2210N y documenta el puerto RJ45. El documento de comunicación XTRA/TRIRON/TracerAN define Modbus RTU, ID predeterminado 1 y 115200 bit/s, 8N1. La copia consultada identifica el mapa de registros de telemetría. El sufijo XDS2 identifica el display; el equipo físico debe conservarse como XTRA2210N-XDS2 en el expediente.

Pinout RJ45:
- Pines 1 y 2: salida +5 V (200 mA).
- Pines 3 y 4: RS-485 B.
- Pines 5 y 6: RS-485 A.
- Pines 7 y 8: GND.

Registros de telemetría incorporados al registro del componente:
- 0x3100: tensión FV.
- 0x3101: corriente FV.
- 0x3102–0x3103: potencia FV de 32 bits.
- 0x3004 y 0x3005: tensión y corriente nominales de batería.

**EPEVER IP500-12-Plus.** La ficha OEM IPower-Plus identifica 500 W continuos, 1000 W durante 5 s, entrada 10.8–16.0 VDC y salida 220/230 VAC. El manual IPower-Plus documenta el puerto de comunicaciones RJ45 con la misma asignación de pines que el controlador. El protocolo de inversor IP-Plus V1.0 define Modbus RTU, ID predeterminado 3 y 115200 bit/s, 8N1.

Pinout RJ45:
- Pines 1 y 2: salida +5 V (200 mA).
- Pines 3 y 4: RS-485 B.
- Pines 5 y 6: RS-485 A.
- Pines 7 y 8: GND.

Registros documentados: 0x3108 tensión DC de entrada; 0x3109 corriente DC de entrada; 0x310C tensión AC de salida; 0x310D corriente AC de salida; 0x310E–0x310F potencia de salida; 0x3111 temperatura del equipo; 0x3112 temperatura del disipador.

**Eastron SDM120-M MID.** El manual de usuario V1.0 documenta Modbus RTU, bornera 9 = B- y 10 = A+, dirección predeterminada 1, 9600 bit/s, 8N1 (paridad none por defecto). El mapa de registros aporta:
- 30001 / start address 0x0000: tensión.
- 30007 / 0x0006: corriente.
- 30013 / 0x000C: potencia activa.
- 30031 / 0x001E: factor de potencia.
- 30071 / 0x0046: frecuencia.
- 30073 / 0x0048: energía activa importada.
- 30075 / 0x004A: energía activa exportada.

La ficha OEM indica sistema monofásico 1P2W, 230 V nominales, 85–276 VAC, 5 A de corriente de referencia y 45 A de corriente máxima de conexión directa. Los 5 A son Ib/Iref; no deben confundirse con Imax.

**LiTech LP12100GB001.** La página OEM confirma 12.8 V nominales, 100 Ah, 10.0–14.6 V, 100 A de descarga continua máxima, 320 A de descarga pico máxima y BMS integrado. También anuncia CANBus, Modbus RS-485/232, UART y Bluetooth. La ficha completa enlazada requiere acceso autenticado. No se han confirmado corriente máxima de carga, duración admisible de 320 A, pinout, tensión de alimentación del puerto, baud rate, dirección Modbus ni mapa de registros. La PCB debe reservar el canal, no conectar el puerto hasta recibir esos datos.

## 2. Segmentación obligatoria de comunicaciones

No se debe conectar los tres dispositivos documentados a un único bus con sus parámetros de fábrica.

| Segmento | Nodos | Velocidad / formato | Direcciones predeterminadas |
|---|---|---|---|
| EPEVER_RS485_115200 | XTRA2210N-XDS2 + IP500-12-Plus | 115200 bit/s, 8N1, Modbus RTU | MPPT 1; inversor 3 |
| EASTRON_RS485_9600 | SDM120-M MID | 9600 bit/s, 8N1, Modbus RTU | Medidor 1 |
| BESS_COMM_RESERVED | BMS integrado LiTech | Sin definir | Sin definir |

El SDM120-M admite hasta 38400 bit/s; no admite los 115200 bit/s predeterminados de los equipos EPEVER. Además, el medidor y el MPPT usan ID 1 por defecto. Por tanto:
- El MPPT y el inversor pueden compartir el segmento EPEVER: mismo protocolo/velocidad/formato y direcciones distintas.
- El Eastron requiere un segundo canal UART/transceptor independiente a 9600 bit/s, salvo que se rediseñe deliberadamente su configuración y aun así seguirá sin alcanzar 115200 bit/s.
- El BMS LiTech queda fuera de los buses hasta recibir su especificación de interfaz.

## 3. Arquitectura mínima de la PCB de adquisición

1. MCU con dos UART hardware disponibles.
2. Dos transceptores RS-485 half-duplex; recomendación de diseño: aislados galvánicamente por segmento.
3. Protección ESD/transitorios en cada par A/B y protección de entrada de alimentación.
4. Terminación de 120 Ω con jumper/DIP en los extremos físicos del bus; no activar terminación en cada nodo. Polarización fail-safe en un solo punto si el transceptor elegido no la integra.
5. Conectores diferenciados: RJ45 para los equipos EPEVER (respetar pinout) y bornera para el Eastron (9 B-, 10 A+).
6. Entrada auxiliar DC desde el sistema de batería y conversión local a 5 V/3.3 V. No alimentar la PCB desde los pines 1/2 de los RJ45 EPEVER ni poner en paralelo las salidas +5 V de los equipos.
7. Huella/connector reservado para una futura interfaz BMS, sin poblar ni rutear señales de comunicación hasta recibir el pinout LiTech.

La PCB es de adquisición/control. No debe conducir la potencia AC del inversor ni la corriente principal del banco; el SDM120 permanece como medidor externo DIN y sólo entrega su par RS-485 a la placa.

## 4. Comprobaciones eléctricas disponibles

- Campo FV: 165 W frente al máximo MPPT declarado de 260 W para sistema 12 V. Pasa la comprobación de potencia nominal con un módulo.
- Seguimiento MPPT: Vmp STC = 18.95 V. Con batería hasta 14.6 V, el límite inferior publicado es Vbat + 2 V = 16.6 V. El margen STC es 2.35 V; falta el coeficiente térmico Vmp para comprobar célula caliente. HOLD térmico.
- Voc: 22.35 V a STC frente a límite MPPT de 92 V a 25 °C. Falta coeficiente térmico Voc y temperatura mínima de diseño para cerrar el peor caso en frío.
- Carga BESS: el MPPT admite hasta 20 A, pero la página pública del LiTech no especifica corriente máxima de carga. HOLD: no incrementar la corriente de carga ni liberar la coordinación hasta obtener el límite BMS/OEM.
- Bus DC: batería 10.0–14.6 V e inversor 10.8–16.0 V; existe solape 10.8–14.6 V. El inversor desconectará antes de alcanzar el mínimo de 10.0 V publicado para la batería. Hay que conciliar umbral real del BMS y umbral de baja tensión del inversor.
- Descarga continua: usando 500 W y eficiencia nominal mínima 89.5 %, la corriente estimada es aproximadamente 43.7 A a 12.8 V y 51.7 A a 10.8 V. Es un screening con eficiencia nominal; no sustituye medición ni curva de eficiencia.
- Sobrecarga: 1000 W durante 5 s está documentado para el inversor; el BESS anuncia 320 A pico pero no publica duración en la página. Sin curva I(t) / duración exacta de ambos equipos, no se libera la condición de surge.
- AC: seleccionar salida 230 V del inversor para coincidir con Un = 230 V del Eastron. A 500 VA y 230 V la corriente es aproximadamente 2.17 A, por debajo de Imax = 45 A del medidor. Verificar protección/instalación AC por separado.

## 5. Datos que siguen bloqueando una liberación completa

| Elemento | Dato requerido |
|---|---|
| CSUN165-36M | Datasheet OEM/revisión, coeficientes térmicos, NOCT/NMOT, conector y junction box |
| LiTech LP12100GB001 | Corriente máxima de carga, curva de descarga pico con duración, corte BMS, carga por temperatura y pinout/protocolo exactos |
| EPEVER XTRA2210N-XDS2 | Confirmar etiqueta/revisión física y prueba real de lectura Modbus |
| EPEVER IP500-12-Plus | Confirmar etiqueta/revisión física y prueba real de lectura Modbus |
| Eastron SDM120-M MID | Confirmar etiqueta MID instalada y prueba real de lectura Modbus |
| PCB propia | Seleccionar MPN de MCU, DC/DC, transceptores aislados, TVS, conectores y protección de entrada |

## 6. Fuentes consultadas

- EPEVER XTRA-N Manual EN V4.8: https://www.epever.com/wp-content/uploads/2021/04/XTRA-N-Manual-EN-V4.8.pdf
- XTRA/TRIRON/TracerAN Controller Communication Instruction: https://manuals.plus/m/d4441ee6cb04a716299193c437a8eda0666edc9d71e9b31a72e7981a9390015c
- EPEVER IPower-Plus Manual EN V3.4: https://www.epever.com/wp-content/uploads/2021/09/IPower-Plus-Manual-EN-V3.4.pdf
- EPEVER Inverter Communication Protocol V1.0: https://taphome.com/compatibility/devices/epever-ip-plus/manufacturer/modbus-protocol-inverter-v1.0.pdf
- EPEVER IPower-Plus datasheet: https://www.epever.com/upload/file/2107/EPEVER-Datasheet_IPower-Plus-220V.pdf
- Eastron SDM120-M User Manual V1.0: https://es.eastrongroup.com/eastrongroup/2025/03/22/eastronsdm120-musermanualv1.0.pdf
- Eastron SDM120-M MID product page: https://www.eastrongroup.com/product/solar-pv-zero-export-meter/mid-din-rail-single-phase-multifunction-solar-pv-zero-export-meter.html
- LiTech LP12100GB001 product page: https://litechpower.com/es/producto/lifepo4-12v-12-8v-100ah-battery-pack-lp12100gb001/
- CSUN165-36M current baseline distributor sheet: https://autosolar.es/pdf/Red-solar-165W-ficha.pdf
