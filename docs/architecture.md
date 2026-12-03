# Arquitectura

## Separación de responsabilidades

- Parser: convierte documentos en candidatos de datos con evidencia.
- Dominio: define entidades, atributos, puertos, requisitos y procedencia.
- Validación: comprueba tipos, unidades, rangos y estados de verificación.
- Física: implementa modelos con parámetros explícitos e identificados.
- Matrices/tensores: representan atributos, cobertura, observabilidad e interacciones.
- Compatibilidad: evalúa conexiones y límites por dominio.
- Optimización: selecciona alternativas bajo restricciones; no declara optimalidad sin solver y formulación validados.
- Aplicaciones: Streamlit y FastAPI consumen los mismos servicios del núcleo.

## Escalabilidad

Mantener un monolito modular hasta que existan razones medibles para separar servicios. Los proveedores IA, almacenamiento de documentos y solvers se conectan mediante puertos/adaptadores. Los casos experimentales se versionan como datasets independientes.