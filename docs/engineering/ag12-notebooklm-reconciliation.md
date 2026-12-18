# AG12 — Reconciliación del informe NotebookLM con el repositorio ESE

**Fecha de auditoría:** 2026-12-18  
**Repositorio:** ValentinoAlvarado/energy-systems-engine  
**Rama inspeccionada:** feat/main  
**Commit inspeccionado:** 82e82487f04cb787f56f3d23c14b319b52795d64  
**Caso físico asociado:** NOMOYRA GRID TWIN / NG-DEMO-165

## 1. Dictamen

La respuesta recibida de NotebookLM no representa el estado vigente del repositorio inspeccionado. Sus afirmaciones de ausencia total de código Python/Streamlit y de pruebas ejecutadas quedan contradichas por el árbol y los registros de GitHub Actions de feat/main.

NotebookLM sigue siendo útil como auditoría del corpus documental que consultó, pero su fotografía de implementación debe tratarse como desactualizada o referida a otro snapshot. No debe utilizarse para declarar que ESE parte de cero.

## 2. Evidencia de implementación existente

El árbol feat/main contiene, entre otros:

- packages/energy_engine/domain/models/: componentes, atributos, puertos, procedencia, requisitos, experimentos y telemetría.
- packages/energy_engine/physics/: FV, almacenamiento, conversión, conductores, protección, economía, cargas y modelos térmicos.
- packages/energy_engine/compatibility/: compatibilidad eléctrica, universal, topológica y de comunicaciones.
- packages/energy_engine/selection/: filtrado, restricciones, selección FV, diseño inverso y validación de sistema.
- packages/energy_engine/datasheet_parser/: extracción y lectura de PDF/datasheets.
- packages/energy_engine/simulation/: escenarios, runner, métricas y calibración.
- apps/web/: aplicación Streamlit y vistas de ingeniería.
- apps/api/: API FastAPI.
- data/catalogs/, data/schemas/ y data/reference_cases/ng-demo-165/.
- tests/unit/, tests/integration/ y tests/engineering/.

pyproject.toml declara Pydantic v2, NumPy, SciPy, Pandas, Pint, PyMuPDF y dependencias de pruebas. El workflow .github/workflows/python-validation.yml compila apps y packages y ejecuta pytest.

### Evidencia CI

El último workflow observado antes de esta propuesta fue el run #549, commit 82e82487f04cb787f56f3d23c14b319b52795d64, concluido success el 2026-12-14. Incluyó Windows/Python 3.13, Ubuntu/Python 3.13 y Ubuntu/Python 3.14.

Esto demuestra que la suite configurada pasó en ese commit; no demuestra por sí solo validación física, cumplimiento normativo ni que cada capacidad descrita esté implementada.

## 3. Diferencias frente a NotebookLM

| Afirmación de NotebookLM | Evidencia actual del repositorio | Dictamen AG12 |
|---|---|---|
| No existe código Python/Streamlit | Hay paquete Python, vistas Streamlit y API | Contradicho |
| No existen pruebas | Hay suite en tres niveles y CI | Contradicho |
| No existen contratos de datos | Existen modelos Pydantic y JSON Schemas | Parcialmente contradicho |
| No existen manifests | Hay manifest de datasets y contratos de experimentos; no se encontró un manifest específico de ejecución del motor | Parcialmente cierto |
| No existe solver de optimización ejecutable | optimization/solver.py declara SolverNotImplementedError | Confirmado |
| No existe ICD AG12↔AG01–AG15 | No se identificó contrato formal transversal aprobado | Confirmado |
| Batería LiTech frente a Victron | Baseline de revisión B selecciona Victron BAT512110740 | NotebookLM está desactualizado respecto del baseline actual |
| Pasarela Raspberry Pi frente a ESP32 | Hay documentos de diseño divergentes y arquitectura electrónica embebida en el caso | Conflicto no resuelto por AG12 |
| No hay datasheet OEM del inversor | Hay manual oficial EPEVER IPower-Plus referenciado; no se debe llamar datasheet si la fuente es manual | Requiere precisión documental |
| No hay datasheet OEM del panel | La evidencia registrada incluye fuente de distribuidor; confirmación OEM exacta y coeficientes térmicos siguen pendientes | HOLD parcial |

## 4. Estado actual de NG-DEMO-165 en ESE

La autoridad documental del caso en feat/main es:

- docs/engineering/ng-demo-165-validation-status.md
- data/reference_cases/ng-demo-165/device_selection_baseline.json
- tests/unit/test_ng_demo_165_baseline_validation.py

La revisión B registra 18 activos aprobados para el alcance de banco controlado: 1 módulo FV 1S1P, batería LiFePO4 de 12.8 V/100 Ah, MPPT de 20 A, inversor de 500 W/220 VAC y carga patrón de 100 W.

La aprobación no equivale a recepción, montaje, energización, puesta en servicio ni validación física. El registro de experimento de referencia mantiene PLANNED_NOT_EXECUTED y NO_MEASUREMENTS_RECORDED.

### Conflictos documentales residuales

data/reference_cases/ng-demo-165/README.md y engineering_rules.json conservan materiales/candidatos de una fase anterior, entre ellos LiTech, fusible MRBF, cable de batería de 10 mm² y PE de 1.5 mm². Estos no deben interpretarse como la BOM vigente de revisión B. Se requiere reconciliación documental para evitar que lectores o agentes consuman candidatos obsoletos.

El MPPT se identifica como EPEVER XTRA2210N-XDS2; los límites de la familia XTRA2210N deben permanecer provisionales hasta demostrar correspondencia exacta de variante y revisión.

