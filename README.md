# Energy Systems Engine

Motor extensible para ingesta de datasheets, normalización de atributos, validación físico-técnica, compatibilidad, instrumentación, simulación y optimización de sistemas energéticos.

## Principios

1. La IA interpreta documentos y propone datos estructurados; no decide compatibilidad ni dimensiona equipos.
2. El motor determinista valida unidades, procedencia, límites, ecuaciones y restricciones.
3. Los datos desconocidos permanecen desconocidos: nunca se sustituyen silenciosamente por cero ni por valores inventados.
4. Los casos experimentales (por ejemplo NG-DEMO-165, panel CSUN165-36M de 165 W) son escenarios de validación, no límites de la arquitectura.
5. La aplicación web permite cargar varios datasheets desde la misma página.

## Inicio en Windows / PyCharm

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
streamlit run apps/web/app.py
```

La primera versión de ingesta acepta PDF y extrae texto por página. Los PDF escaneados se identifican como pendientes de OCR; no se inventan atributos. Los archivos se guardan en `data/inbox/datasheets/` (ignorados por Git).

## Estructura

- `apps/`: interfaces y API.
- `packages/energy_engine/`: núcleo Python instalable y desacoplado de la interfaz.
- `data/`: esquemas, catálogos y casos de referencia.
- `tests/`: pruebas unitarias, integración y ensayos de ingeniería.
- `docs/`: arquitectura, modelo universal y ADR.

## Estado

Bootstrap arquitectónico inicial. La carga y extracción textual PDF constituyen la primera vertical funcional. Los modelos físicos, compatibilidad y optimización se implementan y validan progresivamente; su presencia como módulos no implica que estén calibrados ni certificados.