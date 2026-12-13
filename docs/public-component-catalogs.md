# Catálogos públicos de componentes

## Alcance

El objetivo es mantener un catálogo extensible de fabricantes y MPN, con conectores por fuente. No existe una base pública única, gratuita, completa y actualizada que cubra todos los modelos comerciales del mundo y todas las familias eléctricas. Las bibliotecas abiertas aportan cobertura real en subconjuntos; las bases globales de directorio pueden ser comerciales y las ofertas/stock son datos transaccionales.

## Bibliotecas abiertas integradas

### Módulos fotovoltaicos

- Fuente: National Laboratory of the Rockies (NLR), System Advisor Model (SAM), CEC Modules.
- CSV: https://raw.githubusercontent.com/NatLabRockies/SAM/develop/deploy/libraries/CEC%20Modules.csv
- Página de datos SAM: https://sam.nlr.gov/photovoltaic/pv-cost-component.html
- Versión observada: 2026.7.3.
- Fecha de datos observada: 2026-06-23.
- Registros en la instantánea observada: 21.677.
- Campos normalizados: fabricante, Name, STC, PTC, Vmp, Imp, Voc, Isc, coeficientes absolutos de Voc/Isc, gamma Pmax, NOCT, área, dimensiones y número de células.

### Inversores

- Fuente: National Laboratory of the Rockies (NLR), System Advisor Model (SAM), CEC Inverters.
- CSV: https://raw.githubusercontent.com/NatLabRockies/SAM/develop/deploy/libraries/CEC%20Inverters.csv
- Página de datos SAM: https://sam.nlr.gov/photovoltaic/pv-cost-component.html
- Registros en la instantánea observada: 2.343.
- Campos normalizados: Vac, Paco, Pdco, Vdco, Vdcmax, Idcmax, Mppt_low, Mppt_high, Pso, Pnt y clasificación híbrida CEC.

El código descarga las bibliotecas públicas solo cuando el usuario realiza una búsqueda, limita la selección a 50 coincidencias por consulta y conserva el payload original. Streamlit mantiene una caché de 24 horas. No se requieren claves API.

## Política de evidencia

Los registros importados se guardan como `PUBLIC_DATABASE_CANDIDATE`. El dataset CEC/SAM describe parámetros para modelos de rendimiento, no necesariamente todos los campos de la ficha comercial. En particular:

- Una fila de módulo no confirma por sí sola el MPN exacto de la etiqueta ni la revisión vendida.
- La biblioteca de inversores CEC/SAM es principalmente de equipos conectados a red. No demuestra funcionamiento aislado, integración BESS, capacidad de arranque, sobrecarga, transferencia o grid-forming.
- Ninguna fila implica stock, precio, garantía o entrega a Perú.
- Los parámetros ausentes siguen UNKNOWN/HOLD; no se rellenan con promedios ni modelos similares.

La promoción a modelo OEM verificado exige hoja de datos del fabricante correspondiente a la variante exacta, revisión, condiciones de ensayo y fuente/localización del parámetro.

## Directorios internacionales consultables

Los enlaces siguientes abren directorios públicos de ENF para búsqueda/filtrado en el navegador. La búsqueda web pública no significa que la exportación completa esté libre para redistribución:

- Paneles FV: https://www.enfsolar.com/pv/panel
- Inversores solares: https://www.enfsolar.com/pv/inverter
- Sistemas de almacenamiento: https://www.enfsolar.com/pv/storage-system
- Controladores de carga y accesorios: https://www.enfsolar.com/pv/installation-accessories?type=charge_controllers
- Accesorios de instalación (cables, fusibles, conectores, cajas combinadoras): https://www.enfsolar.com/pv/installation-accessories

ENF describe la descarga Excel/API de sus bases completas como productos de suscripción. La aplicación enlaza los directorios públicos y no copia ni extrae en masa un conjunto de datos de suscripción. Para añadir un modelo localizado allí, confirma fabricante/MPN y ficha técnica y regístralo como candidato con su procedencia.

## Familias sin una biblioteca abierta mundial equivalente

La versión actual no dispone de un CSV global y de libre redistribución, equivalente al CEC, para MPPT comerciales, baterías, BMS, protecciones, medidores, transceptores RS-485, conductores, conectores y balance-of-system. Para esas familias el plan es incorporar conectores específicos de fabricantes y datos importados de hojas de datos/catálogos con permiso de uso. Los agregadores electrónicos cubren componentes electrónicos, pero no todos los módulos FV, controladores de carga, baterías ni inversores solares.

ENF anuncia bases globales de módulos, inversores y almacenamiento, pero su exportación Excel y acceso API son productos de suscripción. La cobertura comercial anunciada no es una licencia para copiar o redistribuir los datos:
https://www.enfsolar.com/industry-directory/product-database

## Atribución y mantenimiento

El repositorio SAM publica una licencia BSD-3-Clause. La página SAM indica que se pueden copiar los CSV de módulos e inversores para investigación y uso con otros modelos. Se conservan los enlaces y la atribución de NLR/SAM/CEC en cada registro. Cualquier aviso de terceros presente en una fuente debe mantenerse y revisarse antes de redistribuirla.

Los contadores de `public_component_sources.json` son una instantánea inspeccionada, no una garantía de conteo futuro. En ejecución, la aplicación usa la rama `develop` del repositorio SAM; los cambios de fuente pueden alterar el número de filas o el esquema. La importación valida las columnas requeridas y falla de forma visible si la fuente cambia.
