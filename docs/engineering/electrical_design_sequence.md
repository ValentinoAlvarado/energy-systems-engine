# NG-DEMO-165 — Secuencia determinista de diseño eléctrico

## Alcance de esta fase

La prioridad es cerrar el sistema eléctrico de potencia: topología, cargas, campo FV, MPPT, BESS, conversión AC, distribución, protecciones, conductores y puesta a tierra. El modelo probabilístico y el rediseño del sistema embebido quedan expresamente fuera de esta fase.

El caso NG-DEMO-165 parte de cinco equipos comerciales seleccionados. Un MPN seleccionado no significa que su compatibilidad ni el diseño estén liberados.

## Ruta física de la instalación

1. **Generación FV:** Ns/Np, Voc a temperatura mínima de célula, Vmp a temperatura máxima, Isc y potencia disponible.
2. **Circuito FV DC:** cable/conectores, corriente inversa, aplicabilidad de gPV, combinadora, aislamiento FV, MPPT y SPD según evaluación.
3. **BESS DC:** caracterización batería/BMS, fusible principal, aislamiento de batería, bus DC y ramal del inversor.
4. **Salida AC:** inventario y perfil de cargas, potencia continua, sobrecarga/duración, V/f/fases/neutro, protecciones por ramal y alimentadores.
5. **Medición:** fronteras AC/DC y variables de operación necesarias. No se diseña aquí PCB ni arquitectura embebida.
6. **PE y equipotencialidad:** red paralela de protección: masa → bonding → barra PE → conductor PE → sistema de tierra según el esquema.
7. **Terminaciones:** terminales, pares de apriete, envolventes, IP, temperatura, protección mecánica y mantenibilidad.

## Ecuaciones existentes vinculadas a los materiales

### Fotovoltaico
- Corrección térmica de Voc: EQ-PV-003.
- Voc máxima del string: EQ-PV-004.
- Isc del arreglo: EQ-PV-005.
- Potencia DC disponible: EQ-PV-006.
- Vmp caliente: EQ-PV-007.
- Corriente de diseño: EQ-PV-008. El factor kPV,standard procede de la norma/edición y condición de circuito aplicable; no se fija universalmente a 1,25 o 1,56.

### Conductores y protección
- Resistencia y caída DC: EQ-CABLE-001.
- Ampacidad corregida: EQ-CABLE-003; Itab y cada factor deben corresponder al material, aislamiento, método de instalación y condiciones reales.
- Soportabilidad adiabática: EQ-CABLE-004; K depende del material, aislamiento y temperaturas inicial/final. No es constante universal.
- Variación AC monofásica/trifásica: EQ-CABLE-005 y EQ-CABLE-006.
- Servicios ejecutables: corrected_ampacity, check_conductor_overload_coordination, calculate_dc_voltage_drop, calculate_ac_voltage_change, adiabatic_minimum_conductor_section, calculate_dc_fault_current, calculate_thevenin_fault_current, check_overcurrent_device y check_time_current_selectivity.

### BESS e inversor
- Energía nominal/utilizable y banco: EQ-BAT-001, EQ-BAT-002 y EQ-BAT-003.
- Autonomía aproximada: EQ-BAT-004; perfiles variables necesitan integración temporal.
- Corriente del MPPT: EQ-MPPT-001; límites de carga: EQ-MPPT-002.
- Corriente DC continua/pico del inversor: EQ-INV-001 y EQ-INV-002.
- Coordinación temporal inversor–BMS: EQ-INV-003; corriente pico sin duración OEM no prueba compatibilidad.
- Servicios ejecutables: simulate_battery_dispatch y simulate_battery_pulse_2rc.

### Tierra, diferencial y SPD
- TT: RA × IΔn ≤ UL y tiempo de disparo medido, mediante check_tt_earth_fault_protection.
- TN: Zs × Ia ≤ U0 y tiempo de despeje, mediante check_tn_fault_loop_disconnection.
- SPD: Uc ≥ U_sistema,máx y Up,efectivo ≤ Uw, mediante check_spd_voltage_coordination.
- PE: sección por método simplificado o adiabático conforme al esquema y norma aplicada.
- No se deduce un esquema IT únicamente de que el OEM prohíba enlazar el neutro de salida con PE. Deben comprobarse aislamiento/topología de salida, conexión de masas, primer/segundo defecto y medidas de detección/desconexión. El motor actual no declara resuelto un diseño IT completo mediante el cálculo TT/TN.

## Reglas que controlan la selección de materiales

