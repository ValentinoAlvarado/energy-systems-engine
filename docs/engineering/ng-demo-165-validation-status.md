# NG-DEMO-165 — aprobación de ingeniería del banco eléctrico

**Expediente:** ENG-NG-DEMO-165-REV-B  
**Estado:** ENGINEERING_APPROVED_FOR_CONTROLLED_BENCH_TEST  
**Rama de implementación:** `feat/main`  
**Alcance:** selección de equipos eléctricos de potencia y diseño de referencia de banco controlado; 1 módulo FV 1S1P, bus de batería de 12 V, salida AC monofásica de 220 V y carga patrón de 100 W.

## 1. Dictamen

Se aprueba la selección de los **18 activos eléctricos** enumerados en la lista de materiales de la revisión B para el banco experimental NG-DEMO-165. Los MPN, ratings OEM y las compatibilidades principales de tensión, corriente, potencia y sección de conductor quedan registrados en `device_selection_baseline.json`.

La aprobación es para el alcance experimental descrito. No convierte el resultado en certificado de inspección de una instalación ya montada, ni autoriza su extrapolación a una instalación residencial, conexión a red o despliegue exterior. La condición de banco y los límites de operación forman parte del diseño aprobado.

La lámpara Philips de 100 W es la **carga patrón de ensayo**. No es una hipótesis de potencia del producto Energy Systems Engine. El producto no tiene potencia fija ni se dimensiona por defecto a 2 kW: cada proyecto debe aportar su perfil de carga.

## 2. Configuración de potencia aprobada

| ID | Equipo aprobado | Rating / función de diseño |
|---|---|---|
| PV-MOD-001 | CSUN CSUN165-36M | 165 Wp; Vmp 18.95 V; Imp 8.71 A; Voc 22.35 V; Isc 9.15 A |
| PV-DISC-001 | IMO SI32-PEL64R-2 | Seccionador FV 2P, categoría DC-PV1, bloqueable, IP66/67; 32 A a 600 V, 23 A a 800 V, 13 A a 1000 V |
| PV-CABLE-PAIR-001 | H1Z2Z2-K 6 mm² rojo + negro | Par de cobre flexible FV, 1.5 kV DC, conductor hasta 90 °C |
| MPPT-001 | EPEVER XTRA2210N-XDS2 | Controlador 20 A, bus de batería 12 V seleccionado manualmente |
| BESS-001 | Victron Lithium SuperPack NG BAT512110740 | LiFePO₄ 12.8 V / 100 Ah, 1.28 kWh, BMS integrado |
| INV-001 | EPEVER IP500-12-Plus | Inversor 12 VDC / 220 VAC; 500 W continuos; 1000 W durante 5 s |
| BAT-FUSE-001 | Eaton Bussmann TJN100 + TM30100-1CR | Fusible Clase T muy rápido 100 A, 160 VDC, 20 kAIC; bloque Clase T vigente 61–100 A |
| BAT-MCB-001 | Schneider Acti9 C60H-DC A9N61539 | Interruptor DC 2P, 63 A, curva C |
| BAT-DISC-001 | Offgridtec 8-01-014820 | Seccionador manual de batería 2P, 100 A a 12 V, espárragos M8; no sustituye a la protección de sobrecorriente |
| BATT-CABLE-001 | Nexans Premium Solar H1Z2Z2-K 16 mm² | Par positivo/negativo; ampacidad de ficha 132 A para la condición de catálogo en aire; Rdc 1.24 Ω/km a 20 °C |
| DC-BUSBAR-001 | Blue Sea Systems PN2300 × 2 | Una barra positiva y una negativa; 150 A DC continuos, 48 V DC, cubierta de policarbonato, 10 terminales |
| PE-CABLE-001 | LAPP H07V-K 1G4 mm² GNYE, artículo 4520003 | Conductor de protección de 4 mm² |
| TERM-RNB8-6S-001 | Cembre CCS16-M6 + CCS16-M8 | Terminales de compresión para 16 mm²; M6 en el inversor y M8 en batería |
| AC-BOARD-001 | Indubox / SOLERA 1308 B, RHONA 60 02 04 | Envolvente DIN de 8 módulos, IP65 / IK08 |
| AC-CABLE-PAIR-001 | Barryflex H07V-K 1.5 mm² azul + marrón | Conductores L/N de cobre clase 5, 450/750 V |
| AC-MCB-001 | Schneider Acti9 iC60H A9F84206 | Interruptor AC 2P, 6 A, curva C |
| MTR-AC-001 | Eastron SDM120-M MID | Medidor directo 1P+N, 230 V nominal, 85–276 VAC, 0.15–45 A, Modbus RTU |
| LOAD-AC-001 | Philips Stan 100 W, 220 V, E27 | Carga patrón resistiva de ensayo |

