# ADR-0001: Monolito modular como arquitectura inicial

Estado: Aceptado para MVP.

Contexto: el dominio requiere módulos científicos desacoplados, pruebas repetibles y evolución rápida. Microservicios desde el inicio añadirían complejidad operativa sin una necesidad demostrada.

Decisión: un núcleo Python instalable bajo `packages/energy_engine`, aplicaciones separadas en `apps/`, contratos entre módulos y adaptadores para IA, almacenamiento y optimización.

Consecuencia: se puede desplegar API y web por separado más adelante sin duplicar el motor.