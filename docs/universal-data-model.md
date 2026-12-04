# Modelo de datos del proyecto solar

El modelo separa seis clases primarias de variables y mantiene procedencia secundaria cuando una decisión se limita mediante un parámetro OEM.

## Clases A–F

- **A — Diseño/usuario:** topología, Nₛ, Nₚ, longitud real, sección seleccionada, condiciones de diseño, perfil de carga, DoD elegida y supuestos explícitos.
- **B — OEM/datasheet:** valores de placa, límites, coeficientes, curvas, eficiencias y ratings específicos de la variante.
- **C — Sitio/escenario:** temperatura ambiente/célula del escenario, irradiancia, instalación, agrupamiento y condiciones ambientales.
- **D — Medición:** lecturas con instrumento, incertidumbre, resolución y timestamp.
- **E — Calculada:** resultados reproducibles enlazados a ecuación, versión y entradas.
- **F — Normativa/tabla:** valores de códigos y tablas con jurisdicción, edición, cláusula/tabla, documento y página.

El catálogo \`data/catalogs/solar_variable_catalog.json\` asigna una clase primaria a cada variable y define sus ecuaciones, unidad, rol, componente, posibilidad de extracción y política de resolución.

## Reglas clave de asignación

Nₛ y Nₚ son Clase A; nunca se extraen de la ficha de un módulo. La longitud de ruta y sección final del cable también son decisiones del proyecto. Una sección comercial que aparezca en el datasheet del cable se conserva como alternativa OEM candidata, no como sección seleccionada.

Voc, Isc, Vmp, Imp, Pmax, coeficientes térmicos, NOCT/NMOT y ratings OEM son Clase B. La temperatura ambiente y la irradiancia de escenario son Clase C. Las temperaturas medidas son Clase D; las temperaturas calculadas por NOCT son Clase E. Pmax OEM y Vmp×Imp calculado se registran por separado.

DoD seleccionada es Clase A y se compara con `depth_of_discharge_max_pct` (Clase B) verificada. El límite no se almacena bajo el mismo ID que la selección del diseñador. La tensión objetivo de carga también es Clase A y se comprueba contra `battery_charge_voltage_max_v` y `mppt_battery_voltage_max_v`, ambas Clase B; se utiliza el límite más restrictivo. Una ausencia o un dato sin verificar mantiene HOLD. Los factores de ampacidad, corriente normativa, caída máxima y constante térmica son Clase F; no se aceptan sin jurisdicción, edición, cláusula/tabla, documento y página.

## Procedencia y verificación

Cada valor conserva valor y unidad original, unidad normalizada, condición de operación, fabricante, MPN/variante, documento, revisión, página/hoja/tabla, fragmento de evidencia y estado. Los candidatos extraídos son \`UNVERIFIED_CANDIDATE\`; no entran en cálculos críticos hasta revisión.

## Resolución de entradas

Las variables A se solicitan al proyecto; B se extraen como candidatos de la variante exacta; C se asignan al escenario; D se registran desde medición; E se calculan desde ecuaciones previas; F se resuelven con una fuente normativa exacta y verificada. Si falta una variable, unidad, variante, condición o fuente, estado HOLD. FAIL requiere incumplimiento demostrado.

Los factores normativos citados pero no respaldados por edición/cláusula se mantienen inhabilitados en \`data/catalogs/solar_standards_catalog.json\`. La presencia de un número en un notebook no lo convierte en constante de cálculo del motor.


## Integración BESS y conversión en la interfaz

La vista **Almacenamiento y conversión** enlaza el resultado DC FV vigente de EQ-PV-006 con los modelos EQ-BAT-001 a EQ-BAT-004, EQ-MPPT-001/002 y EQ-INV-001/002/003. Las topologías de batería en serie/paralelo son decisiones de usuario; SOH se registra como medición con fuente/método/fecha. Los límites OEM de DoD, tensión de carga, corriente MPPT/batería y surge BMS se conservan separados y deben estar verificados.

La interfaz agrega con criterio conservador los límites duplicados publicados por batería y BMS: para límites máximos utiliza el menor valor verificable. No transforma candidatos no verificados en datos válidos. La salida FV anterior se invalida al volver a ejecutar Configuración FV para evitar reutilizar un resultado obsoleto.


## Variables para modelos físicos de conductores

EQ-CABLE-001, EQ-CABLE-005 y EQ-CABLE-006 distinguen decisiones A (longitud, sección elegida, paralelismo, tensión nominal), condiciones C (temperatura de operación), parámetros B (resistividad y coeficiente térmico a temperatura de referencia, reactancia efectiva AC) y entradas de operación (corriente y factor de potencia). La reactancia AC conserva una condición que identifica si corresponde al lazo monofásico o a una fase trifásica y a la geometría instalada.

La vista **Conductores · caída de tensión** ejecuta solo modelos resistivos/fasoriales físicos. No adopta límites porcentuales normativos ni sustituye ampacidad, cálculo de cortocircuito o selección de protecciones.
