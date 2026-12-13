# Solar Energy Systems Engine

Aplicación de ingeniería para diseñar, dimensionar, seleccionar, verificar y auditar sistemas fotovoltaicos e infraestructura eléctrica asociada. Se excluyen las tecnologías eólicas, hidráulicas y de generación térmica. NG-DEMO-165 es un caso de validación, no un límite de potencia, tensión o arquitectura del producto.

## Clasificación de variables

Cada variable posee una clase primaria:

- **A — Diseño/usuario:** Nₛ, Nₚ, topología, longitud de ruta, sección final seleccionada, condiciones de diseño, perfil de carga, DoD elegida y supuestos explícitos.
- **B — OEM/datasheet:** Voc, Isc, Vmp, Imp, Pmax, coeficientes térmicos, NOCT/NMOT, límites MPPT, ratings de batería/BMS e inversor, curvas y propiedades de cables/protecciones.
- **C — Sitio/escenario:** temperatura ambiente y de célula del escenario, irradiancia, método de instalación, agrupamiento y condiciones ambientales.
- **D — Medición:** lecturas con instrumento, incertidumbre, resolución y timestamp.
- **E — Calculada:** salidas reproducibles de ecuaciones y modelos versionados.
- **F — Normativa/tabla:** factores y límites con jurisdicción, norma, edición, cláusula/tabla, documento y página.

Nₛ y Nₚ son decisiones del usuario y nunca se extraen de la ficha de un módulo. Una sección comercial detectada en un datasheet es una alternativa candidata, no la sección seleccionada. Los límites OEM que acotan una decisión (por ejemplo, DoD) se conservan como evidencia secundaria.

## Regla de trazabilidad

Todo parámetro OEM conserva fabricante, MPN/variante, condición de ensayo, unidad original y normalizada, documento, revisión, página/tabla, fragmento de evidencia y estado de verificación. Todo factor normativo conserva jurisdicción y edición exacta. Un candidato no verificado no puede cerrar un cálculo crítico.

## Inicio local (Windows / PyCharm)

    py -3.13 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    pip install -e ".[dev]"
    streamlit run apps/web/app.py

## Flujo principal

1. Proyecto solar: objetivo, jurisdicción y topología (aislado, conectado a red o híbrido).
2. Configuración FV: Nₛ, Nₚ, temperaturas de diseño, irradiancia y presupuesto explícito de pérdidas.
3. Almacenamiento y conversión: seleccionar batería/BMS, MPPT e inversor; definir serie/paralelo, DoD, SOH medido, carga y tensión objetivo. El flujo consume la potencia FV calculada por EQ-PV-006.
4. Conductores: calcular variación de tensión y pérdidas para DC, AC monofásica o AC trifásica equilibrada a partir de material, geometría y escenario explícitos.
5. Catálogo solar: módulos, MPPT, inversores, baterías/BMS, cables, protecciones, barras, cargas e instrumentos.
6. Documentación: extraer candidatos pertinentes a ecuaciones; identificar MPN y revisar evidencia.
7. Arquitectura y compatibilidad eléctrica: conexiones entre puertos y puntos de diseño.
8. Requisitos, auditoría y BOM: estados PASS/FAIL/HOLD y exportación JSON/CSV.

## Ecuaciones implementadas

- **Fotovoltaica:** EQ-PV-001 a EQ-PV-007. Incluyen Vmp×Imp separado de Pmax OEM, corrección fría de Voc, Isc caliente, potencia de arreglo Nₛ×Nₚ y chequeo caliente de Vmp con βVmp específico.
- **Corriente normativa FV:** EQ-PV-008 calcula con el factor proporcionado, pero el resolver exige una fuente normativa verificada; sin ella permanece HOLD.
- **Baterías:** EQ-BAT-001 a EQ-BAT-004 para energía nominal por unidad, energía utilizable, banco serie/paralelo y autonomía aproximada con carga AC constante.
- **MPPT e inversor:** EQ-MPPT-001/002 para corriente de carga y límites MPPT/BMS; EQ-INV-001/002/003 para corrientes DC continua/pico y coordinación de corriente/duración surge con BMS.

## Ecuaciones de conductores catalogadas

