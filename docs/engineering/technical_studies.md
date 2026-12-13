# Estudios técnicos y liberación de ingeniería en ESE

## Alcance

Este espacio implementa estudios deterministas con entradas explícitas y procedencia verificable. Los resultados son cálculos de ingeniería acotados al circuito, MPN, revisión, punto operativo y escenario declarado. Un resultado PASS numérico no es una certificación de la instalación.

Estados:
- PASS: el criterio evaluado se satisface y el registro de evidencia exigido está completo y revisado.
- WARNING: condición operativa o económica conocida que exige mitigación, aceptación o decisión de diseño.
- HOLD: faltan datos, evidencia, cobertura del alcance, curva, ensayo o revisión.
- FAIL: el criterio numérico o funcional evaluado no se satisface con datos cerrados.

Los estados distinguen cálculo de liberación. Una discrepancia con datos no revisados se conserva como HOLD, no como cumplimiento.

## 1. Conductores y protección

La memoria se introduce como un objeto por circuito del unifilar. El número total declarado debe coincidir exactamente con el número de circuitos registrados y el usuario debe confirmar la cobertura del alcance.

Campos base por circuito:

| Campo | Unidad | Uso |
|---|---:|---|
| circuit_id, circuit_domain | — | Identidad y dominio PV-DC, BATTERY-DC o AC |
| base_ampacity_a | A | Fila de tabla elegida en condiciones de referencia |
| correction_factors | — | Factores explícitos de temperatura, agrupamiento, instalación, etc. |
| design_current_a | A | Corriente de diseño Ib |
| protective_device_rating_a | A | Corriente nominal In |
| conventional_operating_current_a | A | Corriente convencional I2, cuando aplique |
| conventional_operating_factor | — | Factor k2, cuando aplique |
| fault_current_a o fault_model | A | Corriente de falla introducida o calculada |
| clearing_time_s | s | Tiempo total de despeje |
| thermal_k_a_sqrt_s_per_mm2 | A·√s/mm² | Constante adiabática documentada |
| device_breaking_capacity_a | A | Capacidad de corte a tensión y aplicación declaradas |

Ampacidad:

\[
I_z = I_{z,ref}\prod_i k_i
\]

Coordinación de sobrecarga:

\[
I_b \leq I_n \leq I_z,\qquad I_2 \leq k_2 I_z
\]

La condición con I2 sólo se evalúa cuando se suministran los datos del dispositivo y el factor que corresponde a la norma de instalación y a su norma de producto. No se presupone un factor universal.

Esfuerzo térmico de cortocircuito:

\[
S_{min}=\frac{I_k\sqrt{t}}{k}
\]

El valor k no está codificado como constante global. Se debe suministrar para el material, aislamiento, temperaturas inicial/final y norma aplicable.

### 1.1 Caída de tensión calculada

El campo voltage_drop_inputs.kind admite:

- DC: resistivity_ohm_m_at_reference, temperature_coefficient_per_k, reference_temperature_c, operating_temperature_c, length_one_way_m, cross_section_mm2, current_a, parallel_runs_per_pole y nominal_voltage_v.
- AC_SINGLE_PHASE: los parámetros térmicos y geométricos anteriores, parallel_runs_per_phase, power_factor, power_factor_characteristic (LAGGING/LEADING), reactance_ohm_per_km y tensión nominal.
- AC_THREE_PHASE_BALANCED: los mismos datos AC, con sistema trifásico equilibrado.

El cálculo usa la resistividad a la temperatura de operación y la reactancia efectiva de la geometría instalada. No modela armónicos ni desequilibrio. Si se introduce además voltage_drop_pct, debe coincidir con el cálculo; una discrepancia cancela el registro en lugar de elegir silenciosamente uno de los dos valores.

### 1.2 Corriente prospectiva de falla

fault_model.type admite:
- AC_THEVENIN: tensión, resistencia y reactancia del equivalente de Thévenin en el punto de falla.
- DC_RESISTIVE_LOOP: tensión de fuente, resistencia interna de batería, resistencia de lazo de conductores y resistencia de barras/contactos.

El cálculo usa los parámetros que se aportan; no estima impedancias de red, decrementos de generador, contribución de motores ni corrientes limitadas por electrónica salvo que estén representados en el modelo entregado. Para estudios de protección de mayor complejidad se necesita red equivalente, X/R, tolerancias, fuente y condiciones mínima/máxima.

### 1.3 Secciones candidatas

