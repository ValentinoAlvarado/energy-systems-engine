# NG-DEMO-165 — expediente de validación eléctrica

Estado de la línea base: **DEVICE_BASELINE_RECORDED_OEM_VERIFICATION_PENDING**.

Este expediente separa la consistencia numérica comprobable de la liberación de ingeniería. Una comparación algebraica PASS no reemplaza los datos de instalación, la evidencia OEM revisada, el estudio normativo, la inspección ni los ensayos de puesta en servicio.

## Alcance y cargas configurables

NG-DEMO-165 es un caso de experimentación de una startup, no el tamaño obligatorio del producto ni el límite de Energy Systems Engine. La carga Philips de 100 W es únicamente la carga patrón registrada en el experimento actual. La demanda de diseño se obtiene del perfil de la aplicación y puede cambiar entre escenarios. El motor:
- suma potencia nominal de todas las cargas seleccionadas, multiplicada por sus cantidades, como envolvente coincidente conservadora;
- permite introducir `ac_load_power_w` como demanda coincidente explícita del escenario;
- mantiene los eventos de arranque separados de la potencia estacionaria;
- no incorpora una potencia fija de 2 kW ni otra potencia por defecto.

## Datos de referencia y consistencia numérica

| Subsistema | Dato registrado | Resultado de verificación |
|---|---|---|
| Módulo CSUN165-36M | 165 W; Vmp 18.95 V; Imp 8.71 A; Voc 22.35 V; Isc 9.15 A | Vmp × Imp = 165.0545 W, coherente con 165 W a STC. Es consistencia matemática de ficha, no validación del string en temperatura extrema. |
| Controlador EPEVER XTRA2210N-XDS2 | 20 A de corriente máxima de entrada FV; Voc máx. 100 V a temperatura ambiente mínima; 92 V a 25 °C; ventana MPPT batería +2 V a 72 V | Límite de Isc ahora está registrado por separado del límite transitorio de 25 A/1 s. La Isc caliente y Voc fría calculadas continúan en HOLD hasta completar coeficientes y temperaturas de diseño. |
| MPPT XTRA2210N a 12/24 V | 260/520 W de potencia nominal de carga; 780/1560 W de potencia máxima del arreglo | Son magnitudes distintas. El arreglo patrón de 165 W a STC está por debajo de ambos límites; la potencia del escenario debe calcularse con irradiancia, temperatura y pérdidas. La revisión física XDS2 aún requiere cotejo de etiqueta. |
| Batería LiTech LP12100GB001 | 12.8 V; 100 Ah; BMS integrado | 12.8 × 100 = 1.28 kWh nominales. Energía utilizable requiere DoD/SOH; corriente de carga máxima y curva temporal del BMS siguen pendientes. |
| Inversor EPEVER IP500-12-Plus | 500 W continuo; 1000 W durante 5 s; entrada DC 10.8–16.0 V | El rating es el límite del caso de referencia, no de toda la aplicación. La demanda de cada escenario se compara contra este rating y su derating; la coordinación de surge requiere eficiencia/curva temporal e I_BMS(t). |
| Carga Philips experimental | 100 W, 220 V, monofásica asumida | Carga patrón de prueba; no constituye perfil final ni tamaño obligatorio de la aplicación. |
| Cable batería | Nexans H1Z2Z2-K, 10 mm² / 7 AWG | Coincide con la recomendación de sección de EPEVER para IP500-12-Plus. La longitud, ruta, instalación, ampacidad corregida, caída y coordinación de falla aún no están evaluadas. |
| Fusible batería | Blue Sea MRBF 100 A + portafusible 5191 | HOLD: no está demostrada la característica fast-acting, falta medir distancia ≤150 mm, demostrar que el calibre es 2.0–2.5× la corriente nominal de entrada OEM y coordinar curva/I²t/Ik con BMS y conductor. |
| Conductor PE candidato | RHONA H07V-K 1.5 mm² | No apto para este inversor: el manual EPEVER IPower-Plus V3.4 indica una sección de conductor de protección no inferior a 4 mm². El cálculo PE de la instalación puede exigir una sección mayor. |

