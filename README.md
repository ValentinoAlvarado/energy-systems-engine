# Energy Systems Engine

Plataforma extensible para registrar, modelar, dimensionar, comparar y auditar sistemas energéticos. El producto es agnóstico a fabricantes, marcas, modelos, potencias, tensiones y topologías. NG-DEMO-165 es únicamente un caso de validación.

## Principios

1. No existen listas blancas de fabricantes. El usuario puede registrar equipos y categorías nuevos.
2. Los documentos producen evidencia y candidatos; no certifican por sí mismos los datos.
3. Los datos desconocidos permanecen desconocidos. No se sustituyen por cero ni por valores asumidos.
4. La compatibilidad se evalúa sobre puertos, condiciones de operación, parámetros y reglas del dominio; nunca por coincidencia de marca.
5. PASS requiere evidencia suficiente, FAIL una incompatibilidad demostrada y HOLD información insuficiente o reglas pendientes.
6. Los modelos físicos se habilitan solo cuando sus parámetros, condiciones de uso y validación están definidos.

## Inicio local (Windows / PyCharm)

    py -3.13 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    pip install -e ".[dev]"
    streamlit run apps/web/app.py

## Flujo de aplicación

- **Proyecto:** define objetivo, jurisdicción y topología libre.
- **Catálogo universal:** registra categorías, tecnologías, marcas, modelos, atributos y puertos personalizados.
- **Documentación:** procesa PDF, DOCX, XLSX, XLSM, CSV, TXT y Markdown para recuperar evidencia textual/tabular.
- **Arquitectura:** define conexiones entre puertos concretos y puntos de diseño.
- **Compatibilidad:** aplica comprobaciones genéricas de medios, direccionalidad, señal, rangos eléctricos y parámetros de comunicación.
- **Requisitos y selección:** evalúa límites definidos por el usuario contra atributos de componentes.
- **Auditoría y BOM:** exporta el espacio de trabajo, la matriz de compatibilidad y la lista de materiales en JSON/CSV.
- **Modelos y ecuaciones / atributos:** consulta el catálogo técnico existente.
- **Análisis fotovoltaico:** vertical especializada de módulos FV; no limita el resto de la plataforma.

## Estados

- PASS: todas las reglas implementadas evaluadas en esa interfaz tienen datos suficientes y cumplen.
- FAIL: al menos una condición evaluada demuestra una incompatibilidad.
- HOLD: falta un dato crítico, existe solapamiento parcial o todavía no hay una regla de dominio implementada.

Un resultado PASS de una conexión no certifica el sistema completo, la seguridad reglamentaria, la coordinación de protecciones ni la instalación física.

## Documentación

El lector documental conserva páginas/hojas/tablas y recupera contenido bruto. El mapeo semántico de tablas a parámetros canónicos todavía requiere revisión humana; OCR, interpretación semántica general y validación OEM automatizada no están implementados. Los valores manuales o extraídos permanecen sin verificar hasta contrastarse con su fuente.

## Arquitectura

- apps/: interfaces y API.
- packages/energy_engine/domain/: entidades, atributos, puertos y procedencia.
- packages/energy_engine/datasheet_parser/: lectores y extracción documental.
- packages/energy_engine/compatibility/: reglas y evaluadores de conexión.
- packages/energy_engine/physics/: modelos físicos.
- packages/energy_engine/selection/: requisitos y selección.
- packages/energy_engine/optimization/: formulación y adaptadores de solver.
- data/: catálogos, esquemas y casos de referencia.
- tests/: pruebas unitarias, integración y casos de ingeniería.

## Limitaciones conocidas de esta versión

La ingesta extrae evidencia genérica, pero aún no asigna de manera fiable todos los atributos a todos los dominios. Las reglas de conexión implementadas cubren comprobaciones base para DC, AC y comunicación; otros dominios permanecen HOLD hasta incorporar reglas especializadas. El optimizador no debe presentarse como operativo ni óptimo mientras no exista solver configurado y probado. La persistencia actual es de sesión con exportación/importación JSON; no es una base multiusuario persistente.

## Despliegue

Punto de entrada Streamlit: apps/web/app.py. En Streamlit Community Cloud seleccionar ese archivo y la rama de despliegue. Los archivos cargados y datos de sesión no son almacenamiento documental persistente ni deben utilizarse como repositorio confidencial.
