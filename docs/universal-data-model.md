# Modelo de datos universal

Cada atributo técnico registra nombre canónico o nombre libre, valor numérico/textual, unidad, valor original, condición de referencia, incertidumbre cuando se conozca, estado de verificación y procedencia (documento, revisión, página, hoja, sección, tabla y evidencia).

Fabricante, marca, modelo, categoría, tecnología, medios y tipos de puerto son metadatos libres; nunca se usan para decidir compatibilidad por sí solos.

Un componente contiene una colección de atributos y puertos. Un puerto define dirección, medio físico, señal, rango de tensión, límites de corriente/potencia, frecuencia/fases, protocolo/capa física y metadatos de terminal cuando correspondan. Los atributos adicionales permanecen disponibles para nuevos dominios.

Las conexiones se modelan independientemente de los componentes y enlazan un puerto origen con un puerto destino más un punto de operación de diseño. Los requisitos del proyecto son objetos independientes que comparan atributos de cualquier componente.

Desconocido no significa cero. Los candidatos documentales y valores manuales permanecen sin verificar. Solo valores contrastados con una fuente OEM trazable o una medición válida pueden cerrar restricciones críticas. Una regla no implementada o una magnitud ausente produce HOLD.
