# Auditoría de la especificación NotebookLM — Solar Energy Systems Engine

## Estado de la fuente

La especificación recibida fija correctamente el alcance fotovoltaico, la taxonomía A–F y la separación entre variables de usuario y parámetros OEM. Sin embargo, el texto aportado no incluye citas concretas, ediciones, páginas o tablas para varias reglas normativas ni evidencias OEM suficientes para validar los casos numéricos. Por ello, sus ecuaciones pueden incorporarse como diseño técnico, pero los factores y resultados no documentados no se habilitan como reglas PASS.

## Correcciones de coherencia matemática aplicadas

1. **Temperatura fría:** la temperatura ambiente mínima no es automáticamente la temperatura mínima de célula. EQ-PV-003/004 usan `design_cell_temperature_c`; la conversión desde ambiente requiere un modelo/hipótesis térmica explícita.
2. **Temperatura caliente:** EQ-PV-005 usa `maximum_cell_temperature_c`, no temperatura máxima ambiente.
3. **PV-006:** la potencia estimada del arreglo ahora multiplica Pmax del módulo por Ns y Np. La salida calculada se mantiene separada de Pmax OEM.
4. **PV-007:** se registra la comprobación de Vmp del string a temperatura máxima mediante βVmp. Si el coeficiente OEM no existe o no está verificado, el control de ventana caliente permanece HOLD; βVoc no lo sustituye.
5. **Corriente física vs normativa:** EQ-PV-005 calcula Isc del arreglo; EQ-PV-008 aplica por separado un factor normativo con procedencia. No se codifican 1.25 ni 1.56 como constantes universales.
6. **Coeficientes térmicos:** βVoc, αIsc, γPmax y βVmp son magnitudes distintas. La normalización exige conocer si el fabricante publica coeficiente relativo (%/K o 1/K) o absoluto (V/K, A/K o W/K) y el valor STC de referencia. El helper rechaza unidades no reconocidas.
7. **Pmax:** Pmax OEM y Vmp×Imp calculado se almacenan como datos distintos; uno no sobrescribe al otro.
8. **Conductores:** ampacidad corregida y soportabilidad de cortocircuito quedan catalogadas, pero los factores/tablas requieren fuente exacta. No se activa selección automática de sección.
9. **Clase F:** los factores, tablas y límites normativos exigen jurisdicción, norma, edición, cláusula/tabla, documento y página. Sin estos campos, el resolver conserva HOLD.

## Reglas de NotebookLM no habilitadas como constantes

El documento aportado menciona:
- Multiplicadores de corriente 1.25 y 1.56.
- Caídas máximas de 3% FV, 1% batería y 3% AC.
- K=115 y K=143 para determinados conductores/aislamientos.
- SPD Uc ≥ 1.2×Voc y una regla de longitud de 10 m.
- RCD de 30 mA, IT/IMD y unión N–PE.

Estas afirmaciones están registradas en `data/catalogs/solar_standards_catalog.json` con estado `NOT_ENABLED_PENDING_SOURCE` o `CONTEXT_ONLY_PENDING_DESIGN`. No deben convertirse en PASS/FAIL ni alimentar el optimizador hasta vincularlas a la edición y cláusula exactas, instalación, topología, equipo y jurisdicción.

## Casos numéricos no certificados

Los resultados de NG-DEMO-165 y del ejemplo de 5 kWp se mantienen como propuestas de validación de NotebookLM, no como resultados OEM verificados: no aparecen citas de página/revisión que permitan confirmar los MPN, límites, coeficientes y curvas utilizados. Además:
- El cálculo comercial de 244.2 V corresponde a 6×40.70 V y no muestra corrección por temperatura fría.
- El valor de 28.32 A corresponde a 2×14.16 A y no muestra corrección térmica de Isc.
- Las comparaciones contra 250 V y 70 A no están respaldadas en el texto con las páginas OEM ni la condición exacta del equipo.
- Los valores de Voc, Isc, corrientes pico y duraciones declarados para NG-DEMO-165 requieren cotejo con las variantes/revisiones precisas de las fichas y manuales.

Por eso esos casos no se cargan como fixtures que produzcan PASS automático. Se deben convertir en pruebas reproducibles solo después de verificar cada entrada y condición.

## Puntos matemáticos que requieren ampliación antes de cerrar el dimensionador