- **Fusible gPV: condicional.** Determinarlo por corriente inversa prospectiva, strings en paralelo, máximo fusible serie del módulo y norma aplicable. No imponer una regla fija Np ≥ 3 sin calcular el caso.
- **Seccionador: aislamiento/maniobra.** Su rating, polos y categoría DC/PV deben coincidir con la topología y la función. No es un fusible ni un interruptor automático.
- **Fusible principal de batería:** In, tensión DC, poder de corte, curva e I²t se coordinan con Ik de batería, BMS, conductor y equipo. No seleccionar ANL/Mega ni 100 A únicamente por los vatios nominales del inversor.
- **RCD/IMD/SPD:** se resuelven según fuente, topología del inversor, esquema de tierra, evaluación de riesgo y norma adoptada. No son dispositivos intercambiables.
- **PE:** no es neutro ni negativo DC; no se crea un enlace N–PE automático.
- **Electrodo:** la resistencia es un resultado de diseño/medición; las dimensiones comerciales no predicen RA.

## Comprobación del tramo FV de referencia del notebook

Con los supuestos entregados: cobre de 6 mm², longitud unidireccional 10 m, 8,71 A y resistividad a 50 °C de 0,01927 Ω·mm²/m:

ΔV = 2 L I ρ(T) / S = 0,559 V

ΔV% = 0,559 / 18,95 × 100 = 2,95 %

El cálculo supera el objetivo de diseño de 2,5 % usado en el ejemplo. Recalcular con la longitud real, cable, temperatura, terminales y ámbito normativo del tramo DC. La Regla 050-102 del CNE-U expresa límites para alimentadores y circuitos derivados de instalaciones de baja tensión; no se debe trasladar automáticamente una regla de caída AC a cada tramo DC sin verificar aplicabilidad y requisito de proyecto. Referencia oficial: https://cdn.www.gob.pe/uploads/document/file/898623/C%C3%B3digo_Nacional_de_Electricidad__Utilizaci%C3%B3n_.pdf

La Regla 060-712 del CNE-U establece que la resistencia de puesta a tierra no debe exceder 25 Ω, además de impedir tensiones de contacto superiores a las permitidas. RA debe medirse en la instalación; la geometría del electrodo no basta para aprobarla. El esquema también debe cumplir las condiciones de desconexión/protección aplicables.

## Actualización de referencia normativa

El notebook utiliza referencias a IEC 60364-7-712:2017. La IEC publicó la tercera edición **IEC 60364-7-712:2025** el 21-10-2025; cancela y reemplaza la edición de 2017 e incorpora revisión técnica extensa, requisitos asociados al almacenamiento y a los circuitos de batería/DC bus y aplicaciones en modo isla. Por ello, las cláusulas 2017 citadas en el material de NotebookLM se conservan como referencias de origen, pero no deben trasladarse a reglas ejecutables o a la matriz de cumplimiento hasta mapearlas contra la edición 2025 y verificar la adopción peruana aplicable.

Fuente primaria: [IEC 60364-7-712:2025, ficha oficial IEC](https://webstore.iec.ch/en/publication/65748). La fecha de publicación, sustitución de 2017 y cambios de alcance se describen en la ficha de la IEC.

## Condición de cierre

Cada material debe incluir MPN, parámetros eléctricos/mecánicos, fuente y revisión exactas, curvas/ratings cuando procedan, ecuaciones vinculadas y evidencia de instalación. Estados de selección y estados de cálculo/liberación permanecen separados: NOT_SELECTED, SELECTED_HOLD y SELECTED_OEM_VERIFIED no son equivalentes a PASS de ingeniería. Los datos normativos/OEM no verificados permanecen HOLD.


## Materiales comerciales añadidos a la BOM NG-DEMO-165

El caso de referencia registra ahora, por función y circuito:
- FV: RHONA H1Z2Z2-K 6 mm² rojo/negro, SKU 292028/292029.
- BESS: Nexans H1Z2Z2-K 10 mm²/7 AWG, referencia de tabla EPEVER; Blue Sea MRBF 5183 y portafusible 5191 como candidato HOLD; breaker Schneider A9N61539 DC 2P–63 A; seccionador Offgridtec 8-01-014820; dos busbars Blue Sea 2301.
- AC: Miguelez Barryflex H07V-K 1.5 mm² azul/marrón y Schneider A9F84206 2P–6 A curva C.
- Distribución: tablero SOLERA/RHONA Indubox 8 módulos IP65/IK08.
- PE y terminación: RHONA H07V-K 1.5 mm² y EPEVER RNB8-6S solo como candidatos.

La referencia EPEVER para IP500-12-Plus es 10 mm²/7 AWG, RNB8-6S y DC/2P–63 A para la rama de batería; también exige fusible rápido dentro de 150 mm de la batería. Para la salida AC indica 1 mm²/18 AWG y AC/2P–6 A como referencia. Los conductores seleccionados de catálogo y breakers no se consideran liberados hasta cerrar longitud/instalación, caída, ampacidad corregida, corriente de falla y tiempo de desconexión. La curva rápida del fusible MRBF tampoco está demostrada.

No se muestra fotografía de otro modelo como si fuera el MPN elegido: cuando la fotografía exacta falta, las tarjetas usan diagramas vectoriales específicos de familia y muestran el MPN en el texto.
