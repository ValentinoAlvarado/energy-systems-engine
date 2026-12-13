# Arquitectura de Solar Energy Systems Engine

## Separación de responsabilidades

La aplicación implementa un flujo de ingeniería fotovoltaica. La interfaz Streamlit orquesta el proyecto; el núcleo Python mantiene catálogos, lectores, resolución de variables, ecuaciones, compatibilidad y selección.

- apps/web/: interfaz y vistas Streamlit.
- packages/energy_engine/domain/: componentes, atributos, puertos y procedencia.
- packages/energy_engine/datasheet_parser/: lectura documental, tablas y candidatos.
- packages/energy_engine/physics/pv/: ecuaciones FV y políticas de origen/resolución de variables.
- packages/energy_engine/compatibility/: compatibilidad eléctrica entre equipos y puertos.
- packages/energy_engine/selection/: requisitos y selección de componentes.
- packages/energy_engine/optimization/: contratos de problema/solver; todavía sin backend ejecutable.
- data/catalogs/: componentes solares, atributos, fórmulas y catálogo de variables.

## Independencia de fabricante

El catálogo admite fabricantes y modelos nuevos sin listas blancas. La compatibilidad depende de atributos, puertos, condiciones y reglas eléctricas; no de la coincidencia de marca.

## Resolución de variables

Una decisión del usuario no se rellena desde un datasheet. Un parámetro OEM extraído permanece como candidato hasta que se verifiquen MPN, revisión, condición, unidad y evidencia. Las condiciones meteorológicas/operativas son datos de escenario y los resultados derivados conservan la ecuación que los produjo.

## Estados

PASS requiere entradas suficientes y verificadas para la regla ejecutada. FAIL requiere una incompatibilidad demostrada. HOLD identifica evidencia insuficiente o una regla aún no implementada. Ningún PASS local equivale a una certificación global.

## Escalabilidad

La persistencia compartida/multiusuario, el solver de optimización, la extracción semántica OEM general y el OCR no están completados. El workspace actual utiliza estado de sesión y exportación/importación JSON.


## Selección paramétrica en inventario local y proveedores

Los candidatos del inventario local y los resultados de Mouser, Nexar y DigiKey utilizan el mismo evaluador de restricciones. Las reglas se derivan de las variables calculadas por el motor y se comparan únicamente cuando existe atributo y unidad canónica coincidente. Los incumplimientos demostrados se excluyen de las opciones normales; los datos ausentes, unidades no coincidentes, valores no finitos o reglas no evaluables permanecen en HOLD. CANDIDATE_PASS es un filtro preliminar y nunca equivale a verificación OEM, coordinación de protecciones ni aprobación de diseño. La selección actual se conserva visible cuando pasa a FAIL para exigir una sustitución explícita y evitar cambios silenciosos.
