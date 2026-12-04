# Consulta NotebookLM — Ingeniería solar

Analiza solo las fuentes de este NotebookLM para completar Solar Energy Systems Engine. Alcance exclusivo: sistemas fotovoltaicos y su infraestructura (módulos/strings, MPPT, baterías/BMS, inversores, cables y protecciones). Excluye eólica, hidráulica y térmica. NG-DEMO-165 es un caso de validación, no una plantilla.

Clasifica cada variable: A) diseño/usuario; B) OEM/datasheet; C) sitio/escenario; D) medición; E) calculada; F) normativa/tabulada.

Reglas: N_s (módulos en serie) y N_p (strings en paralelo) los define el usuario; nunca se extraen del datasheet del módulo. También son decisiones del proyecto la longitud real del cable y su sección finalmente seleccionada. La ficha puede ofrecer secciones comerciales, no elegirlas. Extrae parámetros OEM solo si alimentan ecuaciones pertinentes: Voc, Isc, Vmp, Imp, Pmax, coeficientes térmicos, NOCT/NMOT, límites MPPT, ratings de batería/BMS e inversor, resistencia/ampacidad de cables y ratings de protecciones. Conserva MPN/variante, condición, unidad, página y evidencia. Un candidato no está verificado.

Relaciona entradas, unidades, origen, condición, salida y dependencias para: P_mpp; temperatura NOCT; Voc corregida; Voc de string en frío; Isc del arreglo; potencia FV estimada; energía de batería; límites/eficiencia MPPT e inversor; potencia AC; caída/pérdidas de conductores. Distingue βVoc, αIsc y γPmax; temperatura ambiente y de célula; tensión absoluta, ventana MPPT y arranque. No uses valores por defecto.

Desarrolla dimensionamiento de conductores y protecciones: ampacidad, caída de tensión, temperatura, agrupamiento, instalación, cortocircuito, I²t, fusibles, interruptores, poder de corte, coordinación, SPD, RCD, PE y neutro. Cita norma, edición, jurisdicción y cláusula/tabla exactas del corpus.

Entrega: 1) matriz ecuación-variable-origen; 2) parámetros OEM extraíbles y entradas del usuario; 3) procedimiento de cables/protecciones; 4) faltantes, contradicciones y normas ausentes; 5) pruebas reproducibles para NG-DEMO-165; 6) brechas priorizadas.

No inventes datos, factores ni límites. Si falta evidencia, unidad, variante o condición, indica PENDIENTE DE EVIDENCIA y qué fuente/dato falta. PASS exige evidencia suficiente; FAIL, incumplimiento demostrado; HOLD, datos o reglas pendientes.
