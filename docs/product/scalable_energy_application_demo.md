# Demostrador de producto escalable — NG-DEMO-165

## Hipótesis de producto

La propuesta no es vender el control de una lámpara. Es demostrar una aplicación de ingeniería energética que registra un sistema eléctrico, aplica su modelo determinista, administra experimentos reproducibles, ingiere telemetría y produce datos auditables que posteriormente podrán alimentar algoritmos avanzados.

## Recorrido demostrable

1. Registrar topología, activos, MPN, parámetros, puertos y evidencia OEM.
2. Evaluar el sistema con el motor determinista existente.
3. Ejecutar un experimento reproducible ligado a la revisión del sistema.
4. Ingerir observaciones reales con UTC, unidades, calidad, instrumentación y procedencia.
5. Reconciliar resultados deterministas con mediciones sin ocultar residuales.
6. Exportar datasets versionados para algoritmos predictivos/probabilísticos futuros.

El modelo ML no se implementa ni entrena en esta fase. Se prepara la estructura de datos para que el entrenamiento posterior use datos representativos y trazables.

## Carga patrón

**Philips Stan 100W E27 220V A55 CL U 1CT/10X10F**, código 920056542905. La ficha oficial Signify confirma 100 W, 220 V y E27. Globaltec muestra el producto como disponible en stock en su ficha consultada; reconfirmar disponibilidad y precio al realizar el pedido. La carga está seleccionada para el experimento, pero no se marca como comprada.

- OEM: https://www.signify.com/es-pe/prof/lamparas-y-tubos-convencionales/lamparas-incandescentes/estandar-forma-t-a-e/philips-lampara-estandar-con-forma-de-a-transparente/920056542905_EU/product
- Compra: https://globaltec.com.pe/0061100084/lampara-foco-incandescente-clara-100w-220v-e27-920056542905-philips

Punto estacionario de referencia: 100 W / 220 V / PF≈1 → 0,455 A. PF=1 es una aproximación resistiva, no una lectura ni dato OEM. La energía ideal del tramo ON de 900 s es 25 Wh. El arranque en frío del filamento no queda caracterizado con el punto estacionario.

## Secuencia del experimento

| Etapa | Duración | Potencia ordenada | Propósito |
|---|---:|---:|---|
| IDLE_BASELINE | 120 s | 0 W | Línea base con la carga desconectada |
| LOAD_ON_100W | 900 s | 100 W | Operación estacionaria, 25 Wh ideales |
| IDLE_RECOVERY | 120 s | 0 W | Recuperación tras retirar la carga |

La potencia ordenada es un comando, no una observación medida.

## Contratos de datos

- `experiment-run.schema.json`: tenant/project/site/system, experiment/run, revisión del diseño, cronograma y plan instrumental.
- `telemetry-observation.schema.json`: valor, unidad, activo/señal, variable canónica, UTC, origen, calidad, instrumento, calibración y procedencia.
- `dataset-manifest.schema.json`: dataset y versión, rango temporal, variables, capa, calidad y política de particionado.

El catálogo canónico `data/catalogs/telemetry_variable_catalog.json` define 32 variable_id estables, unidades, semántica, convenciones de signo, agregación temporal y vínculos con las ecuaciones existentes. El identificador nativo del registro/sensor se conserva por separado de variable_id, por lo que se pueden sustituir fabricantes sin alterar el contrato interno. Cada dato distingue MEASURED, CALCULATED, INFERRED, ASSUMED o SYNTHETIC. Los datos sintéticos nunca se etiquetan como medición válida. Las marcas temporales llevan zona horaria y se normalizan a UTC.

## Cobertura instrumental y brechas

- **AC:** SDM120-M MID seleccionado; variante exacta, mapa Modbus, cadencia y calibración pendientes.
- **PV/MPPT:** RS-485 previsto; sufijo, pinout, registros y cadencia pendientes.
- **BESS:** BMS integrado sin protocolo/mapa verificado.
- **Bus/inversor DC:** DCM230 en HOLD y sin medida DC independiente activa; no inferir I_DC desde P_AC como si se midiera.
- **Ambiente:** faltan sensores de irradiancia POA y temperatura de módulo/ambiente.
- **Carga:** consigna manual por etapa; registrar estado real y hora del evento.