### Cambios de selección frente a candidatos anteriores

- La batería LiTech LP12100GB001 se retiró y se sustituyó por Victron BAT512110740 porque la documentación usada para la primera selección no permitía cerrar el límite de corriente de carga. Victron publica 30 A recomendados / 100 A máximos de carga y 50 A recomendados / 200 A máximos continuos de descarga.
- El candidato Blue Sea MRBF 100 A se sustituyó por Eaton TJN100 Class T muy rápido, con bloque TM30100-1CR. El T30100-1CR anterior se retiró del BOM al identificarse como referencia obsoleta.
- El cable de batería pasó a Nexans 16 mm² y los terminales a Cembre CCS16-M6/M8 para que conductor, terminales y fusible principal queden coordinados.
- El PE RHONA H07V-K 1.5 mm² se rechazó. El conductor seleccionado es LAPP H07V-K 4 mm², que cumple el mínimo OEM de 4 mm² del inversor.
- Las barras desnudas PN2301 se sustituyeron por Blue Sea PN2300, con cubierta integrada. El rating de 150 A es continuo; el fabricante no declara en la ficha revisada la soportabilidad de cortocircuito/I²t del conjunto, por lo que no se infiere esa propiedad a partir del rating continuo.

## 3. Comprobaciones deterministas del banco

### 3.1 Generador FV y MPPT

Para la variante XTRA2210N, el manual EPEVER diferencia tres magnitudes a 12 V:

| Límite del XTRA2210N a 12 V | Valor |
|---|---:|
| Potencia nominal de carga / potencia máxima instantánea de entrada FV | 260 W |
| Potencia máxima recomendada de placa del arreglo FV | 390 W |
| Corriente máxima de entrada FV (Isc) | 20 A |

A 24 V, las potencias correspondientes son 520 W de carga/entrada y 780 W de placa FV. No deben intercambiarse estos dos ratings.

El arreglo seleccionado es 1S1P:

- Potencia de placa: (1\times1\times165=165\,Wp), menor que 390 W.
- Potencia instantánea de referencia STC: 165 W, menor que 260 W.
- Isc del módulo: 9.15 A; envolvente de dimensionamiento (1.25\times9.15=11.44\,A), menor que 20 A.
- Voc STC: 22.35 V, menor que 92 V a 25 °C.
- Vmp STC: 18.95 V, superior al umbral de seguimiento (14.0+2.0=16.0\,V) a tensión de carga recomendada.

El controlador debe configurarse manualmente para bus de 12 V y perfil de batería de litio: tensión de carga 14.0 V, flotación 13.5 V, ecualización deshabilitada y compensación térmica 0 mV/°C. La autodetección de tensión del sistema no se utiliza con el perfil de litio XTRA-N.

**Condición de referencia:** 1000 W/m² y 25 °C son condiciones STC de cálculo para contrastar el punto de placa. No son una previsión de energía diaria ni una condición de operación de cubierta. Los coeficientes térmicos del CSUN165-36M no se han usado para extrapolar a temperaturas de célula distintas de 25 °C; esa extrapolación requiere los coeficientes OEM exactos y temperaturas del emplazamiento.

### 3.2 Batería, inversor, fusible y cable DC

La batería Victron BAT512110740 especifica 12.8 V / 100 Ah, 1.28 kWh, 30 A de carga recomendada, 100 A de carga continua máxima, 50 A de descarga recomendada y 200 A de descarga continua máxima. La tensión recomendada de carga es 14.0 V, la flotación 13.5 V y la tensión al final de descarga 11.2 V. La corriente máxima de cortocircuito publicada es 4.1 kA.

Corriente DC conservadora a potencia continua nominal del inversor:

[
I_{DC}=\frac{P_{AC}}{V_{bat,min}\,\eta_{min}}
=\frac{500}{11.2\times0.895}=49.9\,A
]

Para la sobretensión de 1000 W / 5 s:

[
I_{DC,surge}=\frac{1000}{11.2\times0.895}=99.8\,A
]

La corriente de descarga recomendada de la batería (50 A) cubre el punto continuo calculado de 49.9 A; el punto de sobretensión calculado de 99.8 A queda por debajo del límite máximo continuo publicado de 200 A. La batería tiene protecciones BMS internas; no se incorpora un BMS externo.

