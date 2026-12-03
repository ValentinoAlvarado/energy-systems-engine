# Energy Systems Engine — Biblioteca de fórmulas

> Referencia de ingeniería para la selección y evaluación de componentes energéticos. Cada fórmula lista sus atributos de entrada, componentes a los que aplica, supuestos y límites. No sustituye los límites OEM ni los requisitos normativos aplicables.

## Convenciones

- Usar magnitudes en las unidades indicadas; las conversiones deben ser explícitas.
- Cada variable debe conservar fuente, fecha, condición de ensayo y estado: OEM declarado, extraído sin verificar, verificado, medido, calculado, estimado o desconocido.
- Un dato desconocido no equivale a cero. No ejecutar una fórmula si falta un insumo requerido.
- No mezclar STC/NOCT, operación continua/pico, condiciones ambientales ni variantes de MPN.
- Las fórmulas de estimación no reemplazan curvas OEM ni validaciones de protección/seguridad.

## Fotovoltaico

### EQ-PV-001 — Potencia en el punto de máxima potencia

$
P_{mpp}=V_{mp}\,I_{mp}
$

**Entradas:** `vmp_v` (V), `imp_a` (A). **Salida:** `maximum_power_w` (W).  
**Componentes:** módulo FV.  
**Uso:** comprobación cruzada frente a Pmax declarada. Vmp e Imp deben pertenecer a la misma variante y condición de ensayo.

### EQ-PV-002 — Temperatura de célula mediante NOCT

$
T_{cell}=T_{amb}+\frac{NOCT-20}{800}\,G
$

**Entradas:** `ambient_temperature_c` (°C), `noct_c` (°C), `irradiance_w_m2` (W/m²). **Salida:** `cell_temperature_c` (°C).  
**Componentes:** módulo FV, sensor de temperatura y sensor de irradiancia.  
Modelo empírico aproximado. Confirmar la definición OEM de NOCT/NMOT y no tratarlo como medición.

### EQ-PV-003 — Corrección térmica de Voc

$
V_{oc}(T)=V_{oc,STC}[1+\beta_{Voc}(T-25^\circ C)]
$

**Entradas:** `voc_v`, `temperature_coefficient_voc_per_k`, temperatura mínima de diseño.  
**Salida:** Voc corregida.  
El coeficiente debe estar en 1/K. Usar temperatura de célula de diseño, no asumir que temperatura ambiente equivale a temperatura de célula.

### EQ-PV-004 — Voc de string en frío

$
V_{oc,string}=N_s V_{oc}(T_{min})
$

**Entradas:** cantidad de módulos en serie, Voc y coeficiente térmico.  
**Componentes:** módulos FV, MPPT/inversor, seccionadores y protecciones DC.  
Comprobar por separado: tensión máxima del sistema del módulo, tensión DC absoluta admisible del equipo y ventana MPPT. No confundir límite absoluto con rango de seguimiento.

### EQ-PV-005 — Isc de arreglo

$
I_{sc,array}\approx N_p I_{sc,STC}[1+\alpha_{Isc}(T-25^\circ C)]
$

**Entradas:** cantidad de strings en paralelo, Isc y coeficiente térmico.  
**Componentes:** módulos, MPPT, caja combinadora, fusibles y cables.  
Los factores normativos de diseño se aplican por separado según la instalación; no están implícitos en esta expresión.

### EQ-PV-006 — Potencia DC FV estimada

$
P_{dc}\approx P_{mpp,STC}(G/1000)[1+\gamma_{Pmax}(T_{cell}-25^\circ C)]f_{loss}
$

**Entradas:** Pmax, irradiancia, coeficiente térmico de Pmax y temperatura de célula.  
**Componentes:** módulo, sensor de irradiancia y sensor de temperatura.  
`f_loss` debe construirse a partir de pérdidas identificadas. Esta estimación física es distinta del pronóstico probabilístico AutoGluon.

## Almacenamiento

### EQ-BAT-001 — Energía nominal aproximada

$
E_{nom}[kWh]=V_{nom}[V]C[Ah]/1000
$

**Entradas:** tensión nominal y capacidad Ah. **Componentes:** batería/BESS y BMS.  
Conservar régimen de descarga, temperatura, tensión final y condiciones de capacidad OEM.

### EQ-BAT-002 — Energía DC utilizable aproximada

$
E_{usable,DC}=E_{nom}\,DoD\,SOH
$

**Entradas:** energía nominal, profundidad de descarga y estado de salud.  
DoD y SOH deben expresarse como fracciones en la operación. No incluye pérdidas del inversor, cableado ni límites de potencia BMS.

## Conversión

### EQ-CONV-001 — Balance de potencia de convertidor

$
P_{out}=\eta P_{in}\quad ;\quad P_{in}=P_{out}/\eta
$

**Entradas:** eficiencia y potencia. **Componentes:** MPPT, inversor, inversor híbrido, DC/DC y cargador AC/DC.  
La eficiencia depende de carga, tensión, temperatura y modo de operación. Distinguir potencia nominal, aparente y pico.

## Distribución AC

### EQ-AC-001 — Potencia activa

Monofásico: `P=VI\,PF`  
Trifásico equilibrado: `P=\sqrt{3}V_{LL}I_L\,PF`

