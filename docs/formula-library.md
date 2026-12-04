# Solar Energy Systems Engine — Biblioteca de fórmulas

La biblioteca se limita a sistemas fotovoltaicos y su infraestructura eléctrica asociada. Las ecuaciones se seleccionan según el subsistema, la topología y las variables disponibles. No se extrapolan a generación eólica, hidráulica ni térmica.

## Política de entradas

Cada entrada está registrada en data/catalogs/solar_variable_catalog.json y clasificada como decisión de proyecto, parámetro OEM, condición de sitio/operación, medición, supuesto explícito o resultado derivado.

- project_design_choice: Nₛ y Nₚ. Los controla el diseñador y no se leen del datasheet del módulo.
- datasheet_parameter: dato de placa/curva OEM. Se extrae como candidato, asociado a fabricante, MPN/variante, revisión, condición y página/tabla.
- site_condition: temperatura e irradiancia del escenario.
- measured_state: magnitud observada del equipo.
- derived: salida de una ecuación anterior; no debe reemplazarse silenciosamente por un parámetro OEM.
- project_design_assumption: hipótesis explícita del proyecto, como el factor agregado de pérdidas FV.

Un valor candidato no puede cerrar una regla. La unidad, el MPN, la condición de ensayo y la evidencia deben verificarse. Los datos desconocidos permanecen HOLD; nunca se rellenan con cero o valores genéricos.

## Fotovoltaico

### EQ-PV-001 — Potencia en el punto de máxima potencia

\[
P_{mpp}=V_{mp}\,I_{mp}
\]

Entradas: vmp_v (V), imp_a (A). Salida: maximum_power_w calculada. Contrastar con Pmax OEM, conservando cualquier tolerancia y condición de ensayo. Vmp e Imp deben pertenecer a la misma variante y condición.

### EQ-PV-002 — Temperatura de célula mediante NOCT/NMOT

\[
T_{cell}=T_{amb}+\frac{NOCT-20}{800}\,G
\]

Entradas: ambient_temperature_c (°C), noct_c (°C), irradiance_w_m2 (W/m²). Salida: cell_temperature_c calculada. Es una aproximación empírica; confirmar la definición de NOCT/NMOT OEM. No equivale a una medición térmica.

### EQ-PV-003 — Corrección térmica de Voc

\[
V_{oc}(T)=V_{oc,STC}\,[1+\beta_{Voc}(T-25^\circ C)]
\]

Entradas: voc_v (V), temperature_coefficient_voc_per_k (1/K) y design_cell_temperature_c (°C). Salida: voc_v_at_temperature. Usar el coeficiente relativo firmado y conservar su unidad/base original.

### EQ-PV-004 — Voc de string en frío

\[
V_{oc,string}=N_s\,V_{oc}(T_{cell,min})
\]

Entradas: series_module_count (decisión de diseño), Voc y βVoc OEM, y temperatura mínima de célula de diseño. Salida: string_voc_cold_v. No sustituir la temperatura de célula por la temperatura ambiente sin un modelo/hipótesis explícita. Comparar separadamente con tensión máxima de sistema del módulo, tensión DC absoluta admisible del equipo y ventana MPPT.

### EQ-PV-005 — Isc del arreglo

\[
I_{sc,array}\approx N_p\,I_{sc,STC}\,[1+\alpha_{Isc}(T_{cell}-25^\circ C)]
\]

Entradas: parallel_string_count (decisión de diseño), Isc y αIsc OEM y temperatura de célula del escenario. Salida: array_isc_a. Los factores normativos de diseño se determinan aparte; no están ocultos en esta ecuación.

### EQ-PV-006 — Potencia DC FV estimada

\[
P_{dc}\approx P_{mpp,STC}\,\frac{G}{1000}\,[1+\gamma_{Pmax}(T_{cell}-25^\circ C)]\,f_{loss}
\]

Entradas: Pmax OEM, irradiancia y temperatura del escenario, γPmax OEM y pv_loss_factor. El factor de pérdidas debe calcularse desde un presupuesto explícito; es obligatorio y no tiene valor predeterminado. La salida es una estimación cuasiestática, no una garantía OEM.

## Almacenamiento

### EQ-BAT-001 — Energía nominal aproximada

\[
E_{nom}[kWh]=\frac{V_{nom}[V]\,C[Ah]}{1000}
\]

Entradas: tensión nominal y capacidad OEM. Conservar química, configuración, régimen C, temperatura y tensión final. Contrastar con la energía nominal publicada por el fabricante.

### EQ-BAT-002 — Energía DC utilizable aproximada

\[
E_{usable,DC}=E_{nom}\,DoD\,SOH
\]

Entradas: energía nominal calculada/OEM contrastada, DoD elegido por el diseñador y SOH medido. El DoD de diseño no puede superar el límite verificado del fabricante/BMS. No incluye pérdidas del inversor, cableado o temperatura.

## Conversión y salida AC

### EQ-CONV-001 — Balance de potencia de convertidor

\[
P_{out}=\eta P_{in}\qquad P_{in}=\frac{P_{out}}{\eta}
\]

Entradas: eficiencia en el punto de operación, potencia nominal y límites de tensión DC OEM. Distinguir continuo, sobrecarga temporal, potencia activa/aparente y derating.

### EQ-AC-001 — Potencia activa AC equilibrada

\[
P_{1\phi}=VI\,PF\qquad P_{3\phi}=\sqrt{3}\,V_{LL}I_L\,PF
\]

Entradas: tensión, corriente, factor de potencia y número de fases. PF debe corresponder a la carga/condición evaluada. La expresión trifásica presupone sistema equilibrado.

## Conductores

### EQ-CABLE-001 — Resistencia y caída de tensión DC

\[
R=\rho\frac{2L}{A}\qquad \Delta V=IR
\]

Entradas: resistividad del material/cable, longitud de un trayecto controlada por el proyecto, sección de conductor seleccionada por el diseñador y corriente del caso de diseño. Convertir mm² a m² y ajustar resistividad por temperatura cuando corresponda. La sección elegida no se copia automáticamente de una ficha de cable.

### EQ-CABLE-002 — Pérdidas resistivas

\[
P_{loss}=I^2R
\]

Entradas: corriente de operación, resistencia por kilómetro OEM y longitud de cable. La resistencia debe corresponder a material, sección, temperatura y trayecto. Estas ecuaciones no sustituyen ampacidad, derating, cortocircuito ni coordinación de protecciones.

## Cargas, economía y pronóstico FV

Se conservan las formulaciones de potencia de entrada de motores, coste presente neto, LCOE y energía pronosticada FV. Sus entradas deben conservar frontera energética, fechas, moneda, horizonte, versión del pronosticador y condiciones del escenario. No deben utilizarse como modelos de generación no solar.

## Cobertura de implementación

Las ecuaciones EQ-PV-001 a EQ-PV-006 cuentan con ejecución determinista en packages/energy_engine/physics/pv/solar_equations.py. Las ecuaciones de batería, conversión, AC, conductores y economía permanecen catalogadas, pero aún no representan un dimensionador integral ni una certificación del diseño.