candidate_sections contiene exclusivamente filas de tabla o referencias de fabricante aportadas por el ingeniero. Cada candidato incluye section_mm2, base_ampacity_a, source y, si no se proporciona voltage_drop_inputs, voltage_drop_pct.

La herramienta clasifica los candidatos numéricamente y selecciona el de menor sección que satisface todos los criterios ingresados. No descarga ni inventa tablas de ampacidad. El candidato seleccionado no queda liberado si la procedencia normativa no está completa y revisada.

## 2. Protección

Servicios incluidos:
- Capacidad de corte del dispositivo frente a la corriente prospectiva.
- Selección preliminar de fusibles gPV frente a categoría, corriente de diseño, tensión fría, máximo fusible serie y corriente inversa declarada.
- Selectividad por interpolación log-log entre puntos de curvas tiempo-corriente entregadas. No extrapola fuera de la curva.
- Condición TT RA·IΔn≤UL, sujeta a medición de electrodo y ensayo de disparo.
- Bucle TN Zs·Ia≤U0 y contraste del tiempo real de disparo frente al tiempo máximo introducido.
- Coordinación de SPD Uc≥Usystem,max y Up,efectivo≤Uw.

Estos servicios no determinan automáticamente el tipo de red, el riesgo de rayo, el esquema de neutro de un inversor, el calibre final, la coordinación de respaldo, I²t del fusible, TOV, capacidad frente a cortocircuito del SPD ni la selectividad total. Todo lo anterior se mantiene en HOLD hasta que se aporten los datos y verificaciones específicas.

## 3. BESS y cargas

### 3.1 Despacho temporal

El perfil contiene duration_h, pv_dc_power_w, load_ac_power_w y opcionalmente dc_load_power_w. Se introducen eficiencias del MPPT, inversor y batería, banda SOC, energía nominal, tensión mínima y corrientes máximas de carga/descarga.

El balance estima SOC, energía no servida, energía FV recortada y corrientes de batería por paso. Es un modelo de balance energético; no representa electroquímica, dispersión entre celdas, envejecimiento, térmica BMS ni tensión dinámica. Recorte FV por límites de carga o SOC se reporta como WARNING, no como energía de carga no servida.

### 3.2 Modelo dinámico 2RC

El modelo Thevenin 2RC calcula la tensión terminal de respuesta a una secuencia de corriente. Los parámetros OCV, R0, R1/C1 y R2/C2 deben identificarse por MPN, SOC, temperatura y envejecimiento. El módulo mantiene liberación HOLD hasta que exista identificación, validación fuera de muestra y coordinación con umbrales BMS/inversor.

### 3.3 Arranque de motor

La corriente nominal se calcula para 1φ o 3φ equilibrado a partir de potencia mecánica, eficiencia y factor de potencia. El arranque exige corriente y duración medida/OEM, PF de arranque y envolvente transitoria del inversor. No se aplica multiplicador genérico de corriente de rotor bloqueado.

## 4. Derating y ambiente

Las curvas 1D y superficies OEM 2D se interpolan únicamente dentro del dominio publicado. Se exige malla rectangular completa para superficie 2D. No se extrapola.

La revisión ambiental compara límites declarados de temperatura, altitud y humedad. IP, radiación solar, condensación, corrosión, ventilación, vibración y carga sísmica requieren evaluaciones separadas cuando sean aplicables.

El estado térmico del proyecto exige una curva por cada MPN crítico seleccionado; una curva de una familia o una revisión no se copia a otro modelo.

## 5. BOM, suministro y economía

### 5.1 Cotización

Cada cotización requiere fabricante, MPN, cantidad, proveedor, moneda, fecha, vigencia, referencia de oferta, URL, Incoterm y lugar nombrado, país de entrega, stock, plazo, garantía y tratamiento explícito de flete e impuestos.

Las cotizaciones USD/EUR requieren FX a PEN con fuente y fecha. La función no estima aranceles, IGV, aduanas, brokerage ni transporte local: sólo suma importes ingresados. El estado PASS sólo indica que el registro y sus datos comerciales superaron el control; no es una oferta vinculante ni una confirmación de disponibilidad.

### 5.2 TCO/NPC y LCOE

Se requieren series anuales de OPEX, mantenimiento y energía entregada de la misma longitud temporal, calendario explícito de reposiciones, valor residual, tasa de descuento y base REAL o NOMINAL consistente.

