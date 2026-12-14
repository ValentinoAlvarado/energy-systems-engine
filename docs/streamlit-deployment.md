# Streamlit Community Cloud deployment

## Canonical deployment coordinates

- GitHub repository: `ValentinoAlvarado/energy-systems-engine`
- Development branch: `feat/main`
- Entrypoint: `apps/web/app.py`
- Build marker: `ESE-ELECTRICAL-ENGINE-3`
- Cloud runtime observed in the 2026-12-13 logs: Python 3.14.11
- Streamlit observed in the same deployment: 1.68.0

The canonical application branch is `feat/main`. CI is triggered by pushes to this branch.

## Primary workflow

The app opens in **Diseñador de sistema**. Secondary modules are grouped under **Herramientas avanzadas**.

The system designer is compact and image-first. Its engineering workflow is staged by the physical electrical path: PV generation, PV DC/MPPT, BESS DC, AC distribution, measurement, PE/equipotential bonding and terminations.
- Three-column equipment cards for the main roles, with centered full-width product media in a fixed-height frame.
- Manufacturer, MPN, up to three key datasheet parameters and physical quantity on the card.
- Additional parameters and commercial search remain collapsed until opened.
- Evidence status is explicit: OEM source, unverified candidate, or review pending.
- Operating limits render as MIN/MAX endpoints and source links; the connector is visual only and does not imply a percentage scale.
- Nominal ratings are not automatically converted to continuous ranges.
- Generic integer-count constraints are not shown as operating windows.
- Series/parallel factors and detailed engineering checks live in their own inspectors.
- Equations, data provenance, BOM and complete audit tables remain available without crowding the selection workflow.

## Public model catalogs — no API key

The equipment cards include an embedded public-source search for two performance libraries published in the National Laboratory of the Rockies' System Advisor Model (SAM) repository:

- **PV modules:** current CEC Modules CSV snapshot, version 2026.7.3 (source snapshot date 2026-06-23), 21,677 rows.
- **Inverters:** CEC Inverters CSV snapshot, 2,343 rows.

Both files are fetched from the public `NatLabRockies/SAM` GitHub repository and cached by Streamlit for 24 hours. They require no Mouser, Nexar, DigiKey or other API credentials. A matching row can be imported directly into the project inventory and selected for its corresponding role.

The CEC inverter library is primarily a grid-connected performance-model library. It must not be treated as an off-grid/hybrid equipment catalog. Every imported record is `PUBLIC_DATABASE_CANDIDATE`, never OEM-verified. Manufacturer, exact product MPN/variant, surge capability, battery compatibility, isolation, protection ratings and all missing fields require exact datasheet verification.

Other product families (MPPT charge controllers, batteries, BMS, protection, RS-485 transceivers, meters, cabling and balance-of-system hardware) do not have equivalent complete, openly licensed worldwide CSV libraries in this integration. They remain searchable through compatible public manufacturer references, user/imported datasheets, and distributor search adapters. Paid global product databases exist; do not scrape or redistribute subscription-only catalogs.

Source manifest: `data/catalogs/public_component_sources.json`. Technical details: `docs/public-component-catalogs.md`.

## Local equipment selector vs. supplier search

The card selectboxes are intentionally a **project-local inventory selector**, not a live distributor search. With a fresh NG-DEMO-165 project they contain the one baseline MPN registered for each primary role. The first option, `— Quitar selección —`, clears the role; it is not a device.

To add alternative models:
1. Expand **Buscar otras marcas / MPN** on the relevant equipment card.
2. Enter a description and/or exact MPN, then select **Consultar catálogos externos**.
3. The supplier-search panel opens with provider results and source/credential status.
4. Review the MPN, datasheet, attributes and supplier data, then add it as an unverified candidate to the project. It will then appear in that role's local selector.

Mouser, Nexar/Octopart and DigiKey require their API credentials in Streamlit Community Cloud **Manage app → Settings → Secrets**:
- `MOUSER_API_KEY`
- `NEXAR_CLIENT_ID` and `NEXAR_CLIENT_SECRET`
- `DIGIKEY_CLIENT_ID` and `DIGIKEY_CLIENT_SECRET`

If no API is configured, the local selector still works but no live supplier alternatives can be retrieved. OEM/distributor equipment not indexed by those aggregators can be registered through **Registrar oferta OEM / distribuidor no indexada** in the supplier-search panel. Supplier candidates remain unverified until their exact MPN and datasheet are checked.

## NG-DEMO-165 reference case

Use **Cargar / restaurar** to create the reference BOM and preselect circuit-specific roles. The baseline contains **17 asset records**: five base power/measurement devices, one 100 W AC test load and eleven material/installation records. Fifteen roles are preselected; the PE-conductor and RNB8-6S lug remain candidate records and are not automatically selected as final installation parts.

### Materiales y MPN del caso

