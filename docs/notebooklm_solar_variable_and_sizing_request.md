# Consulta NotebookLM — Ingeniería solar

Usa solo las fuentes de este NotebookLM para completar Solar Energy Systems Engine. Alcance: sistemas FV e infraestructura eléctrica (módulos, strings, MPPT, baterías/BMS, inversores, cables y protecciones). Excluye eólica, hidráulica y térmica. NG-DEMO-165 es un caso de validación.

Clasifica variables: A) diseño/usuario; B) OEM; C) sitio; D) medición; E) calculada; F) normativa.

Reglas: N_s y N_p los define el usuario; nunca se extraen del datasheet. También controla el usuario la longitud real y sección final del cable. Una sección OEM es solo candidata. Extrae parámetros OEM solo si intervienen en ecuaciones: Voc, Isc, Vmp, Imp, Pmax, coeficientes térmicos, NOCT/NMOT, límites MPPT, ratings de batería/BMS e inversor, resistencia/ampacidad de cables y ratings de protecciones. Conserva MPN, variante, condición, unidad, página y evidencia. Un candidato no está verificado.

Para cada ecuación FV, batería, MPPT/inversor, AC y conductores, identifica entradas, unidades, origen, condiciones, salida y dependencias. Incluye P_mpp, temperatura NOCT, corrección Voc, Voc de string en frío, Isc de arreglo y potencia FV estimada. Distingue βVoc, αIsc, γPmax; temperatura ambiente/célula; tensión absoluta, ventana MPPT y arranque. No uses valores por defecto.

Desarrolla dimensionamiento de conductores/protecciones: ampacidad, caída de tensión, temperatura, agrupamiento, método de instalación, cortocircuito, I²t, fusibles, interruptores, poder de corte, coordinación, SPD, RCD, PE y neutro. Cita norma, edición, jurisdicción y cláusula/tabla del corpus.

Entrega: matriz ecuación-variable-origen; parámetros OEM y entradas del usuario; procedimiento de dimensionamiento; faltantes/contradicciones; pruebas reproducibles para NG-DEMO-165; brechas priorizadas.

No inventes datos ni límites. Si falta evidencia, unidad, variante o condición, indica PENDIENTE DE EVIDENCIA y qué fuente falta. PASS requiere evidencia, FAIL incumplimiento probado y HOLD información/reglas pendientes.
