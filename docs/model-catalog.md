# Catálogo de modelos matemáticos

El catálogo ejecutable contiene actualmente 33 ecuaciones en seis dominios y se encuentra en `data/catalogs/equation_catalog.json` y se muestra en la pestaña **Modelos y ecuaciones** de Streamlit.

## Dominios

1. Generación fotovoltaica.
2. Conversión DC-DC y MPPT.
3. Almacenamiento electroquímico.
4. Distribución y barra DC.
5. Conversión DC/AC y cargas.
6. Control de microrred y gestión de cargas.

Cada ecuación declara variables, parámetros, mediciones requeridas, supuestos y estado de implementación. Los estados distinguen función implementada, implementación parcial, ecuación catalogada y modelo virtual.

**Importante:** que una función matemática exista en el repositorio no significa que el modelo esté calibrado, identificado, validado experimentalmente ni habilitado para dimensionamiento. Los modelos de droop e impedancia virtual se mantienen como formulaciones virtuales; no se atribuyen al inversor comercial NG-DEMO-165.