El manual EPEVER IPower-Plus está referenciado para el inversor. La evidencia OEM exacta del panel, especialmente coeficientes térmicos, permanece insuficiente para extrapolaciones térmicas fuera de STC.

## 5. Regulación peruana: DS N.º 031-2026-EM

Fuente primaria consultada: Diario Oficial El Peruano, dispositivo NL/2582376-7. Fecha de publicación: 2026-12-08.

Reglas documentales relevantes:

- Art. 5.1: alcance para Generación Distribuida desarrollada por usuarios del servicio público de electricidad en el SEIN y Sistemas Aislados, dentro de la definición del reglamento.
- Art. 6.1: las condiciones de potencia máxima y capacidad de integración aplican al Generador Distribuido que opta por inyectar excedentes.
- Art. 6.2: si opta por no inyectar, las condiciones del numeral 6.1 no son exigibles, pero debe acreditar ante la EDE un sistema de control que impida la inyección.
- Art. 7: potencia instalada máxima en CA, medida en el punto de medición, limitada por el menor entre la potencia contratada y 10 kW monofásico BT, 50 kW trifásico BT o 200 kW MT.
- Art. 10.2.1: solicitud con ficha técnica, diagrama unifilar, esquema de conexión, proyección a cinco años y acreditación de requisitos técnicos, entre otros.
- Art. 11.1: CNE, medidor bidireccional con registros de intervalos no mayores a 15 minutos y protecciones mínimas, incluidas sobrecorriente, sobretensión, baja tensión, variaciones de frecuencia y anti-isla.

### Política de implementación

Estas disposiciones deben incorporarse como un perfil regulatorio explícito y condicionado. ESE no debe activar los límites del artículo 7 para un escenario aislado sin determinar primero si califica como Generación Distribuida bajo el reglamento y si existe opción de inyección.

No se declara cumplimiento legal por ejecutar una comparación numérica. La capacidad de integración de red, la evaluación de la EDE, el convenio de conexión, la inspección y las protecciones de interfaz requieren evidencia externa y revisión de los especialistas correspondientes.

## 6. Brechas técnicas confirmadas en el código

1. Solver: el contrato existe, pero no hay backend de optimización ejecutable. Mantener HOLD para MINLP/TCO.
2. ICD: existen contratos de dominio y telemetría; no sustituyen un ICD aprobado con AG08/AG09/AG13.
3. Ejecución reproducible: existen contratos de experimento y dataset; faltaba un manifest específico de ejecución que vincule revisión de código, modelos, catálogos, parámetros y artefactos.
4. Alcance tecnológico: README.md declara que ESE excluye eólica, hidráulica y térmica. La propuesta documental de diez categorías universales requiere decisión de AG00 antes de ampliar el alcance.
5. Reglas normativas: el catálogo mantiene normas/factores pendientes de edición y cláusula. No habilitar valores normativos sin fuente exacta.
6. Caso de referencia: actualizar los documentos legados para que no presenten la configuración de candidatos como BOM aprobada.

## 7. Entregable AG12 asociado

Se ha preparado en la rama ag12/execution-manifest-v1 una propuesta de manifest reproducible:

- packages/energy_engine/domain/models/execution_manifest.py
- tests/unit/test_execution_manifest.py
- data/schemas/execution-manifest.schema.json
- docs/engineering/execution-manifest.md

PR: https://github.com/ValentinoAlvarado/energy-systems-engine/pull/8

La propuesta separa:
- execution_fingerprint: identidad de los insumos y contexto de ejecución, independiente de timestamp e ID de corrida.
- manifest_sha256: integridad del registro completo, incluyendo timestamp y artefactos de salida.

El workflow #550 ejecutó el nuevo test de manifest y la suite completa en Ubuntu/Python 3.13, Ubuntu/Python 3.14 y Windows/Python 3.13: 356 passed, 1 warning en cada plataforma; los tres jobs concluyeron success sobre el commit 08982451c1b89112c0ff29c36066004a1f334e3b. Después se añadieron únicamente este informe, el aviso documental del README y un cambio de formato no funcional en el serializador. El HEAD actual del PR es posterior a ese run y no se volvió a ejecutar la matriz sobre ese SHA exacto. El PR permanece draft y no está mergeado.

## 8. Decisiones requeridas

| ID | Decisión | Responsable sugerido | Estado |
|---|---|---|---|
| AG12-DEC-01 | Confirmar si ESE permanece solar-first o amplía a las 10 categorías universales | AG00 + AG01 | HOLD |
| AG12-DEC-02 | Aprobar ICD de catálogo/configuración/resultados con AG08, AG09 y AG13 | AG00 | HOLD |
| AG12-DEC-03 | Confirmar arquitectura de pasarela de NG-DEMO-165 | AG00 + AG05–AG08 | HOLD |
| AG12-DEC-04 | Congelar evidencia OEM exacta del MPPT XDS2 y coeficientes del CSUN165-36M | AG02 + AG03 | HOLD |
| AG12-DEC-05 | Definir si el perfil regulatorio peruano será parte del alcance funcional inicial de ESE | AG00 + AG01 | HOLD |
| AG12-DEC-06 | Aportar requisitos del jurado, clientes y precios reales para optimización económica | AG00 + AG01 + AG14 | HOLD |

## 9. Conclusión

No se justifica reescribir ESE desde cero ni implementar una segunda arquitectura paralela. El repositorio ya contiene una base considerable y CI verde en su último commit observado. La prioridad correcta es cerrar la trazabilidad, reconciliar documentos legados, completar contratos de ejecución reproducible y mantener bloqueadas las decisiones de alcance, interfaces y parámetros que requieren evidencia o autoridad externa.

Este informe no declara finalizado ESE ni integrado el módulo en NOMOYRA GRID TWIN.