El fusible Eaton TJN100 tiene 100 A, Clase T muy rápida, 160 VDC y 20 kAIC. Su relación con la corriente continua calculada es (100/49.9=2.00\times), dentro del intervalo OEM de 2.0–2.5× utilizado por el manual IPower-Plus. Se instala en el conductor positivo, a no más de 150 mm del terminal positivo de batería, con el bloque TM30100-1CR. La capacidad de interrupción de 20 kA es superior a los 4.1 kA de corriente de cortocircuito máxima de batería publicados por Victron.

Para el tramo batería–inversor se selecciona H1Z2Z2-K de 16 mm², en dos conductores unipolares separados y en aire, con una longitud de ida máxima de 0.5 m para este banco. La ficha Nexans publica 132 A de ampacidad bajo su condición de catálogo y 1.24 Ω/km a 20 °C. Con (I_b=49.9\,A), (I_n=100\,A) e (I_z=132\,A), se cumple la coordinación de sobrecarga (I_b\leq I_n\leq I_z) en la instalación especificada. La caída de tensión estimada en el lazo de 1.0 m, corregida a 90 °C, es aproximadamente 0.079 V. Si cambia recorrido, método de tendido, temperatura o agrupamiento, debe recalcularse la ampacidad corregida y la caída.

El manual oficial Victron SuperPack NG español **Rev.04 (10/2026)**, §4.5, página impresa 14, especifica **14 N·m** para los tornillos M8 de los terminales de batería. La Rev.00 (02/2026) indicaba 4 N·m; se adopta la revisión vigente Rev.04. Los terminales de compresión del lado inversor son Cembre CCS16-M6; los del lado batería, Cembre CCS16-M8.

### 3.3 Distribución DC y PE

Las dos barras Blue Sea PN2300 tienen 150 A DC continuos y cubierta de policarbonato integrada. El fusible principal de 100 A limita la corriente de la rama. Los pares de apriete del fabricante son 60 in-lb para espárragos y 15 in-lb para tornillos de terminal. La ficha PN2300 consultada no publica un rating I²t/short-circuit withstand del conjunto; no se deduce de su corriente continua. El montaje mantiene polaridades separadas y las cubiertas instaladas.

El inversor requiere un conductor PE mínimo de 4 mm². El activo aprobado es LAPP H07V-K GNYE 4 mm². Mantener el PE separado del neutro AC y del negativo DC; no se crea puente N–PE en la salida del IPower-Plus.

### 3.4 Rama AC e instrumentación

La carga patrón de 100 W a 220 V demanda:

[
I_{AC}=\frac{100}{220}=0.455\,A
]

La corriente queda dentro del rango del Eastron SDM120-M MID (0.15–45 A; 85–276 VAC) y permite medir energía, potencia, tensión, corriente y factor de potencia mediante Modbus RTU. La protección seleccionada es Schneider A9F84206, 2P–6 A, curva C, de acuerdo con la referencia de salida indicada por el manual EPEVER IP500-12-Plus. El cable L/N de 1.5 mm² supera la sección de referencia OEM de 1 mm² para el punto de prueba.

La salida N del inversor IPower-Plus debe permanecer sin unión a PE conforme a su manual. El conductor de protección de la carcasa se conecta al PE del banco. La topología y medida de protección contra contactos deben respetar la salida aislada/flotante del equipo; no se impone un RCD genérico ni se hace un enlace N–PE automático.

## 4. Condiciones de montaje de la aprobación

- Campo FV: un solo módulo 1S1P, no ampliar serie ni strings en paralelo sin repetir verificaciones.
- Batería–inversor: conductores positivo/negativo Nexans 16 mm² por separado, recorrido de ida ≤0.5 m en aire y sin agrupamiento adicional.
- Fusible: Eaton TJN100 con bloque TM30100-1CR, en positivo y a ≤150 mm del terminal positivo.
- Terminal de batería M8: torque 14 N·m según Victron SuperPack NG Rev.04 (10/2026), §4.5, página impresa14.
- Terminales de barra Blue Sea PN2300: 60 in-lb en espárragos y 15 in-lb en tornillos.
- Inversor: máximo 500 W continuo, 1000 W / 5 s de sobretensión, 12 VDC, salida 220 VAC.
- MPPT: sistema 12 V manual, perfil LFP 14.0/13.5 V; ecualización deshabilitada.
- Salida AC: sin puente N–PE; chasis al PE de laboratorio.
- Batería: montaje asegurado, separación de ventilación ≥10 mm y ubicación seca/protegida.

## 5. Elementos condicionales o fuera de la BOM aprobada

