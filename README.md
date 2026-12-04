# Solar Energy Systems Engine

Aplicación de ingeniería para diseñar, dimensionar, seleccionar, verificar y auditar sistemas fotovoltaicos e infraestructura eléctrica asociada. Se excluyen las tecnologías eólicas, hidráulicas y de generación térmica. NG-DEMO-165 es un caso de validación, no un límite de potencia, tensión o arquitectura del producto.

## Clasificación de variables

Cada variable posee una clase primaria:

- **A — Diseño/usuario:** Nₛ, Nₚ, topología, longitud de ruta, sección final seleccionada, temperatura de diseño, perfil de carga, DoD elegida y supuestos explícitos.
- **B — OEM/datasheet:** Voc, Isc, Vmp, Imp, Pmax, coeficientes térmicos, NOCT/NMOT, límites MPPT, ratings de batería/BMS e inversor, curvas y propiedades de cables/protecciones.
- **C — Sitio/escenario:** temperatura ambiente y de célula del escenario, irradiancia, método de instalación, agrupamiento y condiciones ambientales.
- **D — Medición:** datos de campo con instrumento, incertidumbre, resolución y timestamp.
- **E — Calculada:** salidas de ecuaciones y modelos versionados.
- **F — Normativa/tabla:** factores y límites con jurisdicción, norma, edición, cláusula/tabla, documento y página.

Nₛ y Nₚ son decisiones del usuario y nunca se extraen de la ficha del módulo. Una sección comercial detectada en un datasheet es una alternativa candidata, no la sección seleccionada. Los límites OEM que acotan una decisión (por ejemplo, DoD) se conservan como evidencia secundaria.

## Regla de trazabilidad

Todo parámetro OEM debe conservar fabricante, MPN/variante, condición de ensayo, unidad original y normalizada, documento, revisión, página/tabla, fragmento de evidencia y estado de verificación. Todo factor normativo debe conservar además jurisdicción y edición exacta. Un candidato no verificado no puede cerrar un cálculo crítico.

## Inicio local (Windows / PyCharm)

    py -3.13 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    pip install -e ".[dev]"
    streamlit run apps/web/app.py

## Flujo principal

1. Proyecto solar: objetivo, jurisdicción y topología (aislado, conectado a red o híbrido).
2. Configuración FV: Nₛ, Nₚ, temperaturas de diseño, irradiancia, factor de pérdidas y opciones de conductor.
3. Catálogo solar: módulos, MPPT, inversores, baterías/BMS, cables, protecciones, barras, cargas e instrumentos.
4. Documentación: extraer candidatos pertinentes a ecuaciones; identificar MPN y revisar evidencia.
5. Arquitectura y compatibilidad eléctrica: conexiones entre puertos y puntos de diseño.
6. Requisitos, auditoría y BOM: estados PASS/FAIL/HOLD y exportación JSON/CSV.

## Ecuaciones

EQ-PV-001 a EQ-PV-007 se ejecutan de forma determinista. EQ-PV-006 calcula potencia del arreglo incluyendo Nₛ×Nₚ. EQ-PV-007 evalúa Vmp caliente con βVmp específico. EQ-PV-008 aplica un factor normativo proporcionado con procedencia verificada; sin esa fuente permanece HOLD.

EQ-CABLE-003 (ampacidad corregida) y EQ-CABLE-004 (soportabilidad térmica de cortocircuito) están catalogadas, pero todavía no se habilitan como dimensionamiento PASS porque requieren tablas, factores, condiciones y curvas verificadas.

## Estados

- **PASS:** cálculo/regla ejecutado con entradas verificadas y dentro de límites.
- **FAIL:** incumplimiento demostrado con evidencia suficiente.
- **HOLD:** falta dato, variante, condición, fuente normativa o implementación especializada.

PASS de una ecuación aislada no certifica instalación, seguridad ni coordinación integral.

## Brechas conocidas

- Cerrar ampacidad, derating, caída AC trifásica, cortocircuito, capacidad de interrupción y coordinación de protecciones con tablas exactas.
- Implementar modelos completos de banco BESS, MPPT, inversor continuo/pico y compatibilidad temporal BMS.
- Implementar optimizador solar con solver, restricciones eléctricas verificadas y función TCO reproducible.
- Incorporar persistencia compartida y multiusuario.
- Completar extracción semántica OEM general y OCR.

## Archivos de referencia

- \`data/catalogs/solar_variable_catalog.json\`: taxonomía A–F y reglas de resolución.
- \`data/catalogs/solar_standards_catalog.json\`: normas citadas y afirmaciones bloqueadas por falta de fuente.
- \`docs/notebooklm_specification_audit.md\`: auditoría técnica de la respuesta NotebookLM.
- \`docs/formula-library.md\`: biblioteca de ecuaciones y límites.

## Despliegue

Punto de entrada Streamlit: \`apps/web/app.py\`. El workspace actual usa estado de sesión y exportación/importación JSON; no es persistencia multiusuario.
