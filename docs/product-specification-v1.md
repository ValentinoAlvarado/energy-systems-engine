# Energy Systems Engine — Especificación de producto y requisitos v1.0

**Estado:** línea base funcional para implementación  
**Fecha:** 2026-12-03  
**Mercado inicial:** Perú  
**Alcance:** selección técnica y económica de equipos y componentes para sistemas energéticos  
**Repositorio:** \`ValentinoAlvarado/energy-systems-engine\`  
**Decisiones del propietario:** alcance energético; mercado Perú; evaluación multiobjetivo; catálogo documental + comercial online + carga manual; integración del modelo propio de pronóstico FV desde la primera versión.

---

## 1. Propósito del producto

Energy Systems Engine (ESE) es un software de ingeniería aplicada para **identificar, evaluar, comparar y recomendar equipos y componentes de sistemas energéticos** a partir de sus datasheets, manuales OEM, catálogos comerciales y datos introducidos manualmente.

El usuario define una necesidad técnica y económica, incorpora equipos existentes y/o candidatos, y recibe una comparación explicable de alternativas comercialmente identificables. El sistema debe:

1. Extraer atributos de fuentes documentales y comerciales.
2. Normalizar unidades, variantes, condiciones de ensayo y nomenclatura.
3. comprobar requisitos y compatibilidad mediante reglas deterministas.
4. Descartar alternativas que incumplan restricciones obligatorias.
5. Comparar las alternativas factibles mediante criterios técnicos y económicos.
6. Presentar recomendaciones con trade-offs, incertidumbres, precios fechados y evidencia por atributo.
7. En el caso fotovoltaico, incorporar el modelo de pronóstico probabilístico del propietario para evaluar producción esperada y sus consecuencias económicas.

**Resultado principal:** una selección de productos y componentes técnicamente admisibles y económicamente comparados, con evidencia verificable. El producto no es una monografía, un repositorio de papers, un SCADA, una suite de simulación académica ni una herramienta CAD/PCB.

## 2. Alcance funcional

### 2.1 Incluido en el producto

- Sistemas energéticos residenciales, comerciales y de microredes, aislados, conectados a red e híbridos.
- Selección de equipos nuevos, evaluación de activos existentes y comparación entre fabricantes.
- Análisis de datasheets, manuales, fichas de producto, catálogos de distribuidores y registros manuales.
- Catálogo de productos con fabricante, modelo exacto/MPN, variante, atributos, interfaces, evidencia, precios y disponibilidad.
- Requisitos definidos por el usuario: obligatorios, límites, preferencias y criterios económicos.
- Verificación técnica de compatibilidad de componentes y configuraciones de sistema.
- Comparación multiobjetivo técnico-económica.
- Estimación de CAPEX, OPEX y TCO cuando los datos disponibles lo permitan.
- Lista de materiales (BOM), comparativas y reportes de decisión.
- Integración de inferencia del modelo propio de pronóstico FV desde la primera versión.

### 2.2 Familias de componentes contempladas

El modelo de catálogo será extensible y no estará ligado a un fabricante. Las familias objetivo son:

1. Generación fotovoltaica: módulos, strings y accesorios relevantes.
2. Generación eólica: aerogeneradores, generadores y controladores.
3. Generación hidráulica: turbinas, generadores y reguladores.
4. Generación térmica: grupos electrógenos, motores primarios y equipos de conversión.
5. Conversión: MPPT, DC/DC, inversores, inversores híbridos, cargadores y convertidores.
6. Almacenamiento: baterías, bancos BESS, BMS y accesorios.
7. Distribución y conexión: cables, conectores, barras, tableros y elementos de interconexión.
8. Protección: fusibles, interruptores, seccionadores, SPD, RCD y protecciones específicas.
9. Medición e instrumentación: medidores, sensores, analizadores y gateways cuando sean relevantes para seleccionar el sistema.
10. Control y actuación: controladores, relés, contactores y actuadores.
11. Cargas y equipos consumidores: motores, bombas y cargas con características relevantes para el dimensionamiento.

La presencia de una familia en el catálogo objetivo no implica que su parser ni sus reglas estén implementados. Las familias se incorporarán por paquetes verificables. La primera línea de validación incluirá PV, MPPT, inversores, BESS/BMS, protecciones, medición, cableado y cargas, sin impedir la extensión posterior a eólica, hidráulica y generación térmica.

### 2.3 Fuera del alcance del producto base

- Redacción o gestión de monografías, papers y bibliografías.
- Entrenamiento de modelos LLM o del pronosticador FV como función obligatoria de ESE.
- Diseño y ruteo de PCB, generación de esquemáticos CAD/ECAD o diseño mecánico.
- SCADA de producción, telecontrol de equipos o despacho físico de una microred.
- Co-simulación HIL/PHIL, ejecución hard real-time, Node-RED y Linux PREEMPT_RT.
- Certificación automática de instalaciones o sustitución de la firma de un ingeniero responsable.
- Afirmar compatibilidad, seguridad, precio, disponibilidad o vida útil sin datos suficientes.

Estas áreas podrán tener integraciones futuras, pero no deben retrasar el núcleo de selección.

## 3. Usuarios y flujo principal

### 3.1 Perfiles

- **Diseñador/integrador:** define requisitos, inventario y condiciones de instalación; compara soluciones.
- **Comprador técnico:** prioriza costo, disponibilidad local, garantía, plazo y riesgo de suministro.
- **Revisor de ingeniería:** inspecciona datos, cálculos, incumplimientos, incertidumbre y fuentes.
- **Administrador de catálogo:** mantiene fuentes, proveedores, productos, precios y duplicados.

### 3.2 Flujo de trabajo

1. Crear proyecto y definir ubicación/condiciones de instalación en Perú.
2. Definir arquitectura o necesidad energética y requisitos funcionales, eléctricos, térmicos, ambientales y económicos.
3. Registrar equipos existentes que deban conservarse o reutilizarse.
4. Cargar uno o varios datasheets/manuales y/o consultar fuentes comerciales admitidas.
5. Identificar fabricante, MPN, modelo exacto, revisión y variantes. Resolver explícitamente documentos multi-modelo.
6. Extraer candidatos de atributos con evidencia. El usuario revisa y confirma/corrige los candidatos.
7. Normalizar unidades y asociar cada valor con su condición de referencia y estado de verificación.
8. Ejecutar reglas de compatibilidad y requisitos obligatorios.
9. Consultar/registrar precios y disponibilidad aplicables al mercado peruano.
10. Evaluar alternativas factibles con análisis multiobjetivo.
11. Mostrar recomendación, alternativas no dominadas, razones, restricciones, costos, incertidumbre y datos faltantes.
12. Exportar BOM y reporte de decisión.

## 4. Catálogo universal y modelo de datos

El catálogo diferencia **producto comercial**, **variante/MPN**, **componente incorporado a un proyecto**, **documento fuente**, **atributo**, **puerto/interfaz**, **oferta comercial** y **observación de precio**.

### 4.1 Entidades mínimas

- \`Manufacturer\`: fabricante e identificadores.
- \`ProductFamily\`: familia/categoría normalizada.
- \`ProductModel\`: producto comercial identificado.
- \`ProductVariant\`: SKU/MPN y variante exacta.
- \`ComponentInstance\`: unidad/equipo asignado a un proyecto, nuevo o existente.
- \`AttributeDefinition\`: nombre canónico, dimensión física, unidad SI, tipo, categoría y política de requisito.
- \`AttributeValue\`: valor, unidad original, valor normalizado, condición, tolerancia/incertidumbre y estado.
- \`Port\` / \`Interface\`: puerto tipado, dirección, límites e interoperabilidad.
- \`SourceDocument\`: archivo/URL, emisor, revisión, fecha, hash SHA-256, fecha de captura y licencia/condiciones de uso.
- \`EvidenceRecord\`: página, sección, tabla, fila/columna, texto/recorte de evidencia, método de extracción y referencia exacta.
- \`CommercialOffer\`: vendedor, producto/MPN, cantidad, precio, moneda, impuestos, flete, vigencia y disponibilidad.
- \`PriceObservation\`: precio observado, fuente, fecha/hora, región, moneda, cantidad y estado de vigencia.
- \`Project\`, \`Requirement\`, \`Topology\`, \`SelectionRun\`, \`Recommendation\` y \`BOMLine\`.
- \`ForecastModel\` y \`ForecastRun\` para la integración FV.

Los campos dinámicos por categoría pueden almacenarse en JSONB, pero los identificadores, atributos usados en restricciones, estados, unidades, precios, procedencia y relaciones críticas deben ser consultables y validables. No depender exclusivamente de un blob JSON sin esquema.

### 4.2 Procedencia y estados

La procedencia es por atributo, no solo por componente. Todo valor debe mantener, cuando aplique:

- Fuente: documento o URL exacta.
- Fabricante/editor, nombre, MPN/variante y revisión.
- Página, sección, tabla, fila, columna y evidencia.
- Hash del archivo o identificador/URL capturada.
- Fecha de publicación/revisión y fecha de consulta.
- Método y versión del parser; revisión humana.
- Unidad original, conversión SI, condición (STC, NOCT, temperatura, frecuencia, régimen, etc.).
- Incertidumbre/tolerancia y estado de verificación.

Estados mínimos: \`OEM_DECLARED\`, \`EXTRACTED_UNVERIFIED\`, \`VERIFIED_FROM_SOURCE\`, \`MEASURED\`, \`CALCULATED\`, \`ESTIMATED\`, \`INFERRED\`, \`CONFLICT\`, \`UNKNOWN\`. Un valor inferido no satisface por defecto un requisito crítico. Desconocido no equivale a cero.

## 5. Inteligencia documental y catálogo comercial

### 5.1 Ingesta documental

La ingesta admitirá varios documentos por operación. Los formatos iniciales existentes (PDF, DOCX, XLSX, CSV y TXT) se conservan; OCR para PDF escaneado e imágenes se implementará como capacidad explícita, no como un mensaje de “OCR pendiente” indefinido.

El pipeline será por etapas: ingestión segura → hash/deduplicación → extracción de texto/tablas/OCR → clasificación documental → identificación de producto/variante → extracción de atributos → normalización → validación de esquema → revisión humana → publicación en catálogo.

Los parsers serán específicos por familia. La IA podrá localizar y proponer atributos estructurados, pero no podrá inventar valores, convertir unidades sin reglas verificables, decidir compatibilidad ni aprobar una recomendación. La extracción conservará texto de evidencia y referencias de origen.

### 5.2 Fuentes comerciales y Perú

El catálogo combinará:
- Datasheets/manuales oficiales de fabricantes.
- Catálogos, páginas y ofertas de distribuidores/retailers.
- Importación de CSV/Excel y registro manual.
- Fuentes/API comerciales autorizadas cuando estén disponibles.

No se asumirá que una página de fabricante publica precio o stock. No se hará scraping que vulnere términos o controles de acceso. Cada conector debe registrar la fuente y el método de adquisición.

Para el mercado peruano:
- Moneda de presentación por defecto: PEN; conservar la moneda original.
- Comparaciones USD/PEN deben guardar tasa de cambio, fuente, fecha y hora.
- Registrar vendedor, región/ciudad de entrega, cantidad, stock/lead time, vigencia, impuestos, flete, importación y garantía por separado cuando se conozcan.
- No asumir que precio publicado incluye IGV, envío o gastos de importación.
- No codificar tasas tributarias, aranceles ni tipos de cambio permanentes; deben provenir de una fuente fechada o de una configuración visible del usuario.
- Distinguir precio de lista, precio observado, cotización formal y estimación.
- Mostrar antigüedad del precio y advertir cuando la cotización esté vencida o no sea verificable.

Cada oferta debe vincularse al MPN exacto; productos parecidos o de otra variante no se fusionan automáticamente.

## 6. Motor técnico determinista

### 6.1 Requisitos

Cada requisito se define como:
- Obligatorio o preferido.
- Atributo/puerto objetivo y operador (mínimo, máximo, intervalo, igualdad, enumeración o relación).
- Valor/unidad y condición de operación.
- Margen/derating aplicable y fuente de la regla.
- Criticidad y política para valores desconocidos.

### 6.2 Compatibilidad

La evaluación distingue:
- Compatibilidad eléctrica DC y AC.
- Compatibilidad de generación/conversión y límites de entrada/salida.
- Compatibilidad batería/BMS/cargador/inversor.
- Compatibilidad térmica y ambiental.
- Compatibilidad de conectores, interfaces y protocolos cuando sean requisitos del proyecto.
- Compatibilidad de protecciones, cableado y topología.
- Cumplimiento de requisitos y cobertura de la arquitectura.

Estados por regla: \`PASS\`, \`FAIL\`, \`UNKNOWN\`, \`NOT_APPLICABLE\`. El dictamen de una topología no se calcula con una sola comparación genérica de Vmax/Imax: usa tipo y dirección de puerto, rangos, límites absolutos y operativos, polaridad, fases, corriente, potencia, condiciones térmicas y reglas específicas. \`UNKNOWN\` impide declarar una compatibilidad demostrada cuando el dato sea crítico.

Cada resultado incluye \`rule_id\`, componentes/puertos, valores de entrada, ecuación/operador, resultado, margen, unidades, evidencia de límites y explicación. Las restricciones de seguridad y límites OEM no son compensables mediante un mejor precio o una puntuación ponderada.

### 6.3 Modelos físicos

Las ecuaciones del catálogo actual se mantendrán solo si tienen:
- Definición de variables y unidades.
- Hipótesis y dominio de validez.
- Parámetros y procedencia.
- Función ejecutable probada, o estado explícito de “catalogada/no implementada”.
- Pruebas de dimensiones, límites, casos extremos y ejemplos de referencia.

Los modelos físicos sirven para derivar parámetros y verificar requisitos cuando el cálculo sea necesario. ESE no necesita implementar un simulador dinámico universal como condición para recomendar productos. Los seis dominios actuales no deben forzarse como clasificación universal de todas las tecnologías.

## 7. Evaluación económica multiobjetivo

### 7.1 Restricciones duras primero

El sistema filtra primero las alternativas que incumplen requisitos técnicos obligatorios, normas aplicables o condiciones de seguridad. No se permite que una puntuación económica compense un incumplimiento.

### 7.2 Objetivos comparables

Sobre alternativas técnicamente factibles se pueden comparar, según disponibilidad de datos:

- Precio de adquisición instalado (CAPEX).
- OPEX y mantenimiento.
- Coste de reposición y consumibles.
- Pérdidas energéticas y energía útil.
- Vida útil, degradación y garantía.
- Disponibilidad comercial, plazo de entrega y soporte local.
- Riesgo de incertidumbre de datos/precio.
- TCO/valor presente neto sobre un horizonte configurable.

Los objetivos se presentan como métricas separadas y, cuando proceda, mediante frontera de Pareto. Una puntuación ponderada opcional requiere pesos visibles y editables por el usuario. El sistema debe explicar cómo cambian los resultados al variar los pesos. No existe un único “mejor” producto universal.

### 7.3 TCO y supuestos

El horizonte, tasa de descuento, inflación, escalamiento de energía, vida útil, calendario de reposiciones, mantenimiento y moneda son parámetros configurables. No fijar automáticamente diez años ni 5 % como verdades universales. Cada resultado separa dato observado, estimación y supuesto del usuario. Cuando la información sea insuficiente, devolver un TCO parcial o “no calculable”, nunca precisión ficticia.

### 7.4 Resultado de recomendación

Para cada candidato:
- Factibilidad técnica y lista de reglas.
- Costo inicial y desglose.
- OPEX/reemplazos/TCO con horizonte y supuestos.
- Prestaciones relevantes y limitaciones.
- Garantía, disponibilidad y fuente comercial fechada.
- Calidad/completitud de datos.
- Trade-offs y posición en Pareto.
- Motivos de descarte o incertidumbres.

## 8. Integración del modelo propio de pronóstico fotovoltaico

La inferencia del modelo FV del propietario forma parte de la primera versión, pero es un adaptador especializado y desacoplado. ESE no entrenará automáticamente otro modelo ni sustituirá el modelo existente.

Contexto de investigación conocido para la integración: AutoGluon-TimeSeries 1.5.0; 11 plantas del SEIN; covariables ERA5-Land; evaluación walk-forward de 52 ventanas semanales; pronóstico day-ahead de 24 horas; cuantiles q0.1, q0.5 y q0.9 (72 valores por serie de 24 horas).

### 8.1 Contrato de integración

El adaptador deberá recibir las entradas requeridas por el artefacto real del propietario y devolver un resultado versionado. El contrato debe incluir:
- \`model_id\`, versión, hash de artefactos y framework.
- Planta/sitio y periodo objetivo.
- \`forecast_issue_time\`, zona horaria, frecuencia y horizonte.
- Identificadores de serie y variables/unidades.
- Cuantiles q0.1, q0.5, q0.9 por timestamp.
- Procedencia y disponibilidad temporal de covariables.
- Calidad, advertencias, errores y caducidad.
- Métricas del backtest asociadas a esa versión, sin extrapolar resultados.

La interfaz separará datos \`PREDICTED\`, \`MEASURED\` y \`SIMULATED\`. Las covariables usadas en backtesting/inferencia deben estar disponibles al momento de emisión; queda prohibida la fuga de información temporal. Los cuantiles marginales no se tratarán como trayectorias conjuntas sin un método explícito.

### 8.2 Uso en selección económica

El pronóstico podrá alimentar estimaciones de generación/energía y escenarios de operación para proyectos FV, comparar alternativas de módulos o arquitecturas cuando exista una relación válida entre el modelo y el sitio, y evaluar sensibilidad económica. No reemplaza el modelo físico del módulo, las garantías OEM ni las verificaciones eléctricas. No se extrapola automáticamente a sitios sin soporte de datos.

### 8.3 Bloqueo de integración

El código del modelo, artefactos, configuración de inferencia y contrato de entrada/salida no están presentes en el repositorio auditado. La interfaz del adaptador puede definirse ahora, pero la integración ejecutable y su aceptación quedan condicionadas a recibir el repositorio/paquete real y sus instrucciones reproducibles.

## 9. Arquitectura de software objetivo

Mantener inicialmente un **monolito modular** Python: el repositorio ya separa \`apps/\` y \`packages/energy_engine/\`, y no existe una necesidad demostrada para desplegar microservicios separados. Streamlit puede seguir como primera UI y FastAPI como interfaz de servicios. Ambos deben consumir los mismos casos de uso del núcleo.

Paquetes lógicos:
- \`document_intelligence\`: ingestión, OCR, parsers, revisión y evidencia.
- \`catalog\`: fabricantes, productos, variantes, atributos y puertos.
- \`sources\`: fabricantes, proveedores, cotizaciones, precios y tipos de cambio.
- \`requirements\`: especificaciones de proyecto y activos existentes.
- \`validation\`: unidades, procedencia, reglas y compatibilidad.
- \`engineering\`: cálculos/modelos necesarios para validar atributos y sistemas.
- \`economics\`: CAPEX, OPEX, reposiciones, TCO e incertidumbre.
- \`recommendation\`: filtrado, Pareto, pesos y explicabilidad.
- \`forecasting\`: adaptador de inferencia FV y contrato de resultados.
- \`projects\`: proyectos, topologías, ejecuciones, BOM y reportes.
- \`persistence\`: repositorios y migraciones.
- \`api\` y \`web\`: adaptadores de presentación, sin lógica de ingeniería duplicada.

PostgreSQL es el destino de persistencia multi-proyecto; el diseño debe incluir migraciones, repositorios, transacciones y política de archivos. NetworkX puede apoyar análisis de topología en memoria; Neo4j no es requisito de la primera versión. No introducir contenedores/servicios adicionales sin necesidad medida.

## 10. Interfaz y entregables

Pantallas principales:
1. Proyectos y requisitos.
2. Catálogo/búsqueda de productos.
3. Incorporación documental y revisión de extracción.
4. Inventario de equipos existentes.
5. Evaluación de compatibilidad.
6. Comparación económica/multiobjetivo.
7. Pronóstico FV y escenarios (cuando aplique).
8. Recomendación, BOM y reporte de decisión.

Entregables exportables: BOM con MPN y cantidades; tabla comparativa; reglas PASS/FAIL/UNKNOWN; desglose de costos; supuestos; precio/fuente/fecha; referencias por atributo; informe PDF/Excel/CSV. La exportación no convierte una propuesta en diseño aprobado.

## 11. Seguridad, calidad y no-funcionales

- Validar extensión, MIME, tamaño, contenido, nombres y archivos malformados; almacenar fuera del árbol público.
- No ejecutar macros, scripts ni contenido activo de documentos.
- Controlar secretos y credenciales de APIs; nunca guardar tokens en el repositorio.
- Respetar términos/licencias de fuentes comerciales y documentales.
- Separar datos por proyecto/usuario cuando exista modo multiusuario.
- Mantener hashes, historial de cambios y auditoría de recomendaciones.
- Reproducir cálculos usando versiones de reglas, catálogos, precios y modelos.
- Evitar dependencia obligatoria de un proveedor LLM; usar adaptadores.
- Registrar errores de extracción y permitir revisión humana.
- Añadir pruebas unitarias, integración y casos de regresión con valores OEM verificados.

## 12. Criterios de aceptación de la primera versión completa

ESE no se declarará completo hasta que pueda demostrar, en un caso de proyecto reproducible:

1. Ingerir más de un datasheet de distintas familias y fabricantes.
2. Identificar inequívocamente MPN/modelo/variante o bloquear la publicación si hay ambigüedad.
3. Extraer atributos con unidad, condición, evidencia y procedencia.
4. Permitir corrección humana sin perder el dato original ni su historial.
5. Incorporar al catálogo una fuente OEM y una oferta comercial con fecha, moneda y vendedor.
6. Definir requisitos obligatorios y preferencias.
7. Ejecutar reglas deterministas que expliquen PASS, FAIL y UNKNOWN.
8. Descartar candidatos que incumplan requisitos críticos.
9. Comparar alternativas factibles con más de un objetivo, presentar Pareto y explicar pesos.
10. Calcular costos con supuestos y datos identificables, o marcar el resultado como incompleto.
11. Invocar el adaptador del pronosticador FV real y conservar versión/issue time/cuántiles.
12. Generar BOM e informe reproducibles.
13. Ejecutar suite CI en Windows y Linux.
14. Mantener pruebas de que un dato faltante o inferido no se transforma silenciosamente en evidencia OEM.

## 13. Decisiones pendientes que no bloquean el diseño

- Repositorio/paquete, artefactos y comando de inferencia del modelo FV.
- Proveedor LLM/OCR, despliegue y política de privacidad.
- Fuentes comerciales peruanas concretas y sus mecanismos permitidos de consulta.
- Esquema final de usuarios/roles y alojamiento.
- Categorías exactas incluidas en el primer piloto de producción.
- Pesos iniciales multiobjetivo: deben definirse por proyecto, no fijarse globalmente.
- Parámetros económicos por defecto (horizonte, tasa, energía, inflación): configurables, con fuente o decisión del usuario.
- Requisitos normativos por tecnología y escenario en Perú: deben mantenerse como reglas versionadas y verificadas, no como un listado genérico.

## 14. Orden de implementación

1. Convertir el catálogo actual en modelo de productos/variantes con atributos y procedencia por parámetro.
2. Completar ingestión documental, hash, OCR y revisión humana.
3. Implementar parsers por familia en orden priorizado.
4. Añadir fuentes comerciales/gestión de precios para Perú.
5. Implementar requisitos y reglas de compatibilidad explicables.
6. Implementar evaluación económica y recomendación multiobjetivo.
7. Crear persistencia de proyectos, productos, ofertas, precios y ejecuciones.
8. Integrar el pronosticador FV real a través de su adaptador.
9. Completar UI/API de comparación, recomendación y BOM.
10. Validar el flujo completo con casos comerciales verificados y CI.

**Principio rector:** primero factibilidad técnica y evidencia; después comparación económica transparente; finalmente recomendación. Nunca al revés.