- **BMS externo:** no requerido; el BAT512110740 incorpora BMS.
- **EFS Victron:** reservado para integración posterior. Es una señal M12 de hasta 250 mA, no CAN ni Modbus. Si se cablea, el manual exige fusible rápido de 315 mA DC ≥32 V y conductor de señal ≥0.75 mm². La interfaz externa de supervisión/control queda fuera de este BOM de potencia.
- **Fusible gPV y caja combinadora:** no se seleccionan para el actual único string 1S1P; reevaluar si se agregan strings en paralelo o aparece corriente inversa posible.
- **SPD DC/AC y RCD:** decisión condicional a emplazamiento, longitud expuesta, esquema de tierra, evaluación de sobretensiones y topología de salida. No instalar un modelo genérico por defecto.
- **Conectores FV:** confirmar el fabricante/tipo exacto del conector de salida del módulo físico y adquirir una pareja de acoplamiento certificada del mismo sistema. No mezclar conectores “compatibles” visualmente.
- **Medidor DC Eastron DCM230:** en HOLD; no se necesita para la medición AC de la carga patrón del experimento mínimo.
- **Electrodo de tierra y barra PE adicional:** se resuelven con el esquema TT/TN/IT y la instalación del laboratorio o panel final, no a partir de una fotografía de catálogo.

## 6. Criterio de aprobación

La revisión B aprueba los 18 activos y sus ratings documentados para la configuración experimental indicada. Los estados de adquisición permanecen separados de la aprobación técnica: disponibilidad local, cotización, corte de cable y plazo de importación se confirman al comprar.

Antes de energizar el banco montado, el responsable de laboratorio debe completar y registrar el control de recepción y montaje: coincidencia de MPN/etiquetas, polaridad, calidad de crimpado, aprietes OEM, distancia real del fusible, continuidad del PE, separación N–PE, inspección de cubiertas, aislamiento y mediciones funcionales. Esta secuencia es puesta en servicio del banco aprobado; no reabre la selección de los equipos ni se sustituye con el resultado de pruebas de software.

## 7. Fuentes principales del fabricante

- Victron Lithium SuperPack NG, manual español Rev.04 (10/2026): https://www.victronenergy.com/upload/documents/Lithium_SuperPack_NG/219778-Lithium_SuperPack_NG-pdf-es.pdf
- Victron Lithium SuperPack NG, datos técnicos: https://www.victronenergy.com/media/pg/Lithium_SuperPack_NG/es/technical-data.html
- EPEVER XTRA-N, manual V1.3: https://www.epever.com/upload/file/1811/XTRA-SMS-EL-V1.3.pdf
- EPEVER IPower-Plus, manual V3.4: https://www.epever.com/wp-content/uploads/2021/09/IPower-Plus-Manual-EN-V3.4.pdf
- Eaton TJN100 Class T: https://www.eaton.com/us/en-us/skuPage.TJN100.html
- Eaton TM30100-1CR: https://www.eaton.com/us/en-us/skuPage.TM30100-1CR.html
- Blue Sea Systems PN2300: https://www.bluesea.com/products/2300
- Nexans H1Z2Z2-K, familia y datos de producto: https://www.nexans.pe/es/products/Sistemas-Solares/Granjas-Solares/Cable-solar-premium-H1Z2Z2-K/H1Z2Z2-K/product~ID540479081~.html
- Schneider Acti9 C60H-DC A9N61539: https://www.se.com/pe/es/product/A9N61539/interruptor-termomagn%C3%A9tico-dc-acti9-c60h-2p-63-a-curva-c/
- Eastron SDM120-M MID: https://www.eastrongroup.com/product/solar-pv-zero-export-meter/mid-din-rail-single-phase-multifunction-solar-pv-zero-export-meter.html
- Cembre CCS16-M6 / CCS16-M8: https://products.cembre.com/es/row/family/1879-ccs-m
- LAPP H07V-K 4 mm², artículo 4520003: https://www.lapp.com/en_US/us/h07v-k-har/p/4520003
- IMO Starline SI32-PEL64R-2: https://images-96-4.imostatic.net/pdf_catalogues/documents/starline0724.pdf


### Control de revisión del manual Victron

La Rev.00 (02/2026) indicaba 4 N·m para el terminal M8. La revisión oficial vigente consultada es Rev.04 (10/2026), que fija **14 N·m** (§4.5, página impresa14). La lista de materiales, el registro de aprobación y las instrucciones de montaje se actualizaron a 14 N·m; no utilizar el valor de la Rev.00.
