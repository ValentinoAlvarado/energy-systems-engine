# Consulta NotebookLM — Ingeniería solar

Analiza exclusivamente las fuentes de este NotebookLM para completar Solar Energy Systems Engine. Alcance: sistemas fotovoltaicos y su infraestructura eléctrica (módulos, strings, MPPT, baterías/BMS, inversores, conductores, conexiones y protecciones). Excluye eólica, hidráulica y generación térmica. NG-DEMO-165 es solo un caso de validación.

Distingue cada variable en:
A) decisión del usuario/proyecto;
B) parámetro OEM extraíble de datasheet;
C) condición de sitio/escenario;
D) medición operativa;
E) resultado calculado;
F) dato normativo/tabulado.

Regla crítica: N_s (módulos en serie) y N_p (strings en paralelo) los define el usuario; nunca se extraen del datasheet del módulo. También son decisiones de proyecto la longitud real y la sección finalmente seleccionada del cable. El datasheet puede ofrecer secciones comerciales como candidatas, no seleccionarlas. Extrae parámetros OEM solo si alimentan una ecuación pertinente: Voc, Isc, Vmp, Imp, Pmax, coeficientes térmicos, NOCT/NMOT, límites MPPT, ratings de batería/BMS e inversor, resistencia/ampacidad de cables y ratings de protecciones. Mantén variante, condición, unidad y evidencia.

Revisa las ecuaciones FV (P_mpp, temperatura NOCT, corrección térmica de Voc, Voc de string en frío, Isc de arreglo y potencia FV estimada), batería, conversión, AC y conductores. Para cada ecuación entrega entradas, unidades, categoría A–F, origen, condición, salida y dependencias. Distingue βVoc, αIsc y γPmax; temperatura ambiente y de célula; límite absoluto, ventana MPPT y tensión de arranque. No asignes valores por defecto a pérdidas, eficiencia, temperatura ni factores.

Desarrolla el procedimiento de dimensionamiento de conductores y protecciones: ampacidad, caída de tensión, temperatura, agrupamiento, método de instalación, cortocircuito, I²t, fusibles, interruptores, poder de corte, coordinación, SPD, RCD, PE y neutro. Cita la norma, edición, cláusula/tabla y jurisdicción exactas presentes en las fuentes.

Entrega: (1) matriz ecuación-variable-origen; (2) variables OEM a extraer y entradas controladas por usuario; (3) procedimiento y reglas para conductores/protecciones; (4) auditoría de faltantes o contradicciones; (5) pruebas numéricas y datos necesarios para NG-DEMO-165; (6) brechas priorizadas.

No inventes datos, factores, normas ni límites. Un candidato extraído no es un dato verificado. Si falta fuente, unidad, variante o condición, indica PENDIENTE DE EVIDENCIA y qué dato/documento falta. Usa PASS solo con evidencia suficiente, FAIL ante incumplimiento demostrado y HOLD cuando falten datos o reglas.
