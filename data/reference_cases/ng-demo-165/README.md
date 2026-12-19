> **Aviso de vigencia documental:** este README conserva el inventario de candidatos de una fase anterior y no representa la BOM aprobada vigente. Para el estado actual de selección y los 18 activos aprobados, consultar `docs/engineering/ng-demo-165-validation-status.md` y `device_selection_baseline.json` (revisión B). Los elementos marcados aquí como LiTech, MRBF, 10 mm² BESS o PE 1.5 mm² son referencias históricas/candidatas; no deben consumirse como selección liberada ni sobrescribir el baseline de revisión B.

# Caso de referencia NG-DEMO-165

Caso fotovoltaico aislado de referencia para validar el motor de ingeniería y la secuencia de materiales de Energy Systems Engine.

## Inventario

El baseline contiene 17 registros:
- Cinco equipos base de potencia/medición (módulo FV, MPPT, batería, inversor y medidor AC).
- Una carga patrón temporal Philips 100 W / 220 V / E27 para el experimento AC.
- Once registros de materiales y accesorios de instalación (cables FV/BESS/AC, fusible y portafusible, breaker DC y AC, seccionador, barras DC, tablero, candidato PE y terminal RNB8-6S).

Los materiales se asignan al circuito al que pertenecen mediante \`applicable_slots\`. Los conductores FV, BESS y AC no son intercambiables en el selector.

## Materiales preseleccionados

| Circuito | Material / MPN | Cantidad | Estado |
|---|---|---:|---|
| FV | RHONA H1Z2Z2-K 6 mm², 292028 rojo + 292029 negro | 2 | SELECTED_HOLD |
| BESS DC | Nexans H1Z2Z2-K 10 mm² / 7 AWG | 2 | SELECTED_HOLD |
| Protección batería | Blue Sea MRBF 5183 + bloque 5191 | 1 + bloque | CANDIDATE_HOLD |
| Breaker batería | Schneider A9N61539 DC 2P 63 A curva C | 1 | SELECTED_HOLD |
| Seccionador batería | Offgridtec 8-01-014820 2P | 1 | SELECTED_HOLD |
| Barras DC | Blue Sea Systems 2301 150 A | 2 | SELECTED_HOLD |
| Tablero AC | SOLERA/RHONA Indubox 8 módulos IP65/IK08 | 1 | SELECTED_HOLD |
| AC L/N | Miguelez Barryflex H07V-K 1.5 mm² azul/marrón | 2 | SELECTED_HOLD |
| Breaker AC | Schneider A9F84206 2P 6 A curva C | 1 | SELECTED_HOLD |
| PE | RHONA H07V-K 1.5 mm² verde/amarillo | candidato | CANDIDATE_HOLD |
| Terminal batería | EPEVER RNB8-6S | candidato | CANDIDATE_HOLD |

El BMS externo no se requiere para la batería LiTech LP12100GB001, que integra BMS. La disponibilidad de telemetría de su BMS debe verificarse físicamente.

## Reglas de ingeniería que condicionan la liberación

- El manual EPEVER IPower-Plus indica como referencia para IP500-12-Plus: cable de batería 10 mm² / 7 AWG, terminal RNB8-6S y breaker DC 2P 63 A. Los tamaños de tabla son referencias y deben ajustarse a la instalación.
- El mismo manual exige un fusible rápido próximo a la batería, con distancia máxima 150 mm. El MPN Blue Sea MRBF 5183 permanece en HOLD porque falta demostrar curva rápida y coordinación con BMS, cable y corriente de falla.
- El breaker DC, el fusible y el seccionador son funciones distintas. No se sustituye una por otra.
- Para la salida AC, EPEVER da como referencia cable 1 mm² / 18 AWG y breaker AC 2P 6 A. El H07V-K 1.5 mm² listado localmente es un candidato de producto; el breaker Schneider C6 2P queda en HOLD hasta validar la corriente de falla limitada y el tiempo de disparo.
- Las secciones de conductor no se liberan hasta conocer longitud real, método de instalación, agrupamiento, temperatura, caída de tensión y coordinación de sobrecorriente.
- El PE RHONA de 1.5 mm² y terminal RNB8-6S siguen como candidatos, no como valores finales.
- Las fotografías de panel/inversor que correspondían a otra variante se han quitado. Las tarjetas usan ilustraciones vectoriales propias por familia y publican el código MPN por separado.

## Demostrador de aplicación

La secuencia de prueba AC de 100 W está en \`experiments/ac-load-step-100w.json\`. La especificación del producto está en [scalable_energy_application_demo.md](../../../docs/product/scalable_energy_application_demo.md).

El caso se usa como configuración de ingeniería, no como perfil de consumo representativo. No hay observaciones reales registradas todavía: no usar cálculos, consignas de carga ni valores de catálogo como mediciones o como dataset de entrenamiento ML.
