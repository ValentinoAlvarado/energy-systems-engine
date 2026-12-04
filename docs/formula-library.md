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

### EQ-BAT-001 — Energía nominal de una unidad

\[
E_{nom,module}=V_{nom}C_{Ah}/1000
\]

Entradas OEM: tensión nominal y capacidad Ah con régimen C, temperatura y tensión final de descarga declarados.

### EQ-BAT-002 — Energía DC utilizable

\[
E_{usable}=E_{nom}\,(DoD/100)\,(SOH/100)
\]

DoD es decisión de proyecto limitada por el máximo OEM/BMS verificado. SOH es un estado medido, no una propiedad nominal de la ficha.

### EQ-BAT-003 — Energía nominal del banco serie/paralelo

\[
E_{bank,nom}=N_{s,bat}N_{p,bat}V_{nom,module}C_{Ah,module}/1000
\]

Las cantidades en serie y paralelo son variables de diseño distintas. La ecuación presupone módulos iguales y compatibles.

### EQ-BAT-004 — Autonomía aproximada de una carga AC constante

\[
t_{aut}=E_{usable}\,1000\,\eta_{inv}/P_{AC,load}
\]

Entradas: energía utilizable, eficiencia del inversor en el punto de operación y potencia AC constante. No equivale a simulación con perfil temporal variable y no incorpora pérdidas no modeladas.

### EQ-MPPT-001 — Corriente de carga hacia batería

\[
I_{ch,MPPT}=P_{PV,available}\,\eta_{MPPT}/V_{charge,target}
\]

La potencia FV, eficiencia MPPT y setpoint de carga deben pertenecer al mismo escenario. El setpoint del usuario está limitado por las ventanas OEM/BMS.

### EQ-MPPT-002 — Límite MPPT/batería

\[
I_{ch,MPPT}\leq\min(I_{ch,max,MPPT},I_{ch,max,battery})
\]

Comprobación tri-estado: límites OEM ausentes o no verificados producen HOLD.

### EQ-INV-001/002 — Corriente DC continua y pico del inversor

\[
I_{dc,cont}=P_{AC,cont}/(\eta_{inv,cont}V_{dc,min})
\]

\[
I_{dc,surge}=P_{surge}/(\eta_{inv,surge}V_{dc,min})
\]

La eficiencia pico debe estar disponible para el punto surge; no se sustituye por la eficiencia nominal. Usar tensión mínima real del bus/equipo.

### EQ-INV-003 — Coordinación de surge inversor–BMS

\[
I_{dc,surge}\leq I_{BMS,peak}\quad\land\quad t_{surge,inv}\leq t_{peak,BMS}
\]

Corriente y duración se comparan por separado. Incumplimiento demostrado produce FAIL; falta de curva/tiempo produce HOLD.

EQ-CONV-001 relaciona potencia de entrada/salida con eficiencia en el punto de operación. EQ-AC-001 calcula potencia activa monofásica o trifásica equilibrada. Las curvas OEM y condiciones de carga deben conservarse.

## Conductores

### EQ-CABLE-001 — Resistencia y caída de tensión DC

\\[
\\rho(T)=\\rho_{ref}[1+\\alpha_\\rho(T-T_{ref})]
\\qquad
R_{loop}=\\frac{2L\\rho(T)}{A n_p}
\\qquad
\\Delta V=I R_{loop}
\\]

L es longitud física de un trayecto; A es la sección por conductor y nₚ el número de conductores paralelos por polo con reparto uniforme. La resistividad y su coeficiente térmico deben proceder de una fuente de material/cable, con temperatura de referencia explícita. T es la temperatura de operación del conductor del escenario. Se calculan también variación porcentual y pérdidas I²R. No se asignan propiedades de cobre/aluminio por defecto.

### EQ-CABLE-005 — Variación de tensión AC monofásica

\\[
\\Delta V_{1\\phi}=I\\frac{L}{1000}
\\left(2R_{ph}\\cos\\varphi+X_{loop}\\sin\\varphi\\right)
\\]

L es longitud de un trayecto. Rph se corrige por temperatura y por número de conductores paralelos con reparto uniforme. Xloop es la reactancia efectiva de ida y retorno por kilómetro para la geometría instalada; no se divide automáticamente por el número de cables en paralelo. LAGGING/LEADING define el signo del término reactivo. El modelo entrega variación de tensión con signo y pérdidas I²R.

### EQ-CABLE-006 — Variación de tensión AC trifásica equilibrada

\\[
\\Delta V_{LL}=\\sqrt{3}I\\frac{L}{1000}
\\left(R_{ph}\\cos\\varphi+X_{ph}\\sin\\varphi\\right)
\\]

La tensión declarada es línea-línea, I es corriente RMS de línea y el sistema debe estar equilibrado. Xph es la reactancia efectiva por fase y por kilómetro para la configuración instalada, incluyendo el efecto de geometría y acoplamiento mutuo. No se aplica a sistemas desequilibrados o con distorsión armónica significativa.

### EQ-CABLE-002 — Pérdidas resistivas

\\[
P_{loss}=I^2R
\\]

La salida de EQ-CABLE-001/005/006 ya incorpora las pérdidas I²R del trayecto o fases modeladas. EQ-CABLE-002 permanece catalogada para escenarios genéricos de resistencia equivalente.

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
- EQ-CABLE-001, EQ-CABLE-005 y EQ-CABLE-006: ejecutables para caída DC, AC monofásica y AC trifásica equilibrada con propiedades de material y geometría explícitas. No dimensionan ampacidad ni límites normativos.\n- EQ-CABLE-003 y EQ-CABLE-004: catalogadas; no habilitadas como dimensionador PASS.
- EQ-BAT-001 a EQ-BAT-004: ejecutables.
- EQ-MPPT-001/002 y EQ-INV-001/002/003: ejecutables como cálculo o regla tri-estado con límites OEM suministrados y verificados.
- EQ-CONV-001, EQ-AC-001 y la coordinación completa de protecciones/optimización permanecen catalogadas o parciales.