Fuentes OEM registradas en la línea base:
- EPEVER XTRA-N User Manual V1.3: https://www.epever.com/upload/file/1811/XTRA-SMS-EL-V1.3.pdf
- EPEVER IPower-Plus User Manual V3.4: https://www.epever.com/wp-content/uploads/2021/09/IPower-Plus-Manual-EN-V3.4.pdf
- LiTech LP12100GB001: https://litechpower.com/es/producto/litech-power-lifepo4-12v-12-8v-100ah-golf-cart-battery-lp12100gb001/

## Restricciones OEM específicas del inversor

El manual EPEVER IPower-Plus V3.4 exige protección de actuación rápida en el lado de batería, limita a 150 mm la distancia entre fusible y batería y fija el calibre en 2.0–2.5× la corriente nominal de entrada del inversor. El estado del MPN Blue Sea MRBF 5183 sigue en HOLD hasta verificar curva tiempo-corriente, la corriente nominal de entrada OEM (para el múltiplo 2.0–2.5×), I²t y coordinación con BMS/cable/Ik. El mismo manual prohíbe conectar a tierra el polo N de la salida AC en la serie IPower-Plus; se debe documentar e inspeccionar la condición N–PE. Si la aplicación requiere ese enlace, la documentación OEM indica usar IPower-Plus-B, no asumir que IP500-12-Plus lo admite.

## Cierre de los estudios por circuito

La liberación de conductores y protecciones exige registrar el unifilar completo y cada tramo DC/AC, sin usar datos ilustrativos del formulario:

1. Identificador, dominio DC/AC, fuente, carga, tensión y corriente de diseño para cada circuito.
2. Longitud de ida, material, sección, aislamiento, método de instalación, temperatura, agrupamiento y número de conductores cargados.
3. Fila de ampacidad base y factores de corrección con norma, edición, tabla/cláusula y jurisdicción.
4. Caída de tensión y pérdidas con el solver correcto (DC, AC monofásico o AC trifásico equilibrado según topología).
5. Corrientes de falla máxima y mínima en los puntos relevantes, a partir de impedancias justificadas.
6. Curvas/tiempos reales de despeje, Icu/Icn a la tensión de trabajo, I²t y soportabilidad adiabática.
7. Compatibilidad de terminales, barras, seccionadores y bornes.
8. Para el PE: esquema TT/TN/IT, sección calculada, continuidad, impedancia/RA medida y desconexión automática.
9. Para gPV/SPD/RCD: justificar primero aplicabilidad; no imponerlos de forma automática ni omitirlos sin evaluación.

En **Estudios técnicos y liberación de ingeniería → Conductores y protecciones**, declarar el total real de circuitos del unifilar y confirmar que la lista cubre todos los circuitos. El integrador mantiene HOLD cuando el alcance no está completo.

## Estado que debe conservar el sistema

- **PASS**: cálculo realizado, límites compatibles y evidencia requerida revisada.
- **WARNING**: comparación numérica favorable, pero quedan verificaciones adicionales no liberatorias.
- **HOLD**: faltan entradas, revisión OEM/normativa, ensayo o alcance completo.
- **FAIL**: incompatibilidad demostrada con evidencia suficiente.

No se debe forzar PASS completando campos con valores ilustrativos. Para aprobar el caso hacen falta, como mínimo, el unifilar y longitudes reales, condiciones de instalación, coeficientes térmicos del módulo, límite de carga del BMS, curvas/ratings de los dispositivos, esquema de tierra y matriz normativa de la instalación.

## Qué no se considera parte de esta liberación

Este expediente valida únicamente la instalación eléctrica de potencia del caso de experimentación. El hardware embebido, MCU, PCB, firmware y arquitectura electrónica de adquisición/control son un proyecto separado y no forman parte del BOM de potencia aquí evaluado.


### Corrección de rating XTRA2210N

La tabla del manual XTRA-N para el modelo XTRA2210N separa la potencia nominal de carga (260 W/12 V; 520 W/24 V) de la potencia máxima del arreglo FV (780 W/12 V; 1560 W/24 V). Los valores 390 W/12 V y 780 W/24 V corresponden al XTRA1210N y no deben asociarse al XTRA2210N. La Isc del arreglo no debe superar los 20 A máximos de entrada FV indicados para XTRA2210N. Fuente: XTRA-N Series User Manual, §2.2 y §2.3, páginas impresas 6–7: https://www.2soler.no/users/2soler_mystore_no/Image/Datablader/Regulator/XTRA-NSeriesManual-2.pdf.
