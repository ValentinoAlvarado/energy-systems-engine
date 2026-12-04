# Consulta NotebookLM — Ingeniería solar

Analiza solo las fuentes de este NotebookLM para completar Solar Energy Systems Engine. Alcance: sistemas fotovoltaicos e infraestructura eléctrica (módulos/strings, MPPT, baterías/BMS, inversores, cables y protecciones). Excluye eólica, hidráulica y térmica. NG-DEMO-165 es solo un caso de validación.

Clasifica las variables: A) diseño/usuario; B) parámetro OEM; C) sitio/escenario; D) medición; E) calculada; F) normativa/tabulada.

Reglas esenciales: N_s (módulos en serie) y N_p (strings en paralelo) los define el usuario; no se extraen del datasheet del módulo. También son decisiones del usuario la longitud real del cable y su sección final. El datasheet puede ofrecer secciones comerciales, no elegirlas. Extrae solo parámetros OEM que intervienen en ecuaciones: Voc, Isc, Vmp, Imp, Pmax, coeficientes térmicos, NOCT/NMOT, límites MPPT, ratings de batería/BMS e inversor, resistencia/ampacidad de cables y ratings de protecciones. Conserva MPN, variante, condición, unidad, página y evidencia. Un valor extraído es candidato hasta verificarse.

Relaciona cada ecuación con entradas, unidades, origen, condición y salida: P_mpp, temperatura NOCT, Voc corregida, Voc de string en frío, Isc del arreglo, potencia FV estimada, energía de batería, límites/eficiencia MPPT e inversor, potencia AC, caída y pérdidas de conductores. Distingue βVoc, αIsc y γPmax; temperatura ambiente y de célula; tensión absoluta, ventana MPPT y arranque. No uses valores predeterminados.

Desarrolla dimensionamiento de cables/protecciones: ampacidad, caída de tensión, temperatura, agrupamiento, método de instalación, cortocircuito, I²t, fusibles, interruptores, poder de corte, coordinación, SPD, RCD, PE y neutro. Cita norma, edición, jurisdicción y cláusula/tabla del corpus.

Entrega: matriz ecuación-variable-origen; variables OEM y entradas del usuario; procedimiento de cables/protecciones; contradicciones y faltantes; pruebas reproducibles para NG-DEMO-165; brechas priorizadas.

No inventes datos ni límites. Si falta evidencia, unidad, variante o condición, indica PENDIENTE DE EVIDENCIA y qué fuente falta. PASS requiere evidencia; FAIL, incumplimiento demostrado; HOLD, información o reglas pendientes.