\[
NPC=CAPEX+\sum_t\frac{OPEX_t+Mantenimiento_t+Reposiciones_t}{(1+r)^t}
-\frac{ValorResidual}{(1+r)^N}
\]

\[
LCOE=\frac{NPC}{\sum_t E_{AC,t}/(1+r)^t}
\]

La frontera energética es la energía AC entregada al bus de cargas que declara el proyecto. Costes externos no incluidos en los flujos no se inventan.

## 6. Matriz normativa

Cada fila declara requisito, norma, edición, cláusula, aplicabilidad, método, evidencia, página/ubicación, responsable y fecha. Un requisito NOT_APPLICABLE exige justificación y revisión; un estándar obligatorio sin filas queda HOLD.

La matriz audita las declaraciones y evidencias. No interpreta automáticamente textos normativos ni declara por sí misma aplicabilidad legal. El responsable del proyecto debe verificar la edición adoptada, modificaciones vigentes, autoridad competente y límites del alcance.

## 7. Referencias y alcance de uso

El catálogo del repositorio contiene referencias nacionales peruanas y normas IEC para array FV, cableado, sobrecorriente, interruptores, fusibles gPV, SPD, puesta a tierra, baterías y conversión de potencia. La existencia de una referencia en el catálogo no implica que todas sus cláusulas sean aplicables a un proyecto concreto.

En particular, IEC 62548-1 se limita al campo FV y equipos dentro de su alcance; no sustituye los estudios de almacenamiento, cargas y distribución. La selección de norma debe registrarse en la matriz de cumplimiento con la cláusula exacta y edición efectivamente adoptada.

## 8. Condición de liberación

La liberación es multidisciplinaria y por alcance. Un circuito no aprobado bloquea la memoria de conductores; una fila normativa no revisada bloquea su requisito; un MPN sin cotización bloquea el coste de la BOM; un equipo sin curva OEM bloquea el derating de ese MPN.

Ningún resultado sustituye cálculos firmados, inspección, ensayos, aprobación de autoridad, aceptación del propietario, FAT/SAT ni puesta en servicio. El estado final no debe interpretarse como autorización de construcción si las verificaciones de campo y la documentación de proyecto aún están pendientes.

## Endurecimientos de liberación incorporados

- **Protección de sobrecorriente:** se separan la corriente de falla máxima (capacidad de corte y esfuerzo térmico) y la corriente mínima al extremo remoto (operación garantizada y tiempo de desconexión). El dispositivo debe corresponder a la tensión nominal, tipo AC/DC, categoría y revisión exactas. `I2` y `k2` no se omiten: faltantes implican HOLD.
- **Selectividad:** el screening TCC utiliza la envolvente de tolerancia más desfavorable (máximo tiempo downstream y mínimo upstream), sólo dentro del dominio publicado. La liberación exige referencia de curvas, ajustes, tolerancias y revisión; una malla de muestreo no sustituye una tabla OEM de selectividad.
- **Puesta a tierra TT:** `RA·IΔn ≤ UL` no basta. También se exige tiempo de disparo medido, ensayo de RCD, medición del electrodo, continuidad PE y equipotencialidad. TN requiere medición Zs, curva real, tiempo y ensayos de PE/bonding.
- **SPD:** el cálculo `Uc/Ucpv` y `Up,eff ≤ Uw` no sustituye estudio de riesgo, tipo/ubicación, coordinación de respaldo ni referencia del dispositivo aguas arriba; esos elementos se documentan.
- **BOM:** no se suman cotizaciones alternativas del mismo MPN. La liberación exige oferta única seleccionada por MPN, cantidad igual al BOM y entrega declarada en Perú.
- **Térmico OEM:** la variante introducida en el estudio debe coincidir con el MPN de la evidencia. Se prohíbe extrapolar la curva OEM.
- **Despacho BESS:** la energía de carga almacenada se separa de la pérdida de conversión interna; el recorte sólo representa energía FV no aprovechada por limitación de potencia/SOC. Energía no servida es FAIL; recorte gestionado es WARNING.
- **Arranque de motor:** además de corriente y duración, se compara potencia aparente transitoria frente al límite VA del inversor. El arranque requiere curva/corriente medida u OEM del motor y starter exactos.
- **Economía:** los años con energía AC cero pueden permanecer en el horizonte si el total descontado de energía es positivo. La evidencia se identifica como cálculo/medición determinista de energía AC anual; no se incorpora forecasting/ML.

