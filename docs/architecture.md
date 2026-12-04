# Arquitectura de Energy Systems Engine

## Separación de responsabilidades

- **Interfaz:** Streamlit presenta formularios y diagnósticos; no contiene fórmulas de ingeniería.
- **Dominio:** representa componentes, atributos, puertos, conexiones, requisitos y procedencia mediante esquemas extensibles.
- **Ingesta documental:** recupera texto y tablas de formatos admitidos. Su resultado es evidencia sin verificar.
- **Normalización:** mapea valores originales a atributos con unidades, condiciones y trazabilidad.
- **Compatibilidad:** evalúa cada conexión y regla de dominio. La evaluación no depende de fabricante ni modelo.
- **Física:** agrupa modelos por dominio; cada modelo declara parámetros, unidades, hipótesis, rango de validez y estado de validación.
- **Selección:** compara componentes contra requisitos del proyecto. Los datos no verificados no cierran requisitos críticos.
- **Optimización:** solo publica una solución óptima cuando existe formulación completa, solver ejecutado y estado de solución verificable.
- **Persistencia:** la versión Streamlit actual conserva el espacio de trabajo en sesión y ofrece exportación/importación JSON. La persistencia multiusuario exige un almacenamiento externo.

## Agnosticismo y extensibilidad

Fabricante, marca y modelo son metadatos libres. Las categorías, medios, tipos de señal, protocolos y atributos personalizados no están limitados por enums de marcas comerciales. El catálogo base aporta vocabulario reutilizable, no una lista cerrada.

Los puertos contienen dirección, medio, tipo de señal, rangos y atributos adicionales. Los dominios sin reglas físicas no reciben PASS por similitud superficial: se clasifican HOLD.

## Estados

PASS significa que todas las reglas implementadas para una conexión evaluada tienen evidencia suficiente y cumplen. FAIL requiere un incumplimiento demostrado. HOLD significa evidencia crítica ausente, intersección parcial o falta de una regla especializada. El estado de una conexión no constituye certificación integral del sistema.

## Escalabilidad

Mantener un monolito modular mientras no existan razones medidas para separar servicios. IA, OCR, almacenes documentales y solvers se incorporan mediante adaptadores. Los casos de referencia se versionan como datos, sin convertir sus decisiones en reglas universales.
