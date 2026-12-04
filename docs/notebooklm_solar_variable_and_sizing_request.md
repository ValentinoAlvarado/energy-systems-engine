# CONSULTA TÉCNICA PARA NOTEBOOKLM — CIERRE DE VARIABLES, ECUACIONES Y DIMENSIONAMIENTO SOLAR

## Objetivo

Analiza exclusivamente las fuentes de este notebook para completar la especificación técnica de Solar Energy Systems Engine. Necesitamos cerrar qué variables usa cada ecuación solar, cuáles deben extraerse de datasheets OEM, cuáles introduce/controla el diseñador, cuáles proceden del sitio/mediciones y cuáles son resultados calculados. Después, desarrolla la evidencia necesaria para dimensionar conductores y protecciones de sistemas fotovoltaicos.

No generes código ni un resumen general. Necesito una respuesta técnica, estructurada, trazable y directamente implementable.

## 1. Alcance y límites

La aplicación cubre sistemas fotovoltaicos:
- módulos FV y strings en serie/paralelo;
- controladores MPPT y convertidores DC/DC solares;
- baterías, BMS, inversores e inversores híbridos;
- buses, cajas combinadoras, conductores, terminales y conectores;
- fusibles, interruptores, seccionadores, SPD, RCD y puesta a tierra/neutro;
- cargas AC/DC e instrumentación;
- sistemas aislados, conectados a red e híbridos, según evidencia disponible.

No incluyas modelos de generación eólica, hidráulica ni térmica. No universalices los valores de NG-DEMO-165. El demostrador solo sirve para comprobar el método.

## 2. Clasificación obligatoria de cada variable

Clasifica cada variable en una de estas categorías, pudiendo indicar más de una fuente cuando corresponda:

A. **DECISIÓN DE DISEÑO CONTROLADA POR EL USUARIO**
Ejemplos: módulos en serie por string (N_s), strings en paralelo (N_p), número de ramas, topología, inclinación/orientación si el modelo las utiliza, longitud real de cable, sección de conductor finalmente seleccionada, corriente/escenario de diseño, perfil de carga, temperatura mínima de diseño, DoD elegida, factor de pérdidas y horizonte/costes del proyecto.

B. **PARÁMETRO OEM EXTRAÍBLE DE DATASHEET**
Ejemplos de módulos: Voc, Isc, Vmp, Imp, Pmax, tolerancia de potencia, coeficientes térmicos de Voc/Isc/Pmax con signo y unidad, NOCT/NMOT, tensión máxima de sistema, fusible máximo en serie, dimensiones, material/conector y límites ambientales.
Ejemplos MPPT: tensión máxima FV absoluta, ventana MPPT, tensión de arranque, rango de tensión según batería, corriente máxima de entrada FV, Isc admisible, potencia FV recomendada/máxima, corriente máxima de carga, tensiones de batería admitidas, eficiencia según punto de operación y límites de bornes.
Ejemplos de batería/BMS: química, tensión nominal/mínima/máxima, capacidad Ah y régimen C, energía nominal, tensión/corriente de carga, corriente de descarga continua y pico, duración de pico, temperaturas permitidas, DoD recomendado/máximo, ciclos y límites/temporización del BMS.
Ejemplos de inversor: rango DC, tensión nominal del banco, corriente DC continua/pico y duración, potencia activa/aparente continua, curva de sobrecarga/tiempo, eficiencia frente a carga/tensión, tensión/frecuencia/fases AC, PF, corriente de salida y requisitos de neutro/tierra.
Ejemplos de cables/conectores/protecciones: material, sección, resistencia por longitud y temperatura de referencia, ampacidad publicada y método de instalación, aislamiento/temperatura/tensión nominal, número de conductores, diámetro, corriente/tensión nominal de protección, polos, curva, poder de corte, tensión DC/AC admisible, categoría/tipo de fusible, I²t, coordinación y terminales compatibles.

C. **CONDICIÓN DE SITIO / ESCENARIO**
Temperatura ambiente, irradiancia, temperatura de célula estimada/medida, altitud, ambiente, exposición solar, humedad, agrupamiento, canalización, ventilación, método de instalación, longitud y recorrido real. Distingue condiciones ambientales de parámetros OEM y mediciones.

D. **MEDICIÓN / ESTADO OPERATIVO**
Tensión, corriente, potencia, temperatura, SOC/SOH, energía, irradiancia y estados del BMS/MPPT/inversor registrados en operación. Indica instrumento, incertidumbre, resolución y timestamp cuando las fuentes lo permitan.

E. **VARIABLE CALCULADA / DERIVADA**
Salidas intermedias de ecuaciones anteriores. Identifica dependencia y secuencia de cálculo. No sustituyas silenciosamente un valor calculado por el dato OEM de igual nombre: conserva el dato OEM como contraste independiente.

F. **DATO NORMATIVO / TABLA DE REFERENCIA**
Factores, límites y criterios que proceden de norma, código o tabla técnica. No los presentes como parámetros OEM ni como constantes universales.