| Circuito / función | Fabricante / MPN | Cantidad | Estado |
|---|---|---:|---|
| String FV +/− | RHONA H1Z2Z2-K 6 mm², 292028 rojo + 292029 negro | 2 conductores | SELECTED_HOLD |
| Batería → bus DC/inversor | Nexans H1Z2Z2-K 10 mm² / 7 AWG | 2 conductores | SELECTED_HOLD |
| Fusible rápido en batería | Blue Sea MRBF 5183 100 A + bloque 5191 | 1 + portafusible | CANDIDATE_HOLD |
| Breaker principal batería | Schneider A9N61539, DC 2P–63 A, curva C | 1 | SELECTED_HOLD |
| Seccionamiento BESS | Offgridtec 8-01-014820, 2P, 100 A a 12 V, M8 | 1 | SELECTED_HOLD |
| Barras DC +/− | Blue Sea Systems 2301, 150 A, 10 terminales | 2 | SELECTED_HOLD |
| Tablero de distribución | SOLERA/RHONA Indubox, 8 módulos, IP65/IK08 | 1 | SELECTED_HOLD |
| Salida AC L/N | Miguelez Barryflex H07V-K 1.5 mm² azul/marrón | 2 conductores | SELECTED_HOLD |
| Breaker de salida AC | Schneider A9F84206, 2P–6 A, curva C | 1 | SELECTED_HOLD |
| Conductor PE | RHONA H07V-K 1.5 mm² verde/amarillo | candidato | CANDIDATE_HOLD |
| Terminal BESS | EPEVER RNB8-6S | candidato | CANDIDATE_HOLD |

Las secciones 6 mm² FV y 10 mm²/7 AWG batería tienen fuentes de catálogo/OEM, pero no constituyen una sección de instalación liberada. El manual EPEVER da 10 mm²/7 AWG, RNB8-6S y DC/2P–63 A como referencias para IP500-12-Plus, y exige además un **fusible rápido en el lado de batería a una distancia máxima de 150 mm**. El MRBF 5183 se conserva como candidato: no se ha demostrado que su característica de tiempo sea la requerida ni que 100 A coordine con la corriente de falla del BESS. El breaker y el seccionador cumplen funciones diferentes.

Para la salida AC el manual indica cable 1 mm²/18 AWG y breaker AC/2P–6 A como referencia. El cable H07V-K de 1.5 mm² es una alternativa de catálogo local, no una nueva determinación normativa. El breaker A9F84206 permanece en HOLD hasta demostrar desconexión dentro del tiempo exigido con la corriente de falla limitada del inversor.

### Imágenes e identificación de producto

Cada familia de material utiliza una ilustración SVG funcional propia cuando no hay fotografía exacta del MPN. Se diferencian, entre otros, cable FV DC rojo/negro, conductor AC L/N marrón/azul, fusible, breaker AC, breaker DC, seccionador, busbar, tablero, PE, borneras, diferencial y SPD. Las imágenes de panel e inversor que correspondían a otros modelos/variantes se han retirado: CSUN165-36M e IP500-12-Plus muestran el diagrama vectorial del tipo de equipo hasta obtener fotos exactas. El código MPN/producto se muestra en la tarjeta.

La lista local filtra cada cable por \`applicable_slots\`; el cable FV no aparece como alternativa de batería o AC. El BMS externo muestra que no se requiere porque la batería LiTech elegida incorpora BMS; el puerto, el protocolo y el mapa de registros de la unidad física siguen pendientes.

La restauración actualiza una sola vez las cantidades de referencia antiguas (dos conductores FV, dos conductores BESS, dos barras y dos conductores AC), sin sobrescribir componentes que el usuario haya seleccionado ni cantidades que haya editado manualmente.

## Runtime and validation

The Cloud logs show Python 3.14.11. CI validates Python 3.13 on Windows and Ubuntu, plus Python 3.14 on Ubuntu.

Community Cloud's Python version is selected in deployment Advanced settings. A repository commit cannot switch the runtime of an existing deployment in place.

## Acceptance checks after deployment

1. The build marker reads `ESE-ELECTRICAL-ENGINE-3`.
2. The designer shows the ordered electrical stages and a separate parallel PE/protective-bonding route.
3. Loading NG-DEMO-165 preselects five baseline power-system devices.
4. PV gPV fuse, combiner, SPD, RCD and earth electrode remain conditional where applicability depends on topology/risk/site evidence.
5. Seccionadores, fusibles and automatic breakers are shown as different functions.
6. The engineering-studies page exposes the material/equation sequence and exports its JSON matrix.
7. The matrix distinguishes REQUIRED, CONDITIONAL, OPTIONAL and PROJECT_DEPENDENT; an MPN selection never creates a PASS.
8. Missing OEM/normative inputs remain HOLD; no cable section, protection rating or earth electrode resistance is fabricated.

## Cloud logs

Use **Manage app → Cloud logs → Download log**. If the page is blank while logs end at `Uvicorn server started` without a Python exception, check Community Cloud health/static-asset/WebSocket routes. A code-only change cannot repair a platform-side routing fault.


## Deterministic engineering scope

The active design phase closes the electrical power system first: source/load topology, PV string envelope, conductors, protections, battery/inverter coordination, AC distribution and PE. Probabilistic optimization and the embedded controller/hardware redesign are deferred to later phases. See `docs/engineering/electrical_design_sequence.md` and the new **Secuencia eléctrica y materiales** engineering tab.


## Product demonstrator and data contracts

NG-DEMO-165 includes the temporary Philips 100 W / 220 V / E27 AC load in its reference case. The engineering studies workspace exposes **Experimento & datos AI/ML**, which shows the planned load sequence, measurement coverage, pending instrument interfaces, and versioned data contracts. The experiment is still PLANNED; no measurement dataset or ML training is claimed. See `docs/product/scalable_energy_application_demo.md`.


## Experimento y datos para el producto

La pestaña **Experimento & datos AI/ML** muestra la secuencia de carga, cobertura instrumental y estado de preparación de datos. La ejecución se mantiene PLANNED hasta ejecutar el ensayo; no se incluye dataset ficticio ni se afirma entrenamiento ML. Ver `docs/product/scalable_energy_application_demo.md` y los contratos de `data/schemas/`.
