# Streamlit Community Cloud deployment

## Canonical deployment coordinates

- GitHub repository: `ValentinoAlvarado/energy-systems-engine`
- Development branch: `feat/universal-engineering-mainline-v1`
- Entrypoint: `apps/web/app.py`
- Build marker: `ESE-SOLAR-ENGINE-2.8-GLOBAL-CATALOG-DISCOVERY`
- Cloud runtime observed in the 2026-12-13 logs: Python 3.14.11
- Streamlit observed in the same deployment: 1.68.0

Do not deploy `main`; the development target is the feature branch above.

## Primary workflow

The app opens in **Diseñador de sistema**. Secondary modules are grouped under **Herramientas avanzadas**.

The system designer is compact and image-first:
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

Use **Cargar / restaurar** to add and preselect the six baseline devices. Repeating restore enriches missing datasheet attributes and reference images while preserving user-edited component values, images and alternative selections.

Image layout uses a full-width 10.2 rem HTML media frame. External product photos render as contained background images over a local inline SVG category illustration; unavailable or blocked external URLs therefore fall back to a clean technical illustration instead of a broken-image icon.  The source status is shown as a compact caption. The current visual evidence statuses are:
- **CSUN165-36M:** illustrative 165 W PV panel image, not an exact MPN photograph.
- **EPEVER XTRA2210N-XDS2:** product-listing image for the specific XDS2 listing; verify the exact delivered hardware revision against the label/manual. Battery system choices are discrete 12 V and 24 V; do not interpret them as a continuous 12–24 V operating range.
- **LiTech LP12100GB001:** exact product image remains pending; no visually similar 12 V / 100 Ah battery is substituted.
- **EPEVER IP500-12-Plus:** family image from the adjacent IP500-12-Plus-E variant; it is explicitly labelled as a variant reference.
- **Eastron SDM120-M MID:** official manufacturer product image. Manufacturer-published operating voltage is 85–276 V AC, rated current Ib/Iref is 5 A, and maximum direct current Imax is 45 A. These are distinct ratings.
- **Espressif ESP32-S3-DevKitC-1:** official manufacturer board image; exact Flash/PSRAM suffix (for example N8R8/N16R8) still needs confirmation.

The attribute catalogue includes the parameters displayed in the reference case. A source-backed datum is not by itself a full system-level compatibility approval.

## Runtime and validation

The Cloud logs show Python 3.14.11. CI validates Python 3.13 on Windows and Ubuntu, plus Python 3.14 on Ubuntu.

Community Cloud's Python version is selected in deployment Advanced settings. A repository commit cannot switch the runtime of an existing deployment in place.

## Acceptance checks after deployment

1. The build marker reads `ESE-SOLAR-ENGINE-2.8-GLOBAL-CATALOG-DISCOVERY`.
2. Primary navigation contains `Diseñador de sistema` and `Herramientas avanzadas`.
3. Loading NG-DEMO-165 preselects the six equipment cards.
4. Each card distinguishes OEM-verified data from candidates and pending evidence.
5. The range panel shows only documented limits and explicit design constraints.
6. The XTRA battery-system nominal options are discrete 12 V and 24 V choices.
7. SDM120-M MID shows 85–276 V AC, 5 A Ib/Iref and 45 A Imax separately.
8. Topology selections remain integer and require OEM approval where series/parallel operation is not explicitly authorized.

## Cloud logs

Use **Manage app → Cloud logs → Download log**. If the page is blank while logs end at `Uvicorn server started` without a Python exception, check Community Cloud health/static-asset/WebSocket routes. A code-only change cannot repair a platform-side routing fault.
