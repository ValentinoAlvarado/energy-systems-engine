# Streamlit Community Cloud deployment

## Canonical deployment coordinates

- GitHub repository: `ValentinoAlvarado/energy-systems-engine`
- Development branch: `feat/universal-engineering-mainline-v1`
- Entrypoint: `apps/web/app.py`
- Build marker: `ESE-SOLAR-ENGINE-2.2-VISUAL-ENGINEERING-DESIGNER`
- Cloud runtime observed in the 2026-12-13 logs: Python 3.14.11
- Streamlit observed in the same deployment: 1.68.0

The default branch `main` is not the current development target. Deploy the feature branch explicitly.

## Primary workflow

The app opens directly in **Diseñador de sistema**. Secondary pages are grouped under **Herramientas avanzadas**.

The system designer is image-first and compact:
- Three-column cards for primary component roles.
- Product image status distinguishes exact-model image, family/third-party reference and image pending.
- Each card displays the selected manufacturer/MPN, key datasheet attributes, verification status, physical quantity and a collapsed commercial search.
- Auxiliary BOM roles remain available on demand.
- Topology controls expose integer series/parallel factor pairs.
- The operating-window panel only displays documented minimum/maximum limits and explicit project constraints. Nominal ratings are not automatically interpreted as operating ranges.
- Full datasheet parameters, input provenance, equations, manifests and engineering audit tables remain available in collapsed inspectors.

## NG-DEMO-165 reference case

Use **Cargar / restaurar** to add the six baseline components. Repeating the action enriches existing records with missing image and sourced-attribute metadata without overwriting user-entered values.

Known image limitations are explicitly labelled:
- CSUN165-36M: generic 165 W PV panel image is illustrative, not exact MPN photography.
- XTRA2210N-XDS2: product-listing image; confirm hardware revision against OEM label/manual.
- LP12100GB001: exact product image pending; do not substitute another 12 V / 100 Ah battery.
- IP500-12-Plus: family image uses an adjacent -T variant and is labelled as such.
- SDM120-M MID: Eastron family image; verify the exact MID marking.
- ESP32-S3 DevKit: Espressif family image; exact DevKitC/revision to be confirmed.

The product parameter states and source references are stored with each reference attribute. A source-backed value is not automatically a complete engineering approval.

## Runtime and validation

The Cloud logs show Python 3.14.11. CI therefore validates Python 3.13 on Windows and Ubuntu, plus Python 3.14 on Ubuntu.

Community Cloud's Python version is selected in deployment Advanced settings. A repository commit cannot switch the runtime of an existing deployment in place.

## Acceptance checks after deployment

1. The build marker reads `ESE-SOLAR-ENGINE-2.2-VISUAL-ENGINEERING-DESIGNER`.
2. The primary navigation contains only `Diseñador de sistema` and `Herramientas avanzadas`.
3. Loading NG-DEMO-165 shows six reference assets and populates the role cards.
4. Each card distinguishes OEM-verified data from candidate values and missing evidence.
5. The operating-window cards show only real documented bounds or explicit project limits.
6. Battery nominal-voltage choices on the XTRA controller are represented as discrete 12 V and 24 V options, not a continuous 12–24 V range.
7. The series/parallel controls preserve integer unit counts and still require OEM topology verification.
8. PASS/FAIL/HOLD semantics remain unchanged.

## Cloud logs

Use **Manage app → Cloud logs → Download log**. If the current app has a blank page while logs end at `Uvicorn server started` without a Python exception, investigate the Community Cloud health/static-asset/WebSocket routes. A code-only change cannot repair a platform-side routing failure.
