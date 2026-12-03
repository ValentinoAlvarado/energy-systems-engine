# Energy Systems Engine — Auditoría de implementación del repositorio

**Fecha de auditoría:** 2026-12-03  
**Repositorio:** \`ValentinoAlvarado/energy-systems-engine\`  
**Rama auditada:** \`main\`  
**Commit auditado:** \`083378c6fd72cfbf1451c4456f8ba742316ee5a5\`  
**Rama de documentación:** \`docs/product-selection-spec-v1\`  
**Alcance de auditoría:** brecha entre el código visible en GitHub y \`docs/product-specification-v1.md\`.  
**Método:** inspección de árbol, archivos fuente, configuración, pruebas y ejecución de GitHub Actions. No se ejecutó código local ni se alteró \`main\`.

---

## 1. Dictamen ejecutivo

El repositorio tiene una base Python modular y una primera aplicación Streamlit para ingestión documental, extracción inicial de parámetros fotovoltaicos y visualización de un catálogo de ecuaciones. La arquitectura actual es aprovechable.

**El producto de selección técnica y económica todavía no está implementado.** Hoy existe principalmente un espacio documental con extracción parcial FV y funciones iniciales de ingeniería. No existe un flujo integral de proyecto → requisitos → catálogo comercial → evaluación → comparación multiobjetivo → recomendación → BOM.

La brecha más importante no es la cantidad de ecuaciones: es que el código aún no representa completamente productos comerciales, variantes, ofertas, requisitos de proyecto, reglas técnicas por familia, precios peruanos ni recomendaciones.

### Estado por capacidad

| Capacidad objetivo | Estado auditado | Prioridad |
|---|---|---:|
| Interfaz de carga documental | Parcial implementada | P1 |
| Extracción y evidencia fotovoltaica | Parcial implementada | P1 |
| OCR | No implementado | P2 |
| Extracción semántica LLM | Contrato + adaptador Noop | P2 |
| Parsers para categorías energéticas | No implementados fuera de PV | P1 |
| Catálogo universal de productos y variantes | Modelo inicial genérico; insuficiente | P0 |
| Procedencia por atributo/documento | Parcial; faltan campos críticos | P0 |
| Catálogo comercial y ofertas | No implementado | P0 |
| Precios/stock del mercado peruano | No implementado | P0 |
| Requisitos configurables de proyecto | No implementados como flujo de producto | P0 |
| Compatibilidad determinista | Funciones iniciales; no evaluación de sistema | P0 |
| Economía CAPEX/OPEX/TCO | Función CAPEX elemental; no TCO | P0 |
| Recomendación multiobjetivo/Pareto | No implementada | P0 |
| Adaptador del pronosticador FV propio | No encontrado en el árbol auditado | P0 |
| Persistencia multi-proyecto | No implementada | P1 |
| API de selección/recomendación | No implementada | P1 |
| BOM e informes de recomendación | No implementados | P1 |
| CI Windows/Linux | Implementado y verde en último run | — |

P0 significa que bloquea la propuesta de valor central; P1 es necesario para un primer flujo utilizable; P2 es capacidad posterior o ampliación del primer flujo.

## 2. Baseline y evidencia de CI

El último commit de \`main\` examinado es:

- SHA: \`083378c6fd72cfbf1451c4456f8ba742316ee5a5\`
- Mensaje: \`feat: expand document workspace and equation catalog\`
- Fecha: 2026-12-03 10:46:19 UTC.
- Workflow: \`Python validation\`, run \`47089381139\`.
- Resultado del job Windows / Python 3.13: \`success\`.
- Resultado del job Ubuntu / Python 3.13: \`success\`.
- Ambos jobs completaron instalación del paquete y ejecución de \`python -m pytest -v\`.

Esto acredita que la suite existente pasó en esos dos runners para ese commit. No demuestra cobertura suficiente de los requisitos nuevos ni comportamiento productivo del selector. No se infiere número de pruebas, cobertura porcentual o validación de ingeniería a partir del estado verde.

Workflow: \`.github/workflows/python-validation.yml\`.

## 3. Auditoría por módulo existente

### 3.1 Aplicación web

**Archivos:** \`apps/web/app.py\`, \`apps/web/services/upload_service.py\`, \`apps/web/components/attribute_table.py\`, \`apps/web/components/document_preview.py\`, \`apps/web/components/equation_catalog.py\`.

Existe:
- Streamlit con carga múltiple de PDF, DOCX, XLSX, CSV, TXT e imágenes.
- Previsualización del documento y presentación de candidatos extraídos.
- Selector de modelo para documentos FV con varias columnas/modelos detectados.
- Pestaña de catálogo de ecuaciones.
- Inventario documental de la sesión.

Limitaciones:
- No hay flujo de creación de proyecto ni especificación de requisitos.
- No hay catálogo de productos comerciales, filtros por MPN, comparación de variantes ni activos existentes.
- No hay ofertas, precios, proveedores, stock, TCO ni ranking multiobjetivo.
- El inventario mostrado es de documentos de la sesión, no inventario técnico persistente.
- La app guarda en \`data/inbox/datasheets\`; la persistencia del filesystem de un despliegue alojado no está resuelta.
- La interfaz reconoce imágenes como entrada, pero informa que OCR no está habilitado.

**Conclusión:** conservar como punto de partida del espacio documental; no ampliar la UI añadiendo pestañas aisladas sin introducir primero los casos de uso de proyecto, catálogo y selección.

### 3.2 Ingesta y extracción documental

**Archivos:** \`packages/energy_engine/datasheet_parser/pipeline.py\`, \`pdf_reader.py\`, \`text_extractor.py\`, \`pv_parameters.py\`, \`apps/web/services/upload_service.py\`.

Existe:
- Lectura PDF con PyMuPDF y extracción de tablas.
- Lectura de DOCX, XLSX, CSV y TXT.
- Parser de parámetros de módulo FV basado en reglas/etiquetas y extracción de tablas.
- Selección explícita de la columna del modelo objetivo en tablas multi-modelo.
- Evidencia textual, condición de referencia y localización de tabla/página en los candidatos.
- Estado \`UNVERIFIED_CANDIDATE\`.

Limitaciones:
- El extractor especializado implementado es fotovoltaico; no hay extractores por categoría para MPPT, inversores, baterías/BMS, protecciones, medidores, cables, generadores, eólica o hidráulica.
- Las imágenes se marcan para OCR; no se ejecuta OCR.
- No hay clasificación documental completa ni un flujo general que identifique de forma robusta fabricante, MPN, revisión, variante y tabla de características para cualquier familia.
- El almacenamiento no muestra un registro persistente de documento con hash SHA-256 y relación a cada atributo.
- La clave de sesión de la app usa nombre/tamaño; no es identidad documental robusta ni deduplicación criptográfica.
- La extracción produce candidatos; no hay aún cola/estado persistente de revisión y aprobación.

**Conclusión:** conservar el pipeline y la extracción PV como primer parser de familia; desacoplar lectores, extractores, normalizadores y revisión humana antes de añadir nuevas familias.

### 3.3 Adaptador LLM y OCR

**Archivos:** \`packages/energy_engine/datasheet_parser/llm/base.py\`, \`noop.py\`.

Existe un protocolo \`StructuredExtractionAdapter\` y un \`NoopExtractionAdapter\`. El adaptador Noop retorna \`NOT_CONFIGURED\` y no extrae atributos.

No se encontró proveedor real, ejecución LLM, validación estructurada de respuestas del proveedor ni integración OCR en el pipeline.

**Conclusión:** existe un punto de extensión, no una capacidad LLM implementada. Añadir proveedor solo después de definir salida JSON estricta, evidencia obligatoria, revisión humana, política de datos y manejo de errores.

### 3.4 Modelo de dominio, catálogo y procedencia

**Archivos:** \`packages/energy_engine/domain/models/attribute.py\`, \`component.py\`, \`datasheet.py\`, \`provenance.py\`, \`requirements.py\`; \`data/schemas/component.schema.json\`.

Existe:
- \`AttributeValue\` con nombre canónico, valor, unidad, valor original, incertidumbre y estado de verificación.
- \`Component\` con ID, categoría, fabricante, modelo, atributos y lista de puertos.
- Modelo \`Provenance\` con archivo, página, sección, tabla, fila/columna, método, versión del parser, revisión y confianza.
- Schema JSON genérico de componente.

Brechas:
- El modelo no separa de manera suficiente familia comercial, producto, variante/MPN, equipo de proyecto, oferta de proveedor y observación de precio.
- Los puertos son diccionarios genéricos, no modelos tipados por dominio/dirección.
- \`AttributeValue\` no contiene directamente una relación estructurada a uno o varios registros de evidencia.
- \`Provenance\` tiene \`source_revision\`, pero no contiene hash del documento, URL canónica, fecha de consulta/publicación ni licencia/condiciones de uso.
- El schema actual permite objetos genéricos para atributos, puertos y procedencia; no valida atributos críticos por categoría, dimensión/unidad, límites, condición ni origen.
- No hay historial/auditoría de correcciones humanas ni resolución de conflicto entre dos fuentes.

**Conclusión:** extender el dominio antes de añadir más parsers. Evitar crear un catálogo universal que consista solo en atributos JSON arbitrarios.

### 3.5 Física y catálogo de ecuaciones

**Archivos:** \`packages/energy_engine/physics/**\`, \`data/catalogs/equation_catalog.json\`, \`docs/model-catalog.md\`.

Existe:
- Función residual de modelo de un diodo FV.
- Corrección térmica de Voc y otras funciones físicas iniciales.
- Funciones parciales de conversión, almacenamiento y balance DC.
- Registro básico de modelos físicos.
- Catálogo JSON con 33 formulaciones en seis dominios.

Limitaciones para el producto:
- El catálogo de ecuaciones no es un catálogo de productos ni de materiales comerciales.
- Algunas ecuaciones están catalogadas, parciales o virtuales; el estado del catálogo no implica calibración o validación experimental.
- El \`SimulationRunner\` permanece sin integrador implementado.
- No se observa todavía un flujo que use todos los modelos para derivar atributos y evaluar una selección completa.

**Conclusión:** conservar los modelos útiles como herramientas de evaluación; no priorizar aumentar el número de ecuaciones por encima del catálogo de productos, requisitos y economía.

### 3.6 Compatibilidad determinista

**Archivos:** \`packages/energy_engine/compatibility/electrical.py\`, \`communications.py\`, \`topology.py\`, \`evaluator.py\`.

Existe:
- Regla básica de inclusión de un intervalo de tensión.
- Comparación de protocolo, baudrate y framing.
- Función de clasificación de checks con información crítica desconocida.
- Funcionalidad inicial de topología.

Brechas:
- No existe motor completo de reglas por familia/puerto que cubra dirección, polaridad, rango operativo/absoluto, corriente, potencia, fases, condiciones térmicas, derating y condiciones de instalación.
- No hay matriz integrada de compatibilidad entre productos candidatos y activos existentes.
- El resultado no ofrece aún un diagnóstico completo con evidencia por límite, ecuación, margen y procedencia.
- La clasificación actual usa estados \`COMPATIBLE\`, \`INCOMPATIBLE\` y \`NOT_VERIFIABLE\`; debe alinearse con un contrato único de resultado por regla y por topología.

**Conclusión:** el módulo es un esqueleto reutilizable, no un validador de sistemas listo para recomendar.

### 3.7 Economía y optimización

**Archivos:** \`packages/energy_engine/optimization/problem.py\`, \`solver.py\`, \`objective.py\`, \`constraints.py\`.

Existe:
- \`SelectionProblem\` con IDs de candidatos, costos y capacidades requeridas.
- Validación de longitud y costos no negativos.
- Función \`capex\` que suma el costo de los elementos seleccionados.
- Función de cobertura de capacidades.

Brechas:
- \`SelectionSolver.solve()\` lanza \`SolverNotImplementedError\`; no existe solver operativo.
- No se modelan variables por familia, cantidades, topología, compatibilidad, reutilización, restricciones de seguridad ni disponibilidad.
- No existe CAPEX instalado, OPEX, mantenimiento, degradación, reemplazos, valor residual, tasa de descuento ni TCO.
- No existen ofertas/precios versionados por vendedor, moneda, fecha y ubicación peruana.
- No existe evaluación multiobjetivo, normalización de objetivos, frontera de Pareto, política de pesos o análisis de sensibilidad.
- El pseudocódigo MINLP del documento de NotebookLM no debe copiarse como implementación: su llamada a \`scipy.optimize.milp\` corresponde a MILP y las restricciones mostradas no representan una selección integral de sistema.

**Conclusión:** este es el principal bloque funcional ausente. Primero formalizar selección y restricciones; elegir MILP, MINLP u otro método solo después de demostrar la forma matemática real del problema.

### 3.8 Pronóstico fotovoltaico propio

Se inspeccionó el árbol recursivo de \`main\` y se realizaron búsquedas en el repositorio para \`AutoGluon\`, \`forecast\`, \`q0.1\`, \`q0.5\` y \`q0.9\`. No se encontró código, adaptador, contrato, tests ni artefactos del pronosticador FV.

La especificación de producto exige integrar el modelo existente desde la primera versión. La ausencia de esos artefactos es un bloqueo de integración, no una razón para crear otro modelo.

Faltan para aceptar la integración:
- Repositorio/paquete del modelo y artefactos entrenados.
- Configuración exacta de inferencia y dependencias.
- Esquema de entrada, nombres/unidades de variables, frecuencia y zona horaria.
- Identificación de plantas/sitios y alcance geográfico.
- Esquema de salida q0.1/q0.5/q0.9 y metadatos temporales.
- Métricas/backtest vinculadas a la versión de modelo.
- Contrato de disponibilidad de covariables al momento de emisión.

La interfaz debe distinguir \`PREDICTED\`, \`MEASURED\` y \`SIMULATED\`; no debe usar datos meteorológicos observados retrospectivamente como si hubieran estado disponibles en la emisión del pronóstico.

### 3.9 API y persistencia

**Archivos:** \`apps/api/main.py\`, \`routers/datasheets.py\`, \`services/document_service.py\`, \`pyproject.toml\`, \`infrastructure/README.md\`.

Existe:
- FastAPI con endpoint de salud y endpoint de inspección PDF.
- El endpoint de API actual acepta PDF; la UI web ofrece más formatos mediante otro pipeline.
- Dependencias para FastAPI, Streamlit, PyMuPDF, DOCX y XLSX.

No se encontró:
- API para proyectos, requisitos, catálogo, ofertas, precios, compatibilidad, selección, pronóstico, recomendaciones o BOM.
- Modelos/repositorios/migraciones PostgreSQL.
- Persistencia multiusuario de proyectos y decisiones.
- Gestión de autenticación/roles ni política de retención.
- Almacenamiento documental persistente externo configurado.

**Conclusión:** conservar FastAPI, unificarlo con los mismos casos de uso que Streamlit y añadir persistencia explícita; no duplicar lógica en routers.

### 3.10 Pruebas

Existe cobertura inicial de:
- Parser PV y selección de columnas/modelos.
- Ingesta PDF y formatos.
- Compatibilidad básica.
- Dominio y catálogo de ecuaciones.
- Caso de ingeniería NG-DEMO-165 con ejemplo de Voc frío.

Las pruebas NG165 declaran explícitamente que los coeficientes/temperaturas del ejemplo son provisionales y necesitan datos OEM verificados. No deben usarse como aprobación de equipo.

Faltan tests de catálogo comercial, MPN, proveniencia/hash, revisión humana, ofertas/precios, moneda, compatibilidad completa, restricciones por familia, TCO, Pareto, recomendación, forecast adapter, separación de procedencias y persistencia.

## 4. Hallazgos arquitectónicos

1. **El repositorio está estructurado como monolito modular.** Mantener esa opción; no dividir en microservicios en esta fase.
2. **El núcleo actual está centrado en datasheets FV y ecuaciones.** Reorientar la evolución hacia catálogo, requisitos, compatibilidad, economía y recomendación.
3. **Producto comercial no es lo mismo que componente físico de proyecto.** Separar ProductModel/ProductVariant de ComponentInstance.
4. **Dato técnico no es oferta comercial.** Separar documentación OEM de precio, stock, moneda y vendedor.
5. **La recomendación necesita dos puertas:** factibilidad técnica obligatoria y comparación económica multiobjetivo posterior.
6. **Pronóstico FV es un adaptador de inferencia especializado.** No mezclar el pronosticador con los parsers de datasheets ni con el validador de límites eléctricos.
7. **El catálogo de ecuaciones es auxiliar.** No debe ocupar la navegación principal ni dar la impresión de que un catálogo matemático equivale a un motor de selección.
8. **La interfaz actual es un workspace documental.** Debe evolucionar a workspace de proyectos y selección, manteniendo la carga de documentación como una parte del flujo.

## 5. Plan de implementación derivado de la auditoría

| Orden | Trabajo | Entregable verificable | Bloqueos |
|---:|---|---|---|
| 0 | Congelar modelo de producto, IDs, MPN, atributos, puertos, fuentes y precios | Esquemas y contratos versionados | Ninguno |
| 1 | Modelo universal y persistencia | Tablas/migraciones, repositorios, pruebas | Decidir alojamiento/DB |
| 2 | Catálogo documental y comercial | Importación OEM, ofertas y precios fechados | Fuentes comerciales permitidas |
| 3 | Ingesta/revisión por familia | Parser PV más primera familia no-PV; OCR; revisión humana | Datasheets de muestra |
| 4 | Motor de requisitos y compatibilidad | Reglas tipadas con PASS/FAIL/UNKNOWN y diagnóstico | Datos OEM |
| 5 | Economía y recomendación multiobjetivo | CAPEX/OPEX/TCO, Pareto, sensibilidad | Política económica por proyecto |
| 6 | Integración de pronóstico FV | Adaptador funcional y tests contractuales | Código/artefactos del modelo |
| 7 | UI/API de selección | Crear proyecto, comparar, recomendar y exportar BOM | Fases 0–6 |
| 8 | Validación completa | Casos comerciales reproducibles y CI | Fuentes verificadas |

No construir una capa de simulación dinámica universal, SCADA, telemetría, digital twin en tiempo real o CAD como prerequisito de esta secuencia.

## 6. Datos requeridos al propietario

1. Repositorio/paquete o ruta de los artefactos del modelo FV, con comando reproducible de inferencia.
2. Uno o más proyectos de selección representativos para definir el primer flujo completo; NG-DEMO-165 puede ser un caso, no el único.
3. Datasheets OEM y fichas comerciales peruanas de ejemplo de al menos PV, MPPT, inversor y BESS.
4. Fuentes preferidas de distribuidores/retailers peruanos, si ya existen; de lo contrario, implementar primero el adaptador genérico y carga manual.
5. Parámetros económicos por proyecto: horizonte, tasa de descuento y prioridades. No imponer un único valor global.
6. Preferencia de despliegue y almacenamiento, si el producto se utilizará fuera del entorno local.

## 7. Restricciones de cambio y criterios de control

- Mantener \`main\` intacta durante la preparación de la especificación.
- Implementar en ramas de trabajo y revisar mediante Pull Request.
- No borrar ni renombrar módulos históricos antes de comprobar referencias y tests.
- No añadir bibliotecas o servicios solo por anticipación; cada dependencia debe tener una función concreta.
- No introducir datos de precios, existencias, tipos de cambio, impuestos ni prestaciones sin fuente y fecha.
- No usar valores estimados/inferidos para cumplir restricciones técnicas críticas.
- No afirmar que una recomendación es óptima si el solver no ha resuelto el problema matemático definido.
- No afirmar que el pronosticador está integrado hasta ejecutar inferencia con el artefacto real y pasar tests contractuales.

## 8. Estado de esta auditoría

Esta auditoría es de código remoto visible en el commit indicado. No incluye ejecución local en el entorno del propietario, inspección de archivos locales no publicados, ni validación de equipos físicos. El CI verde solo respalda la suite que ya existe.

**Conclusión:** conservar la base modular y el parser PV existente. La siguiente implementación debe empezar por el modelo de producto/catálogo y procedencia, continuar con requisitos/compatibilidad, y después construir la economía multiobjetivo y la recomendación. Integrar el pronosticador FV por adaptador tan pronto se reciban sus artefactos.