**Regla esencial:** N_s y N_p son decisiones del diseñador, no propiedades del módulo. Las cantidades de una configuración de prueba pueden guardarse como caso, pero no deben extraerse automáticamente como especificaciones del datasheet. Una sección comercial detectada en la ficha de un cable es una alternativa disponible, no la sección ya seleccionada. DoD puede ser una decisión de diseño, pero limitada por el máximo permitido por OEM/BMS verificado. Un candidato documental no equivale a dato verificado.

## 3. Matriz ecuación–variable obligatoria

Analiza como mínimo estas ecuaciones y cualquier otra relación necesaria que aparezca en las fuentes:

- EQ-PV-001: P_mpp = V_mp × I_mp.
- EQ-PV-002: temperatura de célula a partir de NOCT/NMOT, ambiente e irradiancia, solo con sus hipótesis explícitas.
- EQ-PV-003: corrección térmica de Voc.
- EQ-PV-004: Voc máxima del string en frío, con N_s y temperatura mínima de célula de diseño.
- EQ-PV-005: Isc del arreglo, con N_p y coeficiente térmico.
- EQ-PV-006: estimación de potencia FV por irradiancia y temperatura, incluyendo un presupuesto de pérdidas explícito.
- Energía nominal de batería V_nom × Ah y energía utilizable con DoD/SOH.
- Límites de tensión/corriente/potencia y eficiencia de MPPT.
- Corriente DC de inversor en operación continua y sobrecarga temporal.
- Potencia AC monofásica/trifásica con tensión, corriente y PF.
- Resistencia y caída de tensión DC/AC, resistencia dependiente de temperatura y pérdidas I²R.
- Ampacidad de conductores y factores de corrección por temperatura, agrupamiento y método de instalación.
- Resistencia térmica/cortocircuito del conductor, I²t, selección de fusible/interruptor, poder de corte y coordinación.
- Protección de strings, caja combinadora, protección de batería, protección de salida inversor, seccionamiento, SPD, RCD y puesta a tierra/neutro, según las fuentes.
- Balance de energía, autonomía y pérdidas cuando el corpus permita formularlos correctamente.

Entrega una tabla por variable con estas columnas:
1. ID canónico propuesto.
2. Etiqueta original y sinónimos que aparecen realmente en las fuentes.
3. Ecuación(es) exacta(s) donde participa.
4. Símbolo, unidad, dimensión y tipo de dato.
5. Clasificación A–F.
6. Componente al que pertenece (módulo, MPPT, batería/BMS, inversor, cable, protección, carga, sitio, proyecto, etc.).
7. ¿Extraíble de datasheet? Sí/No/Condicionado.
8. ¿Editable/controlada por usuario? Sí/No/Condicionado.
9. Condición de referencia (STC, NOCT/NMOT, continuo, pico, duración, temperatura, irradiancia, C-rate, método de instalación, etc.).
10. Evidencia documental exacta: archivo/fuente, revisión, página/sección/tabla, URL/ID y fragmento breve.
11. Unidad original y conversión necesaria, si existe.
12. Riesgo de ambigüedad y regla de resolución.

## 4. Dimensionamiento de conductores y protecciones

Con base estricta en las normas, códigos, manuales y tablas que estén en el corpus, desarrolla los procedimientos implementables para:

- Cableado de strings FV, salida de caja combinadora, entrada MPPT, batería–inversor, salida AC e interconexiones de distribución.
- Ampacidad según material, aislamiento, sección, temperatura, agrupamiento, método de instalación, canalización, número de conductores cargados y condiciones ambientales.
- Caída de tensión por tramo, ida/retorno, circuitos DC y AC, longitud y temperatura. Distingue tensión de operación y tensión de cálculo.
- Cortocircuito: capacidad térmica del conductor, corriente de falla disponible, tiempo de despeje, I²t y poder de corte del dispositivo.
- Fusibles gPV, fusibles de batería, interruptores DC/AC, seccionadores, SPD y RCD: tensión, corriente, polos, polaridad, curvas, poder de corte, capacidad de interrupción y requisitos del fabricante.
- Protección contra corriente inversa de strings, máximo fusible en serie del módulo, corrientes de strings paralelos y límites del MPPT.
- Coordinación/selectividad entre protección de rama, protección principal, batería, inversor y distribución.
- Terminales, conectores, embarrados, envolventes y compatibilidad física/térmica.
- Neutro, PE, puesta a tierra, esquema de conexión y diferenciales en salida AC aislada/híbrida cuando se documente.

Para cada regla indica ecuación/procedimiento, entradas, unidades, factores, límites, condiciones de aplicación, fuente normativa/OEM y criterio PASS/FAIL/HOLD. No inventes factores, ampacidades, calibres, ratings ni tiempos. Si una tabla no está disponible, identifica exactamente el dato que falta y marca HOLD.

