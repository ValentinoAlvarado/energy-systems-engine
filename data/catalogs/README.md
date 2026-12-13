# Catálogos

El catálogo normalizado de atributos y tipos está en `attribute_catalog.json` y `component_registry.json`. Cada atributo debe conservar unidad, dimensión, condición de referencia y procedencia.

## Fuentes públicas de modelos

`public_component_sources.json` registra las bibliotecas externas abiertas conectadas al buscador de equipos. Las bibliotecas CEC/SAM de módulos FV e inversores se descargan bajo demanda; no se copian estáticamente al repositorio ni requieren claves API. Se cachean en Streamlit durante 24 h.

Los registros importados son candidatos de base de datos pública, no datos OEM verificados. La identidad exacta del MPN, variante, revisión y ficha de fabricante debe validarse antes de aprobar una selección.

No copiar bases de datos comerciales de suscripción ni presentar los inventarios públicos como cobertura mundial exhaustiva.
