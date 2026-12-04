# Modelo de datos del proyecto solar

El proyecto separa cuatro niveles que no deben mezclarse:

1. **Proyecto y decisiones de diseño:** topología solar, módulos en serie (Nₛ), strings en paralelo (Nₚ), longitudes reales, secciones seleccionadas, límites de DoD, escenarios y supuestos explícitos.
2. **Componentes y datos OEM:** fabricante, MPN/variante, atributos de ficha, límites, tolerancias, condiciones de ensayo, puertos y evidencia documental.
3. **Condiciones de sitio y operación:** temperatura ambiente/célula, irradiancia, perfiles de carga, corrientes y mediciones.
4. **Resultados calculados:** salidas de ecuaciones y verificaciones derivadas, siempre con referencia a entradas y versión del modelo.

## Procedencia y verificación

Cada atributo conserva valor original, unidad original, unidad normalizada, condición de operación, documento, revisión, página/hoja/tabla, fragmento de evidencia y estado. Los candidatos extraídos son UNVERIFIED_CANDIDATE; no se usan en cálculos críticos hasta su revisión.

## Reglas de resolución de variables

El catálogo data/catalogs/solar_variable_catalog.json declara para cada entrada:
- ecuaciones en las que participa;
- rol de origen (diseño, OEM, sitio, medición o derivado);
- si puede extraerse desde un datasheet;
- si es editable por el usuario;
- tipos de componente pertinentes;
- política para utilizar la variable.

Nₛ y Nₚ son decisiones del proyecto y no se extraen del datasheet del módulo. Voc, Isc, Vmp, Imp, Pmax, coeficientes térmicos, NOCT/NMOT y ratings de equipo se extraen como candidatos OEM. Irradiancia y temperatura operativa pertenecen al escenario o a mediciones. Las salidas derivadas se resuelven desde ecuaciones anteriores.

Un dato desconocido no equivale a cero. Si falta una entrada requerida, si hay discrepancia de variante/condición o si la procedencia no está verificada, el estado es HOLD. Los resultados PASS de ecuaciones aisladas no certifican la instalación completa.