El contrato está preparado, pero el dataset medido está vacío y el caso no está listo para entrenar un ML avanzado. La señal AC aislada no explica el recurso FV, estado del BESS ni pérdidas de conversión.

## Arquitectura preparada para escala

Jerarquía: `tenant → project → site → system → asset → signal → observation`.

Capas:
- RAW: payload original e inmutable.
- VALIDATED: UTC, unidades canónicas, rangos, calidad y linaje.
- CURATED: sincronización y tratamiento documentado de huecos/duplicados.
- FEATURE_VIEW: variables derivadas de entradas trazables; no se generan targets/labels por defecto.

La evaluación futura reservará sistemas/sitios completos y bloques temporales. No dividirá aleatoriamente filas adyacentes de una serie temporal.

## Límite de lo demostrado

Esto prepara un núcleo de producto extensible, no certifica una plataforma SaaS de producción. Autenticación/aislamiento real de tenants, persistencia escalable de series, conectores, colas de ingesta, observabilidad operativa, control de acceso multi-organización y pipeline ML requieren desarrollo posterior.

La fase actual se concentra en cerrar el sistema eléctrico y obtener datos medidos de calidad. El algoritmo probabilístico se mantiene diferido.


## BOM visible y referencias comerciales del piloto

El caso NG-DEMO-165 preselecciona por circuito: par solar RHONA H1Z2Z2-K 6 mm² rojo/negro; cable Nexans 10 mm²/7 AWG para la rama de batería (referencia OEM, no sección liberada); fusible Blue Sea MRBF 5183 con bloque 5191 como candidato sujeto a confirmar curva rápida y coordinación; Schneider A9N61539 DC 2P–63 A; Offgridtec 8-01-014820 2P; dos barras Blue Sea 2301; tablero Indubox 8 módulos. El PE 1.5 mm² y terminal RNB8-6S permanecen candidatos HOLD. Las fichas y códigos de cada material están en `device_selection_baseline.json`.

Las imágenes genéricas se reemplazan por SVG vectoriales específicos de cada familia mientras no exista fotografía exacta del MPN. Las fotografías que correspondían a otra variante del módulo o inversor se retiran para no inducir a confusión. El selector de cable está delimitado por `applicable_slots` y no permite reutilizar un SKU de batería en la rama FV o viceversa.


La BOM incluye también la salida AC: cable Miguelez Barryflex H07V-K 1.5 mm² azul/marrón y breaker Schneider Acti9 iC60H C6 2P, MPN A9F84206, como preselecciones HOLD. El manual EPEVER IP500-12-Plus usa 1 mm²/18 AWG y AC/2P–6 A como referencia de salida; la alternativa de 1.5 mm² proviene de catálogo local. No liberar el breaker hasta demostrar disparo con la corriente de falla limitada del inversor.


## Materiales de instalación ahora visibles en el diseñador

El BOM de 17 registros incluye cable RHONA FV 6 mm², Nexans batería 10 mm²/7 AWG, fusible MRBF 5183 + portafusible 5191 como candidato, Schneider DC A9N61539 2P–63 A, seccionador Offgridtec 8-01-014820, dos barras Blue Sea 2301, tablero SOLERA/RHONA 8 módulos, Miguelez H07V-K 1.5 mm² azul/marrón, breaker AC Schneider A9F84206 C6 2P, más PE 1.5 mm² y terminal RNB8-6S como candidatos. La condición de cada material y la evidencia están registradas en el baseline.

Los conductores AC y DC usan diagramas diferenciados: AC L/N marrón/azul; DC FV rojo/negro. Los breakers AC y DC tienen variantes vectoriales separadas. La fotografía de un modelo o variante distinta no se usa como si correspondiera al MPN seleccionado.
