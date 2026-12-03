# Energy Systems Engine

Motor extensible para ingesta de documentación técnica, normalización de atributos, validación físico-técnica, compatibilidad, instrumentación, modelos físicos y optimización de sistemas energéticos.

## Principios

1. La IA interpreta documentos y propone datos estructurados; no decide compatibilidad ni dimensiona equipos.
2. El motor determinista valida unidades, procedencia, límites, ecuaciones y restricciones.
3. Los datos desconocidos permanecen desconocidos: nunca se sustituyen silenciosamente por cero ni por valores inventados.
4. Los casos experimentales (por ejemplo NG-DEMO-165, panel CSUN165-36M de 165 W) son escenarios de validación, no límites de la arquitectura.
5. La aplicación web admite carga múltiple desde una sola página y conserva la procedencia documental.

## Inicio en Windows / PyCharm

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
streamlit run apps/web/app.py
```

## Ingesta documental

La interfaz admite PDF, DOCX, XLSX, CSV y TXT. También admite PNG/JPG/TIFF como entrada pendiente de OCR; el OCR aún no está implementado. Los PDF con tablas se procesan con detección de tablas de PyMuPDF; DOCX y XLSX conservan sus tablas y hojas. La extracción de atributos fotovoltaicos selecciona explícitamente la columna del modelo cuando una ficha contiene varios modelos.

Los atributos se muestran en campos prellenados y conservan valor original, unidad, base de unidad, modelo, condición, página/sección, fila, columna y evidencia. Todos los resultados siguen en estado `UNVERIFIED_CANDIDATE`; no son datos certificados ni restricciones válidas hasta que se verifiquen.

Los documentos originales se guardan en `data/inbox/datasheets/` (ignorado por Git). Los archivos procesados se guardan en `data/processed/` (también ignorado salvo el marcador).

## Catálogo de ecuaciones

La pestaña **Modelos y ecuaciones** presenta 33 formulaciones distribuidas en seis dominios:

1. Generación fotovoltaica (modelo de un diodo, potencia, condiciones térmicas y MPP).
2. Conversión DC-DC y MPPT.
3. Almacenamiento electroquímico.
4. Distribución y barra DC.
5. Conversión DC/AC y cargas.
6. Control de microrred y gestión de cargas (droop, impedancia virtual y observadores).

Cada ecuación incluye variables, parámetros, mediciones, supuestos y estado de implementación. Una función existente no equivale a un modelo calibrado ni validado experimentalmente. Los modelos de droop e impedancia virtual están clasificados como virtuales; no se atribuyen al inversor comercial del demostrador.

## Estado y limitaciones

Esta versión incorpora lectura multiformato y extracción inicial de parámetros PV basada en etiquetas/tablas. No implementa todavía OCR, extracción semántica LLM, reconocimiento universal de tablas, parser de todos los dominios energéticos, calibración de modelos ni optimización completa.

## Estructura

- `apps/`: interfaz Streamlit y API.
- `packages/energy_engine/`: núcleo Python independiente de la interfaz.
- `data/`: esquemas, catálogos y casos de referencia.
- `tests/`: pruebas unitarias, integración y casos de ingeniería.
- `docs/`: arquitectura, modelo universal y catálogo de modelos.

## Despliegue alojado y persistencia

La app se puede desplegar desde Streamlit Community Cloud usando `apps/web/app.py`. En el entorno alojado, los PDF se guardan inicialmente en el filesystem de la instancia; estos archivos no deben considerarse persistentes entre reinicios ni adecuados para custodiar documentos confidenciales. Antes de un uso multiusuario/productivo, se debe integrar almacenamiento externo privado y persistente, control de acceso y política de retención.
