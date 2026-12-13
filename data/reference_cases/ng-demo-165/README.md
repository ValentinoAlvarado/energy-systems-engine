# Caso de referencia NG-DEMO-165

Caso experimental fotovoltaico aislado de referencia para validar el motor de ingeniería y el flujo de experimentación de Energy Systems Engine.

- Cinco equipos comerciales de potencia/medición, más una carga AC patrón temporal de 100 W.
- El caso se usa como configuración de ingeniería, no como perfil de consumo representativo.
- La instrumentación DC y ambiental tiene brechas expresas; no asumir señales medidas que no estén instrumentadas.

## Demostrador de aplicación

La secuencia de prueba AC de 100 W está en `experiments/ac-load-step-100w.json`. La especificación y propósito del producto están en [scalable_energy_application_demo.md](../../../docs/product/scalable_energy_application_demo.md).

No se han registrado observaciones reales todavía. No usar datos de referencia, cálculos o consignas de carga como mediciones o como un dataset de entrenamiento ML.
