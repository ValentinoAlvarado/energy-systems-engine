# Streamlit Community Cloud deployment

## Canonical deployment coordinates

- GitHub repository: `ValentinoAlvarado/energy-systems-engine`
- Development branch: `feat/universal-engineering-mainline-v1`
- Entrypoint: `apps/web/app.py`
- Build marker: `ESE-SOLAR-ENGINE-1.3-STARTUP-OPTIMIZED`
- Cloud runtime observed in the 2026-12-13 logs: Python 3.14.11
- Streamlit observed in the same deployment: 1.68.0

The default branch `main` is not the current development target. Deploy the feature branch explicitly.

## Startup policy

The app opens on a lightweight landing page. The inverse-design workspace and its optional BOM/search panels are loaded only after the user opens them. The full set of engineering selectors remains available; auxiliary selections are retained when the auxiliary panel is collapsed.

## Runtime and dependency validation

The deployment logs show that Community Cloud installed the app successfully and started Uvicorn. The project therefore tests Python 3.13 on Windows and Ubuntu, plus Python 3.14 on Ubuntu to match the observed cloud runtime.

Community Cloud's Python version is selected in the deployment's Advanced settings. Changing the Python version of an already-deployed app requires recreating the deployment; a repository file cannot switch the existing runtime in place. Do not delete/recreate the app merely to address a blank loading page when the server logs already show a successful start.

## Acceptance checks after deployment

1. The browser first shows the lightweight `Inicio` workspace instead of rendering every component-search widget.
2. The sidebar contains `Diseño inverso solar`, `Proyecto solar`, `Configuración FV`, `Almacenamiento y conversión`, `Conductores`, catalogs, documentation and audit modules.
3. Opening `Diseño inverso solar` initially shows the principal generation, storage, conversion and acquisition roles.
4. Enabling `Mostrar protecciones, cableado, distribución y hardware auxiliar` exposes every auxiliary BOM role.
5. Search results, component selections, quantities and topology decisions remain in the session when panels are collapsed.
6. The embedded-electronics manifest renders quantities without mixed numeric/text Arrow columns.
7. PASS/FAIL/HOLD semantics remain unchanged; an incomplete supplier candidate is not an engineering PASS.

## Cloud logs and platform diagnosis

Use **Manage app → Cloud logs → Download log**. The 2026-12-13 incident log shows dependency processing completed, Uvicorn started, and the first script render emitted deprecation/Arrow warnings but no Python traceback. Those warnings are corrected in the current code; they do not, by themselves, prove the cause of a browser-side spinner.

If the current commit still produces a blank page while the logs end at `Uvicorn server started` without an application exception, test the Community Cloud health/static-asset/WebSocket routes and escalate to Streamlit Community Cloud support. A code change cannot repair a platform-side routing failure.
