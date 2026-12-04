# Solar Energy Systems Engine — Biblioteca de fórmulas

La biblioteca se limita a sistemas fotovoltaicos y su infraestructura eléctrica asociada. Las ecuaciones y sus entradas se registran en \`data/catalogs/formula_catalog.json\`; la clase y política de resolución de cada variable están en \`data/catalogs/solar_variable_catalog.json\`.

## Política de entradas

A = decisión del usuario; B = parámetro OEM; C = sitio/escenario; D = medición; E = calculada; F = normativa/tabla. Nₛ, Nₚ, longitud de cable y sección final seleccionada son decisiones de proyecto. Una alternativa encontrada en un datasheet no se aplica automáticamente. Los parámetros extraídos permanecen como candidatos hasta verificar variante, condición, unidad y evidencia. Las variables F exigen jurisdicción, edición, cláusula/tabla, documento y página.

## Fotovoltaico

### EQ-PV-001 — Potencia MPP del módulo

\[
P_{mpp,module}=V_{mp}I_{mp}
\]

Entradas OEM: Vmp e Imp de la misma variante y condición. Salida calculada: \`maximum_power_calculated_w\`. Se conserva separada de la Pmax OEM para comprobación cruzada.

### EQ-PV-002 — Temperatura de célula por NOCT/NMOT

\[
T_{cell}=T_{amb}+\frac{NOCT-20}{800}G
\]

Aproximación empírica. Entradas: temperatura ambiente, NOCT/NMOT e irradiancia del mismo escenario. Verificar definición OEM y límites del modelo; no equivale a medición.

### EQ-PV-003 — Corrección térmica de Voc

\[
V_{oc}(T)=V_{oc,STC}[1+\beta_{Voc}(T-25^\circ C)]
\]

La temperatura usada es de célula. Normalizar βVoc a 1/K solo después de interpretar correctamente la unidad y base publicada.

### EQ-PV-004 — Voc de string en frío

\[
V_{oc,string}=N_sV_{oc}(T_{cell,min})
\]

Nₛ y temperatura mínima de célula de diseño son entradas del proyecto; Voc y βVoc son OEM. Comparar por separado con tensión máxima de sistema del módulo, tensión DC absoluta admisible de cada equipo y rango MPPT. La temperatura ambiente mínima no se sustituye directamente por temperatura de célula.

### EQ-PV-005 — Isc del arreglo en escenario caliente

\[
I_{sc,array,hot}=N_pI_{sc,STC}[1+\alpha_{Isc}(T_{cell,max}-25^\circ C)]
\]

Nₚ es decisión del usuario. Usar temperatura máxima de célula, no temperatura ambiente máxima. Esta ecuación da la corriente física del arreglo, no la corriente normativa final del circuito.

### EQ-PV-006 — Potencia DC estimada del arreglo

\[
P_{dc,array}\approx N_sN_pP_{max,STC}\frac{G}{1000}
[1+\gamma_{Pmax}(T_{cell}-25^\circ C)]f_{loss}
\]

Pmax y γPmax son OEM; Nₛ, Nₚ y el factor de pérdidas explícito son variables del proyecto; G y Tcell pertenecen al mismo escenario. f_loss debe proceder de un presupuesto explícito y no tiene valor predeterminado.

### EQ-PV-007 — Vmp del string en caliente

\[
V_{mpp,string,hot}=N_sV_{mpp,STC}[1+\beta_{Vmp}(T_{cell,max}-25^\circ C)]
\]

Requiere βVmp OEM. No sustituir βVmp por βVoc. Si el coeficiente falta o no está verificado, la comprobación de ventana MPPT caliente permanece HOLD.

### EQ-PV-008 — Corriente de diseño del circuito FV

\[
I_{design,PV}=I_{sc,array,hot}\,k_{PV,standard}
\]

kPV es clase F y se resuelve solo desde la fuente normativa aplicable, edición, jurisdicción y circuito. No se codifican 1.25 ni 1.56 como multiplicadores universales ni se permite doble aplicación de factores.

## Almacenamiento, conversión y salida AC

EQ-BAT-001 calcula energía nominal de una unidad a partir de tensión nominal y capacidad Ah. EQ-BAT-002 estima energía DC utilizable a partir de energía nominal, DoD y SOH. DoD es decisión del proyecto limitada por un máximo OEM/BMS verificado; SOH debe ser medido.

EQ-CONV-001 relaciona potencia de entrada/salida con eficiencia en el punto de operación. EQ-AC-001 calcula potencia activa monofásica o trifásica equilibrada. La eficiencia pico no se aplica automáticamente a otras condiciones.

Estas formulaciones están catalogadas; la ejecución integral de banco BESS, corriente MPPT, corriente DC continua/pico de inversor y ventana temporal BMS sigue pendiente.

## Conductores

### EQ-CABLE-001 — Resistencia y caída de tensión DC

\[
R=\rho\frac{2L}{A}\qquad \Delta V=IR
\]

L es un trayecto; el factor 2 incluye ida y retorno. A se selecciona en el proyecto. Convertir mm² a m² y ajustar resistividad por temperatura. La fórmula no incluye todavía todos los casos de paralelismo, terminales ni caída AC trifásica.

### EQ-CABLE-002 — Pérdidas resistivas

\[
P_{loss}=I^2R
\]

R debe corresponder al trayecto completo, material, sección y temperatura del escenario.

### EQ-CABLE-003 — Ampacidad corregida

\[
I_{adm}=I_{tab}k_Tk_gk_i
\]

Fórmula catalogada. Itab y cada factor exigen material, aislamiento, método de instalación, número de conductores cargados y tabla/edición aplicable. Sin esos datos no produce PASS.

### EQ-CABLE-004 — Soportabilidad térmica ante cortocircuito

\[
A_{min}=\frac{I_k\sqrt{t}}{K}
\]

Fórmula catalogada. K depende del material, aislamiento y temperaturas inicial/final; t procede de la curva de despeje real. No usar K=115 ni K=143 sin tabla exacta y condiciones demostradas. La fórmula no sustituye poder de corte ni coordinación.

## Normativa y protecciones

Las referencias citadas por NotebookLM (NEC 690, IEC 60364, IEC 60269-6, IEC 61215, UNE/EN, entre otras) están registradas en \`solar_standards_catalog.json\` como PENDING_SOURCE cuando faltan edición, cláusula/tabla, jurisdicción y página. Los valores de 1.25, 1.56, límites de caída, K=115/143, SPD 1.2×Voc, distancia 10 m y reglas N–PE/RCD no están habilitados como constantes del motor.

La selección de fusible gPV, interruptor, seccionador, SPD, RCD y puesta a tierra exige verificar ratings de tensión/corriente, curva, capacidad de interrupción, I²t, coordinación, topología, manual OEM y norma aplicable. No hay PASS automático por coincidencia de valores nominales.

## Cobertura de implementación

- EQ-PV-001 a EQ-PV-007: ejecutables.
- EQ-PV-008: operación matemática disponible, pero factor F bloqueado sin fuente normativa verificada.
- EQ-CABLE-003 y EQ-CABLE-004: catalogadas; no habilitadas como dimensionador PASS.
- Batería, MPPT, inversor, protecciones y optimización integral: pendientes de implementación y validación.