- **Banco BESS:** modelar módulos en serie y strings en paralelo por separado. No utilizar un único Nbat sin saber si representa unidades totales, serie o paralelo.
- **MPPT:** calcular corriente de carga con potencia FV, eficiencia en el punto operativo y tensión real de carga/boost; limitar separadamente por corriente nominal del MPPT y corriente admisible de carga de la batería/BMS.
- **Inversor:** calcular corriente DC continua y pico con tensión mínima de bus y eficiencias de operación específicas. La eficiencia pico no representa todos los puntos.
- **Sobrecarga:** comparar corriente, potencia y duración de inversor con los límites continuos/pico del BMS. Si faltan curvas o ventanas temporales, HOLD.
- **Caída de tensión:** ya se implementaron EQ-CABLE-001 (DC de dos conductores), EQ-CABLE-005 (AC monofásica) y EQ-CABLE-006 (AC trifásica equilibrada). El motor exige L de un trayecto, sección elegida, conductores paralelos, resistividad de referencia, coeficiente y temperatura del conductor. Para AC exige PF, LAGGING/LEADING y reactancia efectiva de la geometría instalada. No reutiliza la fórmula monofásica en trifásico.
- **Cortocircuito:** K depende de material, aislamiento y temperaturas inicial/final; t debe proceder de la curva real de despeje. La expresión adiabática no reemplaza capacidad de interrupción ni selectividad.
- **Fusibles:** verificar tensión DC, categoría gPV, corriente asignada, fusible máximo en serie del módulo, capacidad de interrupción, curva, I²t, corriente inversa y coordinación con el cable.
- **SPD/RCD/tierra:** la selección depende de tensión máxima del sistema, esquema de puesta a tierra, topología de inversor, protección contra sobretensiones, manual OEM y normativa local. La unión N–PE nunca se debe ordenar automáticamente.

## Estado de implementación posterior a la auditoría

Se incorporaron y probaron en el núcleo Python:
- Energía nominal por unidad y banco BESS serie/paralelo.
- Energía útil con DoD/SOH y autonomía aproximada para carga AC constante.
- Corriente de carga MPPT con eficiencia y tensión objetivo.
- Corriente DC continua y pico de inversor con eficiencias separadas.
- Verificación tri-estado de límite de corriente MPPT/batería y coordinación de corriente/duración surge inversor/BMS.

Estas rutinas están disponibles en `physics/storage/battery_equations.py` y `physics/conversion/solar_converters.py`. La vista Streamlit `Almacenamiento y conversión` ya integra EQ-BAT-001/002/003/004, EQ-MPPT-001/002 y EQ-INV-001/002/003, enlazando únicamente una potencia FV calculada y vigente por EQ-PV-006. La interfaz conserva estados HOLD ante atributos OEM faltantes o no verificados.

## Siguiente secuencia de implementación

1. Completar ampacidad, derating, cortocircuito y selección de fusible/interruptor con tablas normativas exactas, curvas OEM, I²t y poder de corte.
2. Validar las propiedades OEM de resistividad/reactancia y geometría de paralelo con datasheets y casos comerciales reales, y extender la vista a estudios por fase cuando haya desequilibrio.
3. Ampliar la evaluación de topología para restricciones de rango MPPT, arranque, simultaneidad, perfiles temporales y condiciones térmicas verificadas.
4. Construir optimización discreta/MINLP con variables de selección reales, restricciones verificadas y función TCO con perfiles de energía/carga.
5. Añadir persistencia PostgreSQL multiusuario y extracción semántica/OCR con revisión humana y procedencia.


## Integración de interfaz completada después de esta auditoría

La vista `Almacenamiento y conversión` conecta los cálculos del núcleo con componentes registrados del proyecto. La potencia FV de entrada se transfiere desde EQ-PV-006; no se introduce manualmente en la pantalla BESS. La topología de batería, DoD, SOH, carga AC y setpoint de tensión se capturan como variables de diseño/medición. Los límites de DoD y tensión de carga se modelan con IDs OEM distintos de las elecciones del usuario, y las restricciones de corriente y duración mantienen procedencia por equipo.

Esta integración no cierra el dimensionador de conductores, protecciones, el estudio de cortocircuito ni el optimizador MINLP/TCO.


## Implementación de conductores incorporada

La biblioteca y la vista Streamlit **Conductores · caída de tensión** ejecutan:
- EQ-CABLE-001: resistencia, caída DC de ida-retorno, porcentaje y pérdidas I²R.
- EQ-CABLE-005: variación de tensión AC monofásica con reactancia efectiva de lazo.
- EQ-CABLE-006: variación de tensión AC trifásica equilibrada con reactancia efectiva por fase.

Los tres modelos requieren propiedades explícitas del material y temperaturas, sección/longitud/paralelismo del proyecto y corriente del escenario. No eligen automáticamente sección ni usan valores por defecto. EQ-CABLE-003/004, protecciones, coordinación y cumplimiento normativo continúan fuera del alcance implementado.
