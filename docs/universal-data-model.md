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

DoD seleccionada es Clase A, limitada por un valor máximo OEM/BMS Clase B verificado. Los factores de ampacidad, corriente normativa, caída máxima y constante térmica son Clase F; no se aceptan sin jurisdicción, edición, cláusula/tabla, documento y página.

## Procedencia y verificación

Cada valor conserva valor y unidad original, unidad normalizada, condición de operación, fabricante, MPN/variante, documento, revisión, página/hoja/tabla, fragmento de evidencia y estado. Los candidatos extraídos son \`UNVERIFIED_CANDIDATE\`; no entran en cálculos críticos hasta revisión.

## Resolución de entradas

Las variables A se solicitan al proyecto; B se extraen como candidatos de la variante exacta; C se asignan al escenario; D se registran desde medición; E se calculan desde ecuaciones previas; F se resuelven con una fuente normativa exacta y verificada. Si falta una variable, unidad, variante, condición o fuente, estado HOLD. FAIL requiere incumplimiento demostrado.

Los factores normativos citados pero no respaldados por edición/cláusula se mantienen inhabilitados en \`data/catalogs/solar_standards_catalog.json\`. La presencia de un número en un notebook no lo convierte en constante de cálculo del motor.