EQ-CABLE-001 calcula caída resistiva DC de ida-retorno con corrección térmica y paralelismo. EQ-CABLE-005 calcula variación AC monofásica con reactancia efectiva de lazo. EQ-CABLE-006 calcula variación AC trifásica equilibrada con reactancia efectiva por fase. La vista **Conductores · caída de tensión** ejecuta estos modelos con variables explícitas. EQ-CABLE-003/004 siguen pendientes de tablas/factores y curvas verificadas; ampacidad, cortocircuito, sección normativa, protecciones y coordinación no están implementados como dimensionador integral.

## Estados

- **PASS:** cálculo/regla ejecutado con entradas verificadas y dentro de límites.
- **FAIL:** incumplimiento demostrado con evidencia suficiente.
- **HOLD:** falta dato, variante, condición, fuente normativa o implementación especializada.

PASS de una ecuación aislada no certifica instalación, seguridad ni coordinación integral.

## Brechas conocidas

- Integrar ampacidad/derating, cortocircuito, capacidad de interrupción y coordinación de protecciones con tablas y curvas verificadas; validar las propiedades OEM de cable y reactancia con casos reales.
- Incorporar límites absolutos, ventanas MPPT y condiciones específicas de carga/descarga en la vista integrada de selección.
- Implementar optimizador solar con solver, variables discretas reales, restricciones eléctricas verificadas y función TCO reproducible.
- Incorporar persistencia compartida y multiusuario.
- Completar extracción semántica OEM general y OCR.
- Completar la integración de restricciones globales de topología, ventanas de operación y perfiles temporales entre todos los subsistemas.

## Archivos de referencia

- `data/catalogs/solar_variable_catalog.json`: taxonomía A–F y reglas de resolución.
- `data/catalogs/solar_standards_catalog.json`: normas citadas y afirmaciones bloqueadas por falta de fuente.
- `data/catalogs/solar_rule_catalog.json`: reglas de coordinación y estado de implementación.
- `docs/notebooklm_specification_audit.md`: auditoría técnica de la respuesta NotebookLM.
- `docs/formula-library.md`: biblioteca de ecuaciones y límites.

## Despliegue

Punto de entrada Streamlit: `apps/web/app.py`. El workspace actual usa estado de sesión y exportación/importación JSON; no es persistencia multiusuario.


La vista **Almacenamiento y conversión** está integrada con EQ-PV-006 y con los modelos BESS/MPPT/inversor/BMS. Los setpoints del usuario se contrastan con límites OEM independientes y verificados; no se utilizan eficiencias, SOH, DoD ni límites de tensión predeterminados.


## Diseño inverso y búsqueda comercial

La vista **Diseño inverso solar** reúne selección de componentes ancla, objetivos, entradas A–F, propagación algebraica explícita y generación de requisitos para los equipos pendientes. Conserva la distinción entre datos OEM verificados, objetivos de diseño, mediciones, valores calculados e información normativa.

La página muestra la biblioteca completa de 29 ecuaciones de diseño y los 33 modelos físicos registrados en los seis dominios. La disponibilidad de una ecuación en el catálogo no implica que tenga un solver validado: los modelos sin implementación suficiente, con varias soluciones o con datos normativos incompletos permanecen en HOLD. Los despejes inversos implementados se enumeran por ecuación y sus resultados se registran como candidatos inferidos; nunca se transforman automáticamente en datos OEM.

### Búsqueda de proveedores

El módulo de sourcing usa adaptadores de catálogo con un esquema normalizado:

- **Mouser Search API v2:** búsqueda por palabra clave y datos de producto, MPN, fabricante, disponibilidad, datasheet y tramos de precio.
- **Nexar / Octopart Supply API:** búsqueda por palabra clave con resultados de componentes y ofertas de distribuidores, inventario, precios y plazo de fábrica.
- **Catálogos OEM y distribuidores especializados:** registro documental trazable cuando las familias industriales/energéticas no están indexadas por los agregadores de componentes electrónicos.

Configura las credenciales fuera del repositorio:

    MOUSER_API_KEY=...
    NEXAR_CLIENT_ID=...
    NEXAR_CLIENT_SECRET=...

También pueden configurarse en `.streamlit/secrets.toml` para un despliegue administrado. No guardar credenciales reales en Git. Consulta `docs/supplier-catalog-search.md` para el alcance, el flujo de búsqueda y los límites.

Un resultado de catálogo es un **candidato**, no una aprobación. La coincidencia por palabras clave no confirma tensión, corriente, capacidad de corte, aislamiento, condiciones térmicas ni compatibilidad con los puertos del sistema. La aprobación exige el MPN exacto, ficha técnica, variante, condición, unidad y evidencia revisable.