**Entradas:** tensión, corriente, factor de potencia y número de fases.  
**Componentes:** inversores, grupos electrógenos, medidores y motores. No aplicar la expresión trifásica equilibrada a sistemas desequilibrados sin análisis por fase.

## Conductores y conexiones

### EQ-CABLE-001 — Resistencia y caída de tensión DC

$
R=\rho(2L/A)\quad ;\quad \Delta V=IR
$

**Entradas:** resistividad, longitud de un trayecto, sección y corriente.  
El factor 2 representa ida y retorno. Convertir mm² a m². Ajustar resistividad con temperatura cuando corresponda. No sustituye el cálculo de ampacidad ni los requisitos de instalación.

### EQ-CABLE-002 — Pérdidas resistivas

$
P_{loss}=I^2R
$

R debe representar el circuito completo y las condiciones térmicas aplicables.

## Generación eólica

### EQ-WIND-001 — Área barrida

$
A=\pi D^2/4
$

**Entrada:** diámetro del rotor. **Componente:** aerogenerador.

### EQ-WIND-002 — Potencia del viento disponible

$
P_{wind}=\frac{1}{2}\rho A v^3 C_p\eta
$

**Entradas:** densidad del aire, área barrida, velocidad, Cp y eficiencia.  
Cp y eficiencia dependen del punto operativo. La curva de potencia OEM, velocidades cut-in/rated/cut-out y potencia nominal limitan la selección. No extrapolar como potencia nominal constante.

## Generación hidráulica

### EQ-HYD-001 — Potencia hidráulica eléctrica estimada

$
P=\rho_w g Q H_{net}\eta
$

**Entradas:** densidad del agua, gravedad, caudal, altura neta y eficiencia total.  
Caudal y altura deben corresponder al mismo escenario; incluir pérdidas hidráulicas en la altura neta.

## Generación térmica

### EQ-GEN-001 — Coste horario de combustible

$
C_{fuel,h}=q_{fuel}[L/h]\,p_{fuel}[PEN/L]
$

**Entradas:** consumo a carga conocida y precio del combustible con fecha/fuente.  
El coste por kWh requiere dividir por energía eléctrica útil en el mismo intervalo.

## Cargas

### EQ-LOAD-001 — Potencia eléctrica de entrada de motor

$
P_{in}=P_{out}/\eta_{motor}
$

Pout debe ser potencia mecánica. No confundir potencia mecánica y eléctrica de placa. La corriente de arranque requiere datos específicos.

## Economía

### EQ-ECON-001 — Coste presente neto del ciclo de vida

$
NPC=C_0+\sum_{t=1}^{N}\frac{C_{O\&M,t}+C_{fuel,t}+C_{repl,t}}{(1+r)^t}-\frac{V_{residual,N}}{(1+r)^N}
$

**Entradas:** CAPEX, OPEX, mantenimiento, combustible, reposiciones, tasa y horizonte.  
La tasa, el horizonte, inflación, calendario de reposiciones y valor residual son decisiones configurables del proyecto. Usar flujos reales o nominales de forma consistente.

### EQ-ECON-002 — Coste nivelado de energía

$
LCOE=NPC/\sum_{t=1}^{N}[E_t/(1+r)^t]
$

**Entradas:** costes descontados, energía anual, degradación, tasa y horizonte.  
Definir si la energía corresponde a generación, energía entregada o energía servida a cargas. No comparar fronteras distintas.

## Pronóstico fotovoltaico

### EQ-FCST-001 — Energía a partir de cuantiles horarios

$
E_q^{marginal}=\sum_{t=1}^{T}P_{q,t}\Delta t
$

**Entradas:** cuantiles q0.1/q0.5/q0.9 y duración del intervalo.  
La suma de cuantiles marginales es una envolvente aproximada; no equivale al cuantil de energía total sin trayectorias conjuntas. Conservar versión del modelo, planta, issue time, horizonte y disponibilidad de covariables.

## Componentes que alimentan las fórmulas

| Familia | Componentes registrados | Atributos típicos |
|---|---|---|
| Generación | Módulo FV, aerogenerador, turbina hidráulica, grupo electrógeno | Pnom, Pmax, V/I, curva de potencia, caudal, altura, combustible |
| Conversión | MPPT, inversor, inversor híbrido, DC/DC, cargador AC/DC | Rangos DC, ventana MPPT, potencia, eficiencia, corriente |
| Almacenamiento | Batería/BESS, BMS | Tensión, Ah, kWh, DoD, SOH, límites de carga/descarga, ciclos |
| Distribución | Cable, conector, caja combinadora | Material, sección, longitud, resistencia, ampacidad, tensión |
| Protección | Fusible, interruptor, seccionador, SPD, RCD | In, Ue, poder de corte, polos, curva, Uc, Up, IΔn |
| Instrumentación | Medidor AC/DC, irradiancia, temperatura, anemómetro, caudalímetro | Rango, exactitud, muestreo, protocolo |
| Control | EMS, contactor, relé | Interfaces, tensión/corriente nominal, protocolos |
| Software | Modelo de pronóstico FV | q0.1/q0.5/q0.9, versión, planta, issue time, horizonte y covariables |
| Cargas | Motor, bomba, carga eléctrica | Potencia, tensión, fases, PF, eficiencia, arranque, Q-H |

Cada familia tiene un conjunto de atributos específicos en `data/catalogs/component_registry.json`; el diccionario completo está en `data/catalogs/attribute_catalog.json`.