## 5. Reglas para resolver entradas en el software

Define una política inequívoca:
- Las variables A se solicitan en el proyecto/escenario y nunca se rellenan con un datasheet.
- Las variables B se extraen como candidatos ligados a fabricante, MPN/variante, revisión, condición y ubicación documental; requieren verificación humana.
- Las variables C se solicitan/importan desde fuente del sitio y conservan fecha/escenario.
- Las variables D proceden de medición y conservan instrumento, incertidumbre y timestamp.
- Las variables E se calculan desde las ecuaciones precedentes y guardan dependencias/versiones.
- Las variables F se resuelven con edición exacta de norma, tabla/cláusula y jurisdicción.
- Si falta una entrada crítica, unidad, fuente o condición, resultado HOLD.
- FAIL solo cuando una incompatibilidad o límite incumplido esté demostrado con evidencia.
- No mezclar MPN, columnas de variantes, STC/NOCT, entrada/salida, continuo/pico ni valores de escenarios distintos.
- Una etiqueta no reconocida no debe mapearse por semejanza difusa; conservarla como candidato no mapeado.

## 6. Auditoría de consistencia de la especificación actual

Revisa el catálogo de variables y las fórmulas existentes:
- N_s y N_p deben figurar como variables de proyecto.
- Temperatura mínima de célula de diseño no es lo mismo que temperatura ambiente.
- βVoc, αIsc y γPmax son coeficientes distintos: no intercambiarlos y conservar signos/bases (%/°C o 1/K).
- Pmax OEM y Vmp×Imp son referencias independientes para contraste.
- f_loss no debe tener valor predeterminado: debe derivarse de pérdidas explícitas.
- DoD seleccionada debe respetar el límite OEM/BMS.
- Capacidad Ah debe conservar régimen C y condiciones de ensayo.
- Corrientes continuas/pico y sobrecarga deben conservar tiempo de duración.
- Eficiencia pico no debe aplicarse automáticamente a cualquier punto operativo.
- Una sección extraída de cable no es la sección final seleccionada.
- Los ratings de protección no son intercambiables con los ratings de puerto del equipo.
- Distingue límite absoluto de entrada, ventana MPPT y tensión de arranque.

Identifica variables faltantes, atributos irrelevantes para las ecuaciones actuales, duplicados, aliases incorrectos, unidades incompatibles, contradicciones OEM/normativas y ecuaciones incompletas.

## 7. Casos de validación y pruebas

Aplica el esquema a NG-DEMO-165 solo como caso de prueba:
- módulo CSUN165-36M;
- controlador EPEVER XTRA2210N-XDS2;
- batería LiTech LP12100GB001;
- inversor EPEVER IP500-12-Plus;
- medidor Eastron SDM120-M MID.

No aceptes cifras de informes previos sin contrastarlas con la ficha exacta y la revisión. Identifica campos que el usuario debe configurar (N_s, N_p, longitudes, sección, cargas, condiciones de diseño) y los que se extraen de los manuales. Añade al menos un caso solar diferente (potencia/topología/marca distinta) solo si el corpus contiene evidencia suficiente.

Propón pruebas numéricas reproducibles, límites, datos ausentes, variantes ambiguas, parámetros extraídos sin verificar, conversiones de unidad, incumplimientos OEM y casos HOLD. Incluye entradas, ecuación, resultado esperado y fuente.

## 8. Ediciones normativas y trazabilidad

Enumera las normas, códigos y ediciones que realmente existan en el corpus, con jurisdicción, fecha/edición, cláusula/tabla y tema cubierto. Si una regla requiere una norma que no está presente, responde PENDIENTE DE FUENTE; no inventes ni supongas que una edición sigue vigente.

Conserva las contradicciones como hallazgos independientes. No elijas una fuente por intuición. Distingue claramente:
- OEM confirmado;
- norma/código confirmado;
- calculado;
- medido;
- decisión del usuario;
- supuesto del proyecto;
- estimado;
- pendiente de evidencia.

## 9. Entregables

Entrega en este orden:
1. Matriz maestra ecuación–variable–origen.
2. Matriz de atributos OEM que se deben extraer por categoría de equipo.
3. Matriz de decisiones y entradas que controla el usuario.
4. Matriz de condiciones del sitio y variables medidas.
5. Procedimientos completos para conductores y protecciones.
6. Reglas de resolución PASS/FAIL/HOLD.
7. Matriz de fuentes normativas/OEM con página/cláusula/edición.
8. Auditoría del catálogo actual: faltantes, redundancias, errores y contradicciones.
9. Casos numéricos de validación y pruebas automatizadas propuestas.
10. Lista priorizada y exacta de brechas pendientes.

No escribas código. No inventes variables, factores, datos OEM, límites normativos ni valores de ejemplo. No presentes como universal una decisión particular de NG-DEMO-165. Cuando la evidencia no exista, escribe PENDIENTE DE EVIDENCIA e indica qué documento o dato falta.
