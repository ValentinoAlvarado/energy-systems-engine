# Energy Systems Engine

Motor extensible para ingesta de datasheets, normalización de atributos, validación físico-técnica, compatibilidad, instrumentación, simulación y optimización de sistemas energéticos.

## Principios

1. La IA interpreta documentos y propone datos estructurados; no decide compatibilidad ni dimensiona equipos.
2. El motor determinista valida unidades, procedencia, límites, ecuaciones y restricciones.
3. Los datos desconocidos permanecen desconocidos: nunca se sustituyen silenciosamente por cero ni por valores inventados.
4. Los casos experimentales (por ejemplo NG-DEMO-165, panel CSUN165-36M de 165 W) son escenarios de validación, no límites de la arquitectura.
5. La aplicación web permite cargar varios datasheets desde la misma página.

## Inicio en Windows / PyCharm

    py -3.13 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    pip install -e ".[dev]"
    streamlit run apps/web/app.py

La primera vertical funcional acepta varios PDF en la misma sesión, extrae texto por página y marca las páginas que requieren OCR. Para documentos fotovoltaicos, identifica candidatos iniciales (Pmax, Voc, Isc, Vmp, Imp y coeficientes térmicos) cuando la etiqueta, el valor y la unidad aparecen de forma reconocible en una misma línea. Cada candidato conserva la evidencia y la página de origen y permanece UNVERIFIED_CANDIDATE; la extracción no equivale a validación de ingeniería.

Los PDF escaneados, tablas complejas y parámetros no reconocidos requieren procesamiento adicional. Los archivos originales se guardan en data/inbox/datasheets/ (ignorados por Git).

## Estructura

- apps/: interfaces y API.
- packages/energy_engine/: núcleo Python instalable y desacoplado de la interfaz.
- data/: esquemas, catálogos y casos de referencia.
- tests/: pruebas unitarias, integración y ensayos de ingeniería.
- docs/: arquitectura, modelo universal y ADR.

## Estado

Bootstrap arquitectónico y primera extracción PV determinista por etiquetas. El parser IA, OCR, reconocimiento avanzado de tablas, compatibilidad integral, modelos físicos calibrados y optimización todavía deben implementarse y validarse progresivamente.
## Despliegue web

La interfaz Streamlit se publica desde `apps/web/app.py`. Para desplegarla en Streamlit Community Cloud:

1. Conectar GitHub a Streamlit Community Cloud y autorizar el acceso al repositorio privado.
2. Crear una aplicación existente con este repositorio, la rama de despliegue y el archivo `apps/web/app.py`.
3. Seleccionar Python 3.13 en Advanced settings para mantener la misma versión usada en desarrollo.
4. Definir la visibilidad de la aplicación según el público previsto.

El archivo `requirements.txt` instala el paquete local y sus dependencias declaradas en `pyproject.toml`. El límite de carga está fijado en 50 MB, en concordancia con el servicio de ingesta.

**Limitación de persistencia:** esta versión guarda los PDF dentro del filesystem local de la instancia. En Community Cloud, los archivos generados durante la ejecución no están garantizados entre sesiones o reinicios. No utilizar esta versión como repositorio documental persistente ni para información confidencial. Para producción se debe incorporar almacenamiento externo privado y persistente.
