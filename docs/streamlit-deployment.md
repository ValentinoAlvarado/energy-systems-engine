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

Use **Cargar / restaurar** to add and preselect the five baseline power-system devices. Repeating restore enriches missing datasheet attributes and reference images while preserving user-edited component values, images and alternative selections.

Image layout uses a full-width 10.2 rem HTML media frame. External product photos render as contained background images over a local inline SVG category illustration; unavailable or blocked external URLs therefore fall back to a clean technical illustration instead of a broken-image icon.  The source status is shown as a compact caption. The current visual evidence statuses are:
- **CSUN165-36M:** illustrative 165 W PV panel image, not an exact MPN photograph.
- **EPEVER XTRA2210N-XDS2:** product-listing image for the specific XDS2 listing; verify the exact delivered hardware revision against the label/manual. Battery system choices are discrete 12 V and 24 V; do not interpret them as a continuous 12–24 V operating range.
- **LiTech LP12100GB001:** exact product image remains pending; no visually similar 12 V / 100 Ah battery is substituted.
- **EPEVER IP500-12-Plus:** family image from the adjacent IP500-12-Plus-E variant; it is explicitly labelled as a variant reference.
- **Eastron SDM120-M MID:** official manufacturer product image. Manufacturer-published operating voltage is 85–276 V AC, rated current Ib/Iref is 5 A, and maximum direct current Imax is 45 A. These are distinct ratings.

The attribute catalogue includes the parameters displayed in the reference case. A source-backed datum is not by itself a full system-level compatibility approval.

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
