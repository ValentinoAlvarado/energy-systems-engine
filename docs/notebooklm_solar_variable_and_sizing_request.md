# Consulta NotebookLM — Ingeniería solar

Usa solo las fuentes de este NotebookLM para completar Solar Energy Systems Engine. Alcance: sistemas FV e infraestructura eléctrica (módulos/strings, MPPT, baterías/BMS, inversores, cables y protecciones). Excluye eólica, hidráulica y térmica. NG-DEMO-165 es solo un caso de validación.

Clasifica cada variable: A) diseño/usuario; B) OEM; C) sitio/escenario; D) medición; E) calculada; F) normativa.

Reglas: N_s (módulos en serie) y N_p (strings en paralelo) los define el usuario; no se extraen del datasheet. También son entradas del usuario la longitud real del cable y la sección final elegida. El datasheet puede ofrecer secciones comerciales, no seleccionarlas. Extrae solo parámetros OEM usados por ecuaciones: Voc, Isc, Vmp, Imp, Pmax, coeficientes térmicos, NOCT/NMOT, límites MPPT, ratings de batería/BMS e inversor, resistencia/ampacidad de cables y ratings de protecciones. Conserva MPN/variante, condición, unidad, página y evidencia. Todo valor extraído es candidato hasta verificarse.

Relaciona entradas, unidades, origen, condición y salida de estas ecuaciones: P_mpp, temperatura NOCT, corrección Voc, Voc de string en frío, Isc del arreglo, potencia FV estimada, energía de batería, límites/eficiencia MPPT e inversor, potencia AC, caída y pérdidas de conductores. Distingue βVoc, αIsc y γPmax; temperatura ambiente/célula; tensión absoluta, ventana MPPT y arranque. No uses valores por defecto.

Desarrolla dimensionamiento de conductores/protecciones: ampacidad, caída de tensión, temperatura, agrupamiento, instalación, cortocircuito, I²t, fusibles, interruptores, poder de corte, coordinación, SPD, RCD, PE y neutro. Cita norma, edición, jurisdicción y cláusula/tabla del corpus.

Entrega: matriz ecuación-variable-origen; parámetros OEM y entradas del usuario; procedimiento de cables/protecciones; contradicciones/faltantes; pruebas reproducibles para NG-DEMO-165; brechas priorizadas.

No inventes datos ni límites. Ante falta de evidencia, unidad, variante o condición, indica PENDIENTE DE EVIDENCIA y qué fuente falta. PASS requiere evidencia; FAIL, incumplimiento probado; HOLD, datos o reglas pendientes.
