# Solar Energy Systems Engine

Aplicación de ingeniería para diseñar, dimensionar, seleccionar, verificar y auditar sistemas fotovoltaicos. El alcance del producto es solar: módulos FV, strings, MPPT, baterías/BMS, inversores, conversión DC/DC, distribución DC/AC, conductores, conexiones, protecciones, cargas e instrumentación.

La plataforma es independiente de fabricante, marca y modelo dentro de ese alcance. El demostrador NG-DEMO-165 es un caso de validación, no una plantilla que limite la potencia, tensión o arquitectura de los proyectos.

## Principio de variables

El motor distingue explícitamente:

- **Decisiones de diseño:** el usuario controla, por ejemplo, módulos en serie (Nₛ), strings en paralelo (Nₚ), longitud de tendido, sección seleccionada, límites de diseño y condiciones del escenario. No se extraen automáticamente de un datasheet.
- **Parámetros OEM:** Voc, Isc, Vmp, Imp, Pmax, coeficientes térmicos, NOCT/NMOT, límites de MPPT, ratings de batería/BMS e inversor, resistencias de cable, entre otros. Se extraen como candidatos ligados al MPN, revisión, condición y ubicación documental.
- **Condiciones de sitio y operación:** temperatura ambiente/célula, irradiancia, cargas y corrientes del escenario. Proceden de mediciones, fuentes ambientales o entradas explícitas del proyecto.
- **Variables calculadas:** resultados derivados de ecuaciones previas. No se sustituyen por valores OEM equivalentes; estos últimos se conservan como comprobación independiente.

Un candidato extraído no es un dato verificado. Si falta evidencia, unidad, variante o condición de operación, la ecuación permanece en HOLD. No hay valores cero, promedios ni eficiencias genéricas implícitas.

## Inicio local (Windows / PyCharm)

    py -3.13 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    pip install -e ".[dev]"
    streamlit run apps/web/app.py

## Flujo principal

1. **Proyecto solar:** objetivo, jurisdicción y topología (aislado, conectado a red o híbrido).
2. **Configuración FV:** Nₛ, Nₚ, condiciones de sitio, temperatura de diseño, presupuesto de pérdidas y opciones de conductor.
3. **Catálogo de componentes:** módulos, MPPT, inversores, baterías/BMS, cables, terminales, protecciones, barras, cargas e instrumentos.
4. **Documentación solar:** extracción de texto/tablas y candidatos pertinentes a las ecuaciones solares. La variante y la evidencia se revisan antes de verificar.
5. **Arquitectura y compatibilidad eléctrica:** conexiones dirigidas entre puertos y puntos de diseño.
6. **Requisitos, auditoría y BOM:** evaluación PASS/FAIL/HOLD, exportación JSON/CSV e historial de procedencia de la sesión.
7. **Modelos y ecuaciones:** catálogo de ecuaciones y variables de entrada.

## Ecuaciones FV ejecutables

EQ-PV-001 a EQ-PV-006 están implementadas en packages/energy_engine/physics/pv/solar_equations.py, con validación de entradas y sin valores predeterminados ocultos. La página Configuración FV resuelve las variables desde el proyecto y el componente elegido y ejecuta las ecuaciones cuando sus entradas están listas.

Las ecuaciones de batería, convertidores, AC, conductores y economía permanecen registradas como relaciones y dependencias; no todas cuentan todavía con un dimensionador integral ejecutable.

## Estados

- **PASS:** ecuación o regla ejecutada con entradas suficientes y verificadas.
- **FAIL:** incumplimiento demostrado o selección que contradice un límite OEM verificado.
- **HOLD:** datos ausentes, candidatos sin verificar, ambigüedad de unidad/condición o regla todavía no implementada.

PASS de una ecuación aislada no certifica el sistema, la seguridad, la coordinación de protecciones ni la instalación física.

## Estado y brechas conocidas

- El dimensionamiento de conductores requiere completar ampacidad, factores de corrección, instalación, temperatura, agrupamiento, cortocircuito y coordinación de protecciones.
- El optimizador de configuración/coste todavía no cuenta con backend de solver ejecutable ni validación de optimalidad.
- La persistencia actual es de sesión con exportación/importación JSON; no es multiusuario ni una base persistente compartida.
- La ingesta documental conserva texto, tablas y evidencia. La extracción semántica completa de cualquier disposición OEM y el OCR todavía requieren implementación.
- Los valores de cable, protecciones y baterías no se consideran aprobados únicamente por coincidencia de tensión/corriente nominal.

## Arquitectura

- apps/web/: interfaz Streamlit y vistas.
- packages/energy_engine/domain/: entidades, atributos, puertos y procedencia.
- packages/energy_engine/datasheet_parser/: lectura documental y candidatos.
- packages/energy_engine/physics/pv/: ecuaciones y resolución de variables FV.
- packages/energy_engine/compatibility/: reglas de conexión.
- packages/energy_engine/selection/: requisitos y selección.
- packages/energy_engine/optimization/: interfaz de optimización aún sin solver operativo.
- data/catalogs/: componentes, atributos, fórmulas y solar_variable_catalog.json.
- tests/: pruebas unitarias, integración y caso NG-DEMO-165.

## Despliegue

Punto de entrada Streamlit: apps/web/app.py. En Streamlit Community Cloud se selecciona el repositorio, la rama y ese archivo. Los archivos y datos de sesión no constituyen almacenamiento documental persistente ni deben considerarse repositorio confidencial